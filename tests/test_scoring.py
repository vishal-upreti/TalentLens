import unittest
import numpy as np
from guidance import guidance
from matcher import analyze_candidates,project_evidence,recognized_skills,required_skills,score_evidence
from semantic import embedding,semantic_similarity


class ScoringTests(unittest.TestCase):
    def test_pairwise_score_is_batch_invariant(self):
        a={"name":"A","filename":"a.pdf","text":"I maintain SQL and Flask APIs for a project."}
        b={"name":"B","filename":"b.pdf","text":"Python developer building apps with Python."}
        job="Python developer building Flask APIs using SQL"
        self.assertEqual(analyze_candidates(job,[a],"")[0],analyze_candidates(job,[b,a],"")[1])

    def test_identity_header_and_education_stay_out(self):
        work="Skills: Java and SQL\nProjects: Built inventory reports with SQL."
        first="Spring\nAge: 22\nEmail: java@example.test\n"+work+"\nEducation\nJava Academy"
        other="Alex\nAge: 52\nEmail: git@example.test\n"+work+"\nEducation\nSpring Institute"
        a,b=project_evidence(first,resume=True),project_evidence(other,resume=True)
        self.assertEqual(a,b)
        self.assertNotIn("spring",a)
        self.assertEqual(score_evidence("java sql",a,["java"],"hybrid"),score_evidence("java sql",b,["java"],"hybrid"))

    def test_contact_fields_and_urls(self):
        text="Name: Spring\nAddress: Java Road\nEmail: sql@example.test\nI built web services at https://java.example.test"
        self.assertEqual(project_evidence(text,resume=True),"built web services")

    def test_aliases_boundaries_and_negated_clause(self):
        e=project_evidence("Skills: C++, C#, JavaScript, SpringBoot. No experience with Docker.")
        self.assertEqual(recognized_skills(e),{"c++","c#","javascript","spring boot"})
        self.assertEqual(required_skills("SpringBoot, spring boot; SQL\nPostgres"),["spring boot","sql","postgresql"])

    def test_unknown_requirement_rejected(self):
        with self.assertRaises(ValueError):
            required_skills("java, date of birth")

    def test_actual_sbert_vector(self):
        v=embedding("developed server applications")
        self.assertEqual(v.shape,(384,))
        self.assertAlmostEqual(float(np.linalg.norm(v)),1.0,places=5)
        self.assertGreater(semantic_similarity("developed server applications","built backend web services"),
                           semantic_similarity("developed server applications","designed marketing campaigns"))

    def test_long_semantic_inputs(self):
        prefix="build web services "*120
        self.assertFalse(np.allclose(embedding(prefix),embedding(prefix+" sales dashboard "*40)))

    def test_visible_formula(self):
        r=score_evidence("java build services sql","java sql",["java","sql","git"],"hybrid")
        expected=int((30*r["text_similarity"]+40*r["semantic_similarity"]+30*r["skill_coverage"])/100+0.5)
        self.assertEqual(r["match_score"],expected)
        self.assertEqual(r["skill_coverage"],67)
        self.assertEqual(r["missing_skills"],["git"])

    def test_empty_denominators_and_manual_review(self):
        base=score_evidence("sql","sql",[],"baseline")
        hybrid=score_evidence("sql","sql",[],"hybrid")
        self.assertEqual(base["match_score"],base["text_similarity"])
        self.assertIsNone(base["semantic_similarity"])
        self.assertIsNone(hybrid["skill_coverage"])
        self.assertEqual(hybrid["weights"],{"lexical":45,"semantic":55,"coverage":0})
        empty=score_evidence("sql","",["sql"],"hybrid")
        self.assertIsNone(empty["match_score"])
        self.assertEqual(empty["missing_skills"],[])

    def test_questions_and_tips_follow_evidence(self):
        a=score_evidence("java sql","sql",["java","sql"])
        b=score_evidence("java sql","java",["java","sql"])
        questions,tips=guidance("Backend Developer",a)
        self.assertIn("Backend Developer",questions[0])
        self.assertTrue(any("query" in q for q in questions))
        self.assertTrue(any("java" in t for t in tips))
        self.assertNotEqual((questions,tips),guidance("Backend Developer",b))

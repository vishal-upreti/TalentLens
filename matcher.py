"""Explainable, applicant-pool-independent matching of English work evidence."""
import re

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
except (ImportError, OSError):
    TfidfVectorizer = None
from semantic import MODEL_ID, REVISION, semantic_similarity

SKILL_BANK = [
    "python", "java", "javascript", "typescript", "c++", "c#", "sql", "mysql", "postgresql",
    "sqlite", "html", "css", "react", "angular", "vue", "node.js", "flask", "django", "fastapi",
    "spring boot", "rest api", "api development", "git", "github", "linux", "docker", "kubernetes",
    "aws", "azure", "google cloud", "machine learning", "deep learning", "natural language processing",
    "nlp", "data analysis", "data visualization", "pandas", "numpy", "scikit-learn", "tensorflow",
    "pytorch", "excel", "power bi", "tableau", "statistics", "problem solving", "communication",
    "teamwork", "project management", "agile", "scrum", "software testing", "unit testing", "selenium",
    "computer networks", "operating systems", "data structures", "algorithms", "object-oriented programming",
    "oop", "cybersecurity", "network security", "cloud computing", "salesforce", "figma", "ui/ux",
    "spring", "junit", "maven", "gradle", "hibernate", "jdbc", "mongodb", "redis", "pytest",
    "etl", "api design", "data modeling", "accessibility", "user research", "prototyping",
    "wireframing", "ci/cd", "regression testing", "integration testing", "test automation",
    "manual testing", "powerpoint", "customer service", "accounting", "financial reporting",
    "content writing", "seo", "digital marketing", "google analytics", "product design",
    "distributed systems", "version control", "debugging", "web development", "data cleaning",
    "data pipelines", "dashboards", "documentation", "relational databases", "microservices",
    "data engineering", "data science", "android", "kotlin", "bash", "express",
]
ALIASES = {
    "javascript": ["js", "ecmascript"], "typescript": ["ts"], "postgresql": ["postgres"],
    "rest api": ["rest apis", "restful api", "restful apis", "rest services"],
    "spring boot": ["springboot"], "node.js": ["nodejs", "node js"],
    "object-oriented programming": ["oop", "oops", "object oriented programming"],
    "natural language processing": ["nlp"], "scikit-learn": ["sklearn", "scikit learn"],
    "ci/cd": ["continuous integration", "continuous delivery"], "ui/ux": ["ux/ui"],
    "machine learning": ["ml"], "power bi": ["powerbi"], "dashboards": ["dashboard"],
    "relational databases": ["relational database"], "unit testing": ["unit tests"],
    "data pipelines": ["data pipeline"], "test automation": ["automated testing"],
    "c#": ["csharp", "c sharp"], "c++": ["cpp"], "google cloud": ["gcp"],
}
REVERSE = {alias: skill for skill, aliases in ALIASES.items() for alias in aliases}
CATALOG = sorted({REVERSE.get(s, s) for s in SKILL_BANK})
LOOKUP = {**{s: s for s in CATALOG}, **REVERSE}

WORK_WORDS = set("""
build building built design designed designing develop developing developed developer developers
engineer engineering software application applications app apps systems system service services
backend frontend fullstack server servers client clients web mobile endpoints endpoint api apis
testing tests test coverage validate validation tested verify verified implement implemented
optimize optimised optimized optimization performance latency query queries queried database databases
index indexes joins schema migration transactions requests handles handle handled monitor monitored
support maintain maintenance maintained refactor refactored deploy deployed deployment automate
automated automation workflow workflows pipeline pipelines process processing processed analyze
analyzed analyse analysed analysis analyst analytics dataset datasets clean cleaned transform
transformed visualize visualise visualization reports reporting insights metric metrics dashboards
predict prediction predictive train trained model models classifier regressions regression classify
evaluate evaluated accuracy features feature embedding embeddings vectors text parsing parse parsed
files documents storage spreadsheet spreadsheets chart charts charting business inventory sales
revenue customers users user research interviews prototypes prototype wireframes wireframe interface
interfaces usable usability accessible components design testing releases defects bugs fixed fixes
plan plans quality assurance reproduction reliable reliability integration continuous delivery
container containers orchestration packaging packages webhooks queues cache caching tasks
backups reconciliation auditing audit accounts ledger financial marketing campaign campaigns content
traffic engagement experiment experiments product products team teams version control documentation
communicate collaborate collaboration troubleshooting troubleshoot debug debugging branches merge
""".split())


def phrase_pattern(terms):
    parts = [re.escape(s).replace(r"\ ", r"\s+") for s in sorted(terms, key=lambda s: (-len(s), s))]
    return re.compile(r"(?<![\w+#])(?:" + "|".join(parts) + r")(?![\w+#])", re.I)


def _contains_phrase(text, phrase):
    return bool(phrase.strip() and phrase_pattern([phrase.strip()]).search(text))


TERMS = phrase_pattern(set(LOOKUP) | WORK_WORDS)
SKILLS = phrase_pattern(LOOKUP)
PRIVATE_FIELD = re.compile(
    r"^\s*(?:(?:full |first |last )?name|candidate name|email|e-mail|phone|mobile(?: number)?|address|"
    r"location|nationality|citizenship|gender|pronouns?|marital status|age|dob|birth(?:day| date)?|"
    r"date of birth|religion|caste|ethnicity|race|disability|hobbies|interests|college|university|"
    r"school|graduation year|mother tongue|languages spoken)\s*[:=\-]", re.I)
PRIVATE_SECTION = re.compile(r"^(?:personal (?:information|details|profile)|contact(?: details| information)?|"
                             r"education(?:al (?:background|qualifications?))?|hobbies|interests|references|"
                             r"demographics|languages spoken)\s*:?(?:\s|$)", re.I)
WORK_SECTION = re.compile(r"^(?:(?:technical |professional |relevant |work |employment |core |key |selected )*"
                          r"(?:skills?|experience|projects?|summary|employment|qualifications|certifications?|"
                          r"responsibilities|portfolio|achievements|competencies|tools|objective))\b", re.I)
CONTACT = re.compile(r"(?:https?://|www\.)\S+|\S+@\S+|(?:\+?\d[\d ()-]{6,}\d)", re.I)
NEGATION = re.compile(r"\b(?:no (?:prior )?(?:experience(?: with| in)?|knowledge of|exposure to)?\s*"
                      r"|without |unfamiliar with |never (?:used|worked with) |lack(?:ing)? (?:experience in )?"
                      r"|not (?:familiar with |experienced in |used |proficient in )?)"
                      r"[^.!?;\n]*(?=[.!?;\n]|$)", re.I)


def project_evidence(text, *, resume=False):
    """Only recognized occupational terms reach either similarity model."""
    source = text.splitlines()
    if resume:
        for i, line in enumerate(source):
            if WORK_SECTION.match(line.strip(" \t•*—-")):
                source = source[i:]
                break
    private, seen, lines = False, set(), []
    for raw in source:
        for part in raw.split("|"):
            line = part.strip(" \t•*—-")
            if WORK_SECTION.match(line):
                private = False
            if PRIVATE_SECTION.match(line):
                private = True
                continue
            if private or PRIVATE_FIELD.match(line):
                continue
            line = NEGATION.sub(" ", CONTACT.sub(" ", line))
            terms = [" ".join(m.group().lower().split()) for m in TERMS.finditer(line)]
            value = " ".join(terms)
            if value and value not in seen:
                seen.add(value)
                lines.append(value)
    return " ".join(" ".join(lines).split()[:1500])


def recognized_skills(evidence):
    return {LOOKUP[" ".join(m.group().lower().split())] for m in SKILLS.finditer(evidence)}


def required_skills(raw):
    result = []
    for item in re.split(r"[,;\n]", raw):
        term = " ".join(item.lower().split())
        if not term:
            continue
        if term not in LOOKUP:
            raise ValueError(f"Select a catalog skill for '{term[:60]}'.")
        if LOOKUP[term] not in result:
            result.append(LOOKUP[term])
    if len(result) > 24:
        raise ValueError("Choose up to 24 required skills.")
    return result


def portable_similarity(job, resume):
    """Two-document smoothed TF-IDF for Windows installations without SciPy."""
    from collections import Counter
    from math import log, sqrt
    from english_stop_words import ENGLISH_STOP_WORDS

    def terms(text):
        words = [w for w in re.findall(r"[\w][\w+#./-]*", text.lower())
                 if w not in ENGLISH_STOP_WORDS]
        counts = Counter(words)
        counts.update(a + " " + b for a, b in zip(words, words[1:]))
        return counts

    left, right = terms(job), terms(resume)
    totals = left + right
    vocabulary = sorted(totals, key=lambda t: (-totals[t], t))[:12000]
    dot = norm_left = norm_right = 0.0
    for term in vocabulary:
        weight = 1.0 if left[term] and right[term] else 1 + log(1.5)
        a, b = left[term] * weight, right[term] * weight
        dot += a * b
        norm_left += a * a
        norm_right += b * b
    return dot / sqrt(norm_left * norm_right) if norm_left and norm_right else 0.0


def lexical_similarity(job, resume):
    if TfidfVectorizer is None:
        return portable_similarity(job, resume)
    try:
        vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1,2), max_features=12000,
                                     token_pattern=r"(?u)[\w][\w+#./-]*")
        matrix = vectorizer.fit_transform([job, resume])
        return float(cosine_similarity(matrix[0:1], matrix[1:2])[0,0])
    except ValueError:
        return 0.0


def scoring_weights(mode, required):
    rubrics = {("hybrid",True):(30,40,30), ("hybrid",False):(45,55,0),
               ("baseline",True):(65,0,35), ("baseline",False):(100,0,0)}
    if (mode,bool(required)) not in rubrics:
        raise ValueError("Unknown scoring mode.")
    return dict(zip(("lexical","semantic","coverage"), rubrics[(mode,bool(required))]))


def percent(x):
    return min(100, max(0, int(100 * x + 0.5)))


def score_evidence(job_evidence, evidence, required, mode="baseline"):
    weights = scoring_weights(mode, required)
    existing = recognized_skills(job_evidence)
    role = " ".join([job_evidence, *(s for s in required if s not in existing)]).strip()
    detected = recognized_skills(evidence)
    matched = [s for s in required if s in detected]
    missing = [s for s in required if s not in detected]
    lexical = percent(lexical_similarity(role, evidence)) if role and evidence else None
    semantic = percent(semantic_similarity(role, evidence)) if mode == "hybrid" and role and evidence else None
    coverage = percent(len(matched)/len(required)) if evidence and required else None
    parts = {"lexical":lexical, "semantic":semantic, "coverage":coverage}
    total = int(sum((parts[k] or 0)*w for k,w in weights.items())/100+0.5) if lexical is not None else None
    return {"match_score":total, "text_similarity":lexical, "semantic_similarity":semantic,
            "skill_coverage":coverage, "weights":weights, "matched_skills":matched, "detected_skills":sorted(detected),
            "missing_skills":missing if evidence else [], "mode":mode, "required":required, "rubric":"1.0",
            "model_id":MODEL_ID if mode=="hybrid" else None, "model_revision":REVISION if mode=="hybrid" else None}


def analyze_candidates(job_text, candidates, raw_required_skills):
    """Compatible Python entry point for the original baseline form."""
    role = project_evidence(job_text)
    required = required_skills(raw_required_skills)
    results = []
    for c in candidates:
        score = score_evidence(role, project_evidence(c["text"], resume=True), required)
        if not required:
            score["matched_skills"] = score["detected_skills"]
        results.append({**score, "name":c["name"], "filename":c["filename"], "resume_characters":len(c["text"])})
    return results

"""Real HTTP form, document, report and SQLite integration using disposable instances."""
import csv
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO,StringIO
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader
from werkzeug.security import check_password_hash,generate_password_hash
from app import create_app
from database import db
from demo import seed_demo
from matcher import score_evidence
from security import create_invite,token_hash
from semantic import ModelUnavailable

SAMPLES=Path(__file__).resolve().parents[1]/"samples"
PASSWORD="example-password-for-tests"
HASH=generate_password_hash(PASSWORD)
ROLE={"title":"Backend developer","description":"Build Java web services with SQL and write unit tests.",
      "required_skills":"java, sql, git","mode":"baseline"}


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.app=create_app({"TESTING":True,"INSTANCE_DIR":self.tmp.name,"SECRET_KEY":"test-key"})
        with self.app.app_context():
            for name,role in [("Owner","recruiter"),("Other","recruiter"),("Applicant","candidate"),("Peer","candidate")]:
                db().execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
                             (name,name.lower()+"@example.test",HASH,role))
            for owner in (1,2):
                db().execute("INSERT INTO jobs(owner_id,title,description,required_skills,mode) VALUES(?,?,?,?,?)",
                             (owner,ROLE["title"],ROLE["description"],json.dumps(["java","sql","git"]),"baseline"))
        self.c=self.app.test_client()

    def user(self,uid):
        token=f"disposable-session-{uid}"
        with self.app.app_context():
            db().execute("INSERT OR REPLACE INTO auth_sessions VALUES(?,?,?)",(token_hash(token),uid,int(time.time())+3600))
        with self.c.session_transaction() as session:
            session.clear()
            session["sid"]=token
            session["_csrf"]="test-csrf"

    def post(self,url,**data):
        with self.c.session_transaction() as session:
            token=session.get("_csrf","test-csrf")
        return self.c.post(url,data={"csrf_token":token,**data})

    def get_token(self,route="/login"):
        page=self.c.get(route)
        return re.search(rb'name="csrf_token" value="([^"]+)"',page.data).group(1).decode()

    def query(self,sql,*args):
        with self.app.app_context():
            return [dict(r) for r in db().execute(sql,args)]

    def upload(self,names=("Java_API.pdf",),job=1):
        return self.post(f"/jobs/{job}/apply",resumes=[(BytesIO((SAMPLES/n).read_bytes()),n) for n in names])

    def test_delete_permissions_and_history(self):
        self.user(1)
        self.upload()
        self.post("/applications/1/review",stage="Interview",note="Demo",version=1)
        path="/applications/1/delete"
        self.assertEqual(self.post(path,version=2).status_code,400)
        self.assertEqual(self.post(path,version=1,confirm="yes").status_code,409)
        self.user(2)
        self.assertEqual(self.post(path,version=2,confirm="yes").status_code,404)
        self.user(1)
        self.assertEqual(self.post(path,version=2,confirm="yes").status_code,302)
        self.assertFalse(self.query("SELECT id FROM reviews"))
        self.assertFalse(self.query("SELECT id FROM applications"))

    def test_only_empty_closed_jobs_can_be_deleted(self):
        self.user(1)
        args=dict(confirm="yes",revision=1,created=self.query("SELECT created_at FROM jobs WHERE id=1")[0]["created_at"])
        path="/jobs/1/delete"
        self.assertEqual(self.post(path,**args).status_code,409)
        self.upload()
        self.post("/jobs/1/state",state="Closed",revision=1)
        args["revision"]=2
        self.assertEqual(self.post(path,**args).status_code,409)
        self.post("/applications/1/delete",confirm="yes",version=1)
        self.assertEqual(self.post(path,**args).status_code,302)
        self.assertEqual(self.c.get("/jobs/1").status_code,404)

    def test_portable_matching(self):
        from matcher import portable_similarity, lexical_similarity
        for a,b in [("python and sql","python flask sql"),("","java"),("c++ git","c++ git")]:
            self.assertAlmostEqual(portable_similarity(a,b),lexical_similarity(a,b))

    def test_signin_logout_headers(self):
        token=self.get_token()
        r=self.c.post("/login",data={"csrf_token":token,"email":"OWNER@example.test","password":PASSWORD})
        self.assertEqual(r.status_code,302)
        with self.c.session_transaction() as session:
            self.assertTrue(session["sid"])
            self.assertNotEqual(session["_csrf"],token)
        page=self.c.get("/dashboard")
        self.assertIn(b"Recruitment overview",page.data)
        self.assertIn("no-store",page.headers["Cache-Control"])
        self.assertIn("frame-ancestors",page.headers["Content-Security-Policy"])
        self.assertEqual(self.post("/logout").status_code,302)
        self.assertTrue(self.c.get("/dashboard").location.endswith("/login"))

    def test_logout_revokes_old_cookie_and_expiry(self):
        self.user(1)
        old=self.c.get_cookie("session").value
        self.post("/logout")
        self.c.set_cookie("session",old)
        self.assertTrue(self.c.get("/dashboard").location.endswith("/login"))
        self.user(1)
        with self.app.app_context():
            db().execute("UPDATE auth_sessions SET expires_at=0")
        self.assertTrue(self.c.get("/dashboard").location.endswith("/login"))

    def test_candidate_registration_hash(self):
        self.get_token("/register")
        r=self.post("/register",role="candidate",email="new@example.test",name="New",password=PASSWORD)
        self.assertEqual(r.status_code,302)
        row=self.query("SELECT * FROM users WHERE email='new@example.test'")[0]
        self.assertTrue(check_password_hash(row["password_hash"],PASSWORD))
        self.assertNotEqual(row["password_hash"],PASSWORD)
        self.assertIn(b"My applications",self.c.get("/dashboard").data)

    def test_invite_single_use_and_registration_rollback(self):
        with self.app.app_context():
            code=create_invite()
        self.get_token("/register")
        form=dict(role="recruiter",email="owner@example.test",name="New",password=PASSWORD,invite=code)
        self.assertIn(b"unavailable",self.post("/register",**form).data)
        form["email"]="invited@example.test"
        self.assertEqual(self.post("/register",**form).status_code,302)
        self.post("/logout")
        self.get_token("/register")
        form["email"]="second@example.test"
        self.assertIn(b"unused recruiter invitation",self.post("/register",**form).data)

    def test_login_throttle_and_invalid_csrf(self):
        self.get_token()
        self.assertEqual(self.c.post("/login",data={"email":"owner@example.test"}).status_code,400)
        for _ in range(8):
            self.assertIn(b"did not match",self.post("/login",email="owner@example.test",password="incorrect").data)
        self.assertEqual(self.post("/login",email="owner@example.test",password=PASSWORD).status_code,429)

    def test_bad_role_password_expired_invitation(self):
        self.get_token("/register")
        form=dict(role="candidate",email="abc@example.test",name="Sample",password="tiny")
        self.assertIn(b"12 and 160",self.post("/register",**form).data)
        form.update(role="unknown",password=PASSWORD)
        self.assertIn(b"valid account type",self.post("/register",**form).data)
        with self.app.app_context():
            invite=create_invite()
            db().execute("UPDATE recruiter_invites SET expires_at=0")
        form.update(role="recruiter",invite=invite)
        self.assertIn(b"unused recruiter invitation",self.post("/register",**form).data)

    def test_job_publish_and_validation(self):
        self.user(1)
        self.assertIn(b"New opening",self.c.get("/jobs/new").data)
        self.assertIn(b"catalog skill",self.post("/jobs/new",**{**ROLE,"required_skills":"address"}).data)
        result=self.post("/jobs/new",**{**ROLE,"mode":"hybrid"})
        self.assertTrue(result.location.endswith("/jobs/3"))
        self.user(3)
        self.assertIn(b"Apply to this role",self.c.get(result.location).data)
        self.assertEqual(self.post("/jobs/new",**ROLE).status_code,403)

    def test_partial_import_dedup_original(self):
        self.user(1)
        data=(SAMPLES/"Java_API.pdf").read_bytes()
        self.post("/jobs/1/apply",resumes=[(BytesIO(data),"valid.pdf"),(BytesIO(b"test"),"broken.pdf")])
        page=self.c.get("/jobs/1").data
        self.assertIn(b"PDF signature",page)
        self.assertIn(b"TL-0001",page)
        self.upload()
        self.assertEqual(len(self.query("SELECT id FROM applications")),1)
        self.assertEqual(self.c.get("/applications/1/document").data,data)
        self.assertEqual(self.query("SELECT status FROM applications")[0]["status"],"Received")

    def test_batch_and_request_limits(self):
        self.user(1)
        self.post("/jobs/1/apply",resumes=[(BytesIO(b"text"),f"{i}.pdf") for i in range(11)])
        self.assertIn(b"ten resumes",self.c.get("/jobs/1").data)
        self.assertEqual(self.post("/jobs/1/apply",resumes=(BytesIO(b"a"*16*1024**2),"large.pdf")).status_code,413)

    def test_candidate_feedback_and_withdrawal(self):
        self.user(3)
        self.assertIn("/applications/1",self.upload().location)
        self.upload()
        self.assertEqual(len(self.query("SELECT id FROM applications")),1)
        page=self.c.get("/applications/1").data
        self.assertIn(b"Interview questions",page)
        self.assertIn(b"Resume recommendations",page)
        self.assertNotIn(b"Private review note",page)
        self.assertEqual(self.post("/applications/1/review",stage="Shortlisted",version=1).status_code,403)
        self.assertEqual(self.post("/applications/1/withdraw").status_code,400)
        self.assertEqual(self.post("/applications/1/withdraw",confirm="yes").status_code,302)
        self.assertEqual(self.c.get("/applications/1/document").status_code,404)

    def test_owner_and_candidate_isolation(self):
        self.user(3)
        self.upload()
        for uid in (2,4):
            self.user(uid)
            for url in ("/applications/1","/applications/1/document"):
                self.assertEqual(self.c.get(url).status_code,404)
            for fmt in ("pdf","xlsx","csv"):
                self.assertIn(self.c.get("/jobs/1/reports/"+fmt).status_code,(403,404))
        self.user(2)
        self.assertEqual(self.post("/applications/1/review",stage="Closed",version=1).status_code,404)
        self.assertEqual(self.c.get("/dashboard?job=1").status_code,404)
        self.assertEqual(self.upload(job=1).status_code,404)

    def test_audit_private_note_and_stale_review(self):
        self.user(3)
        self.upload()
        self.user(1)
        self.post("/applications/1/review",stage="Shortlisted",note="Walked through the sample project.",version=1)
        self.assertEqual(self.post("/applications/1/review",stage="Closed",version=1).status_code,409)
        self.assertEqual(self.query("SELECT previous_status,status FROM reviews"),[{"previous_status":"Received","status":"Shortlisted"}])
        self.user(3)
        page=self.c.get("/applications/1").data
        self.assertIn(b"Shortlisted",page)
        self.assertNotIn(b"Walked through the sample project",page)
        self.post("/applications/1/withdraw",confirm="yes")
        self.assertEqual(self.query("SELECT * FROM reviews"),[])

    def test_edit_rescores_and_preserves_human_stage(self):
        self.user(1)
        self.upload(("Java_API.pdf","Data_Reporting.docx"))
        self.post("/applications/1/review",stage="Interview",note="Discussed work.",version=1)
        form={**ROLE,"mode":"hybrid","required_skills":"sql, excel","revision":1}
        self.assertEqual(self.post("/jobs/1/edit",**form).status_code,302)
        self.assertEqual(self.post("/jobs/1/edit",**form).status_code,409)
        for row in self.query("SELECT analysis,score FROM applications"):
            a=json.loads(row["analysis"])
            self.assertEqual(a["required"],["sql","excel"])
            self.assertIsNotNone(a["semantic_similarity"])
            self.assertEqual(a["match_score"],row["score"])
        self.assertEqual(self.query("SELECT status FROM applications WHERE id=1")[0]["status"],"Interview")

    def test_model_failure_preserves_rubric(self):
        self.user(1)
        self.upload()
        with patch("recruitment.load_model",side_effect=ModelUnavailable("Model unavailable for this test")):
            r=self.post("/jobs/1/edit",**{**ROLE,"mode":"hybrid","revision":1})
        self.assertIn(b"Model unavailable",r.data)
        self.assertEqual(self.query("SELECT mode,revision FROM jobs WHERE id=1")[0],{"mode":"baseline","revision":1})

    def test_close_reopen_existing_access(self):
        self.user(3)
        self.upload()
        self.user(1)
        self.post("/jobs/1/state",state="Closed",revision=1)
        self.assertEqual(self.upload().status_code,409)
        self.user(3)
        self.assertEqual(self.c.get("/jobs/1").status_code,200)
        self.user(4)
        self.assertEqual(self.c.get("/jobs/1").status_code,404)
        self.user(1)
        self.post("/jobs/1/state",state="Open",revision=2)
        self.user(4)
        self.assertEqual(self.c.get("/jobs/1").status_code,200)

    def test_unscored_remains_reviewable(self):
        d=Document()
        d.add_paragraph("xylophone marigold umber sunflower meadow amber willow")
        out=BytesIO()
        d.save(out)
        out.seek(0)
        self.user(1)
        self.post("/jobs/1/apply",resumes=(out,"sample.docx"))
        self.assertIn(b"Unscored",self.c.get("/jobs/1").data)
        self.assertEqual(self.query("SELECT score,status FROM applications")[0],{"score":None,"status":"Received"})

    def test_comparison_scoped_to_opening(self):
        self.user(1)
        self.upload(("Java_API.pdf","Java_Graduate.docx"))
        self.user(2)
        self.upload(job=2)
        self.user(1)
        self.assertIn(b"Compare applications",self.c.get("/jobs/1/compare?id=1&id=2").data)
        self.assertEqual(self.c.get("/jobs/1/compare?id=1&id=3").status_code,404)
        self.assertEqual(self.c.get("/jobs/1/compare?id=1").status_code,302)

    def test_filtered_pdf_excel_csv(self):
        self.user(1)
        self.upload(("Java_API.pdf","Interface_Design.docx"))
        self.post("/applications/1/review",stage="Interview",version=1)
        args="?stage=Interview&q=sql&min_score=5"
        page=self.c.get("/jobs/1"+args).data
        self.assertIn(b"TL-0001",page)
        self.assertNotIn(b"TL-0002",page)
        report=PdfReader(BytesIO(self.c.get("/jobs/1/reports/pdf"+args).data))
        self.assertIn("TL-0001",report.pages[0].extract_text())
        self.assertNotIn("TL-0002",report.pages[0].extract_text())
        book=load_workbook(BytesIO(self.c.get("/jobs/1/reports/xlsx"+args).data))
        self.assertEqual(book.sheetnames,["Ranking","Scoring guide"])
        self.assertEqual(book.active["B2"].value,"TL-0001")
        self.assertEqual(book.active.max_row,2)
        rows=list(csv.reader(StringIO(self.c.get("/jobs/1/reports/csv"+args).data.decode("utf-8-sig"))))
        self.assertEqual(rows[1][1],"TL-0001")
        self.assertEqual(self.c.get("/jobs/1?min_score=101").status_code,400)

    def test_dashboard_filters(self):
        self.user(1)
        self.assertIn(b"No applications in this view",self.c.get("/dashboard").data)
        self.upload(("Java_API.pdf","Interface_Design.docx"))
        self.post("/applications/1/review",stage="Interview",version=1)
        page=self.c.get("/dashboard?job=1&days=7&stage=Interview").data
        self.assertIn(b"TL-0001",page)
        self.assertNotIn(b"TL-0002",page)
        self.assertEqual(self.c.get("/dashboard?days=none").status_code,400)

    def test_persistence(self):
        self.user(1)
        self.upload()
        other=create_app({"TESTING":True,"INSTANCE_DIR":self.tmp.name,"SECRET_KEY":"test-key"})
        with other.app_context():
            self.assertEqual(db().execute("SELECT count(*) FROM applications").fetchone()[0],1)
            self.assertEqual(db().execute("PRAGMA foreign_key_check").fetchall(),[])

    def test_demo_repeat_and_reset(self):
        with self.app.app_context():
            old=seed_demo()
            self.assertEqual(len(old),2)
            self.assertIsNone(seed_demo())
            self.assertNotEqual(old,seed_demo(reset=True))
            self.assertEqual(db().execute("SELECT count(*) FROM applications").fetchone()[0],9)

    def test_concurrent_candidate_requests(self):
        self.user(3)
        cookie=self.c.get_cookie("session").value
        def submit(_):
            client=self.app.test_client()
            client.set_cookie("session",cookie)
            return client.post("/jobs/1/apply",data={"csrf_token":"test-csrf","resumes":(BytesIO((SAMPLES/"Java_API.pdf").read_bytes()),"sample.pdf")}).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(list(pool.map(submit,range(2))),[302,302])
        self.assertEqual(self.query("SELECT count(*) AS n FROM applications"),[{"n":1}])

    def test_concurrent_opening_change_rejected(self):
        self.user(3)
        def close_then_score(*args):
            db().execute("UPDATE jobs SET state='Closed',revision=revision+1 WHERE id=1")
            return score_evidence(*args)
        with patch("recruitment.score_evidence",side_effect=close_then_score):
            self.assertEqual(self.upload().status_code,409)
        self.assertEqual(self.query("SELECT id FROM applications"),[])

    def test_ties_share_rank(self):
        for uid in (3,4):
            self.user(uid)
            self.upload()
        self.user(1)
        rows=list(csv.DictReader(StringIO(self.c.get("/jobs/1/reports/csv").data.decode("utf-8-sig"))))
        self.assertEqual([r["Rank"] for r in rows],["1","1"])
        self.assertEqual([r["Application"] for r in rows],["TL-0001","TL-0002"])

    def test_production_secret_and_secure_cookie(self):
        with patch.dict(os.environ,{"TALENTLENS_ENV":"production","RESUME_APP_SECRET":""}):
            with self.assertRaisesRegex(RuntimeError,"RESUME_APP_SECRET"):
                create_app({"INSTANCE_DIR":self.tmp.name})
            prod=create_app({"INSTANCE_DIR":self.tmp.name,"SECRET_KEY":"x"*40})
            response=prod.test_client().get("/login",base_url="https://example.test")
        self.assertIn("Secure",response.headers["Set-Cookie"])
        self.assertIn("HttpOnly",response.headers["Set-Cookie"])
        self.assertIn("Strict-Transport-Security",response.headers)

    def test_empty_excel_and_literal_title(self):
        with self.app.app_context():
            db().execute("UPDATE jobs SET title=? WHERE id=1",("=Example opening",))
        self.user(1)
        book=load_workbook(BytesIO(self.c.get("/jobs/1/reports/xlsx?stage=Interview").data))
        self.assertEqual(book["Ranking"].max_row,1)
        self.assertEqual(book["Scoring guide"]["B2"].data_type,"s")
        self.assertEqual(book["Scoring guide"]["B2"].value,"=Example opening")

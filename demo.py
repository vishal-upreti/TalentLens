"""Explicit local demo accounts. Passwords are generated per installation."""
from datetime import datetime,timedelta,timezone
import json
import secrets
from werkzeug.security import generate_password_hash
from database import ROOT,db,transaction,next_job_id
from matcher import required_skills
from recruitment import prepare_document

RECRUITER="recruiter@talentlens.test"
CANDIDATE="candidate@talentlens.test"
EXAMPLES=[
    (0,"Java_API.pdf","Interview",7,False),(0,"Java_Graduate.docx","Shortlisted",5,True),
    (0,"QA_Automation.pdf","In review",3,False),(0,"Interface_Design.docx","Received",0,False),
    (1,"Data_Reporting.docx","Shortlisted",6,False),(1,"Python_ETL.pdf","In review",4,False),
    (1,"Product_Ops.docx","Received",1,False),(2,"QA_Automation.pdf","Interview",9,False),
    (2,"Java_Graduate.docx","Received",2,False),
]


def seed_demo(reset=False,baseline=False):
    users=db().execute("SELECT email,demo FROM users WHERE email IN (?,?)",(RECRUITER,CANDIDATE)).fetchall()
    if users and (len(users)!=2 or not all(r["demo"] for r in users)):
        raise ValueError("A demo address is in use by a different account. Use a separate instance for demo data.")
    if users and not reset:
        return None
    passwords={email:secrets.token_urlsafe(13) for email in (RECRUITER,CANDIDATE)}
    roles=json.loads((ROOT/"samples"/"jobs.json").read_text(encoding="utf-8"))
    now=datetime.now(timezone.utc)
    def stamp(days):
        return (now-timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    with transaction() as conn:
        if users:
            conn.execute("DELETE FROM auth_sessions WHERE user_id IN (SELECT id FROM users WHERE demo=1 AND email IN (?,?))",(RECRUITER,CANDIDATE))
            for email,password in passwords.items():
                conn.execute("UPDATE users SET password_hash=? WHERE demo=1 AND email=?",(generate_password_hash(password),email))
            return passwords
        ids=[]
        for email,name,role in [(RECRUITER,"Demo Recruiter","recruiter"),(CANDIDATE,"Demo Candidate","candidate")]:
            uid=conn.execute("INSERT INTO users(name,email,role,password_hash,demo) VALUES(?,?,?,?,1)",
                (name,email,role,generate_password_hash(passwords[email]))).lastrowid
            ids.append(uid)
        recruiter,candidate=ids
        openings=[]
        for job in roles:
            skills=json.dumps(required_skills(job["required_skills"]))
            jid=conn.execute("INSERT INTO jobs(id,owner_id,title,description,required_skills,mode,created_at) VALUES(?,?,?,?,?,?,?)",
                (next_job_id(conn),recruiter,job["title"],job["description"],skills,"baseline" if baseline else job["mode"],stamp(14))).lastrowid
            openings.append(conn.execute("SELECT * FROM jobs WHERE id=?",(jid,)).fetchone())
        for j,filename,stage,age,linked in EXAMPLES:
            job=openings[j]
            prepared=prepare_document(job,filename,(ROOT/"samples"/filename).read_bytes())
            aid=conn.execute("""INSERT INTO applications(job_id,candidate_id,filename,digest,document,evidence,analysis,
                score,status,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (job["id"],candidate if linked else None,*prepared,stage,stamp(age))).lastrowid
            if stage!="Received":
                conn.execute("""INSERT INTO reviews(application_id,actor_id,previous_status,status,note,created_at)
                    VALUES(?,?,'Received',?,?,?)""",(aid,recruiter,stage,"Illustrative review in the fictional demo.",stamp(age)))
    return passwords

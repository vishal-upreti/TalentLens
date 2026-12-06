"""Role-scoped recruitment services used by the HTML views and admin seed."""
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from flask import abort, g
from werkzeug.utils import secure_filename
from database import db, transaction
from documents import MAX_FILE, MAX_FILES, DocumentError, extract_resume_text
from matcher import project_evidence, required_skills, score_evidence
from semantic import load_model

STAGES = ("Received","In review","Shortlisted","Interview","Closed")


def ref(number):
    return f"TL-{number:04d}"


def readable_job(jid, owner_only=False):
    row=db().execute("SELECT * FROM jobs WHERE id=?",(jid,)).fetchone()
    if not row:
        abort(404)
    if owner_only or g.user["role"]=="recruiter":
        if row["owner_id"]!=g.user["id"]:
            abort(404)
    elif row["state"]!="Open" and not db().execute("SELECT 1 FROM applications WHERE job_id=? AND candidate_id=?",
                                                    (jid,g.user["id"])).fetchone():
        abort(404)
    return row


def application_record(aid):
    row=db().execute("""SELECT a.id,a.job_id,a.candidate_id,a.filename,a.evidence,a.analysis,a.score,
        a.status,a.version,a.created_at,j.owner_id,j.title,j.mode,j.state,u.name AS candidate_name,u.email AS candidate_email
        FROM applications a JOIN jobs j ON j.id=a.job_id LEFT JOIN users u ON u.id=a.candidate_id
        WHERE a.id=? AND (j.owner_id=? OR a.candidate_id=?)""",(aid,g.user["id"],g.user["id"])).fetchone()
    if not row:
        abort(404)
    return row


def rubric_fields(form):
    title,description=form.get("title","").strip(),form.get("description","").strip()
    if not 2<=len(title)<=120 or not 25<=len(description)<=8000:
        raise ValueError("Use a 2–120 character title and a 25–8,000 character description.")
    raw=form.get("required_skills","")
    if len(raw)>1200:
        raise ValueError("Choose a shorter list of required skills.")
    skills=required_skills(raw)
    mode=form.get("mode","hybrid")
    if mode not in ("baseline","hybrid"):
        raise ValueError("Choose a listed scoring mode.")
    if not project_evidence(title+"\n"+description) and not skills:
        raise ValueError("Add recognized work terms or a catalog skill.")
    if mode=="hybrid":
        load_model()
    return title,description,skills,mode


def edit_job(job,fields,expected):
    title,description,skills,mode=fields
    role=project_evidence(title+"\n"+description)
    snapshot=db().execute("SELECT id,digest,evidence FROM applications WHERE job_id=? ORDER BY id",(job["id"],)).fetchall()
    values=[]
    for row in snapshot:
        a=score_evidence(role,row["evidence"],skills,mode)
        values.append((json.dumps(a),a["match_score"],row["id"]))
    with transaction() as conn:
        revision=conn.execute("SELECT revision FROM jobs WHERE id=?",(job["id"],)).fetchone()
        ids=[tuple(r) for r in conn.execute("SELECT id,digest FROM applications WHERE job_id=? ORDER BY id",(job["id"],))]
        if not revision or revision[0]!=expected or ids!=[(r["id"],r["digest"]) for r in snapshot]:
            abort(409,"This opening or its applicant list changed. Reload and try again.")
        conn.execute("UPDATE jobs SET title=?,description=?,required_skills=?,mode=?,revision=revision+1 WHERE id=?",
                     (title,description,json.dumps(skills),mode,job["id"]))
        conn.executemany("UPDATE applications SET analysis=?,score=?,version=version+1 WHERE id=?",values)


def resume_name(raw):
    name=Path((raw or "").replace("\\","/")).name
    suffix=Path(name).suffix.lower()
    if suffix not in (".pdf",".docx"):
        raise DocumentError("Choose a PDF or DOCX resume.")
    return (secure_filename(Path(name).stem)[:110] or "resume")+suffix


def prepare_document(job,filename,data):
    name=resume_name(filename)
    text=extract_resume_text(name,data)
    evidence=project_evidence(text,resume=True)
    role=project_evidence(job["title"]+"\n"+job["description"])
    a=score_evidence(role,evidence,json.loads(job["required_skills"]),job["mode"])
    return name,sha256(data).hexdigest(),data,evidence,json.dumps(a),a["match_score"]


def submit_files(job,files,candidate_id):
    if job["state"]!="Open":
        abort(409,"This opening is closed.")
    files=[f for f in files if f and f.filename]
    if not 1<=len(files)<=(1 if candidate_id else MAX_FILES):
        raise ValueError("Choose one resume." if candidate_id else "Choose between one and ten resumes.")
    ready,issues,ids=[],[],[]
    for f in files:
        try:
            ready.append(prepare_document(job,f.filename,f.read(MAX_FILE+1)))
        except DocumentError as exc:
            issues.append(f"{str(f.filename)[:90]} — {exc}")
    if not ready:
        return ids,issues
    with transaction() as conn:
        current=conn.execute("SELECT state,revision FROM jobs WHERE id=?",(job["id"],)).fetchone()
        if not current or current["state"]!="Open" or current["revision"]!=job["revision"]:
            abort(409,"The opening changed while scoring. Review it and submit again.")
        for item in ready:
            try:
                aid=conn.execute("""INSERT INTO applications(job_id,candidate_id,filename,digest,document,evidence,analysis,score)
                                    VALUES(?,?,?,?,?,?,?,?)""",(job["id"],candidate_id,*item)).lastrowid
                ids.append(aid)
            except sqlite3.IntegrityError:
                issues.append("You already applied to this role." if candidate_id else f"{item[0]} was already imported.")
    return ids,issues


def ranking(jid):
    rows=db().execute("""SELECT id,status,score,analysis,created_at,CASE WHEN score IS NOT NULL
        THEN RANK() OVER (ORDER BY score DESC) END AS position FROM applications WHERE job_id=? ORDER BY score DESC,id""",(jid,))
    return [{**dict(r),"ref":ref(r["id"]),"analysis":json.loads(r["analysis"])} for r in rows]


def filtered(rows,args):
    stage,q=args.get("stage",""),args.get("q","").strip().lower()
    try:
        floor=int(args["min_score"]) if args.get("min_score") else None
        if floor is not None and not 0<=floor<=100:
            raise ValueError
    except ValueError:
        abort(400,"Minimum score must be an integer from 0 to 100.")
    if stage and stage not in STAGES:
        abort(400,"Unknown stage.")
    result=[r for r in rows if (not stage or stage==r["status"]) and
            (floor is None or (r["score"] is not None and r["score"]>=floor)) and
            (not q or q in r["ref"].lower() or any(q in s for s in r["analysis"]["detected_skills"]))]
    if args.get("sort")=="recent":
        result.sort(key=lambda r:(r["created_at"],r["id"]),reverse=True)
    return result

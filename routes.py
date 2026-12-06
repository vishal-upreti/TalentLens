"""HTML endpoints for the candidate portal and recruiter workspace."""
from io import BytesIO
import json

from flask import Blueprint,abort,flash,g,redirect,render_template,request,send_file,url_for
from analytics import dashboard_data
from database import db,transaction,next_job_id
from guidance import guidance
from matcher import CATALOG
from recruitment import STAGES,application_record,edit_job,filtered,ranking,readable_job,ref,rubric_fields,submit_files
from reports import csv_report,pdf_report,weight_note,xlsx_report
from security import login_required
from semantic import ModelUnavailable

web=Blueprint("web",__name__)


@web.app_context_processor
def common():
    return {"ref":ref,"stages":STAGES,"weight_note":weight_note}


@web.get("/")
def index():
    return redirect(url_for("web.dashboard" if g.user else "auth.login"))


@web.get("/dashboard")
@login_required()
def dashboard():
    if g.user["role"]=="recruiter":
        return render_template("dashboard.html",**dashboard_data(g.user["id"],request.args))
    applications=db().execute("""SELECT a.id,a.status,a.score,a.created_at,j.id AS job_id,j.title
        FROM applications a JOIN jobs j ON j.id=a.job_id WHERE a.candidate_id=? ORDER BY a.id DESC""",
        (g.user["id"],)).fetchall()
    return render_template("candidate.html",applications=applications)


@web.get("/jobs")
@login_required()
def jobs():
    if g.user["role"]=="recruiter":
        rows=db().execute("""SELECT j.*,count(a.id) AS applicants FROM jobs j LEFT JOIN applications a
            ON a.job_id=j.id WHERE j.owner_id=? GROUP BY j.id ORDER BY j.id DESC""",(g.user["id"],)).fetchall()
    else:
        rows=db().execute("""SELECT j.*,a.id AS applied FROM jobs j LEFT JOIN applications a
            ON a.job_id=j.id AND a.candidate_id=? WHERE j.state='Open' ORDER BY j.id DESC""",(g.user["id"],)).fetchall()
    return render_template("jobs.html",jobs=rows)


@web.route("/jobs/new",methods=["GET","POST"])
@web.route("/jobs/<int:job_id>/edit",methods=["GET","POST"])
@login_required("recruiter")
def job_form(job_id=None):
    job=readable_job(job_id,True) if job_id is not None else None
    values=dict(job) if job else {"title":"","description":"","mode":"hybrid","required_skills":"[]"}
    values["required_skills"]=", ".join(json.loads(values["required_skills"]))
    if request.method=="POST":
        values.update(request.form)
        try:
            fields=rubric_fields(request.form)
            if job:
                edit_job(job,fields,request.form.get("revision",type=int))
                flash("Opening updated and existing applications rescored.","success")
            else:
                title,desc,skills,mode=fields
                with transaction() as conn:
                    job_id=conn.execute("INSERT INTO jobs(id,owner_id,title,description,required_skills,mode) VALUES(?,?,?,?,?,?)",
                                        (next_job_id(conn),g.user["id"],title,desc,json.dumps(skills),mode)).lastrowid
                flash("Opening published.","success")
            return redirect(url_for("web.job_detail",job_id=job_id))
        except (ValueError,ModelUnavailable) as exc:
            flash(str(exc),"error")
    return render_template("job_form.html",job=job,values=values,catalog=CATALOG)


def filter_args():
    return {k:request.args[k] for k in ("stage","q","min_score","sort") if request.args.get(k)}


@web.get("/jobs/<int:job_id>")
@login_required()
def job_detail(job_id):
    job=readable_job(job_id)
    skills=json.loads(job["required_skills"])
    if g.user["role"]=="candidate":
        own=db().execute("SELECT id,status FROM applications WHERE job_id=? AND candidate_id=?",(job_id,g.user["id"])).fetchone()
        return render_template("opening.html",job=job,skills=skills,own=own)
    rows=ranking(job_id)
    return render_template("job_detail.html",job=job,skills=skills,total=len(rows),rows=filtered(rows,request.args),filters=filter_args())


@web.post("/jobs/<int:job_id>/state")
@login_required("recruiter")
def set_state(job_id):
    readable_job(job_id,True)
    state=request.form.get("state","")
    if state not in ("Open","Closed"):
        abort(400)
    saved=db().execute("UPDATE jobs SET state=?,revision=revision+1 WHERE id=? AND revision=?",
                       (state,job_id,request.form.get("revision",type=int)))
    if saved.rowcount!=1:
        abort(409,"The opening changed. Reload before changing its state.")
    flash("Opening "+("reopened." if state=="Open" else "closed."),"success")
    return redirect(url_for("web.job_detail",job_id=job_id))


@web.post("/jobs/<int:job_id>/apply")
@login_required()
def upload(job_id):
    job=readable_job(job_id)
    candidate=g.user["id"] if g.user["role"]=="candidate" else None
    try:
        ids,issues=submit_files(job,request.files.getlist("resumes"),candidate)
    except (ValueError,ModelUnavailable) as exc:
        ids,issues=[],[str(exc)]
    for message in issues:
        flash(message,"error")
    if ids:
        flash(f"{len(ids)} application(s) received for human review.","success")
        if candidate:
            return redirect(url_for("web.application",app_id=ids[0]))
    return redirect(url_for("web.job_detail",job_id=job_id))


@web.get("/applications/<int:app_id>")
@login_required()
def application(app_id):
    item=application_record(app_id)
    a=json.loads(item["analysis"])
    recruiter=g.user["role"]=="recruiter"
    history=db().execute("""SELECT r.*,u.name AS actor FROM reviews r JOIN users u ON r.actor_id=u.id
        WHERE application_id=? ORDER BY r.id DESC""",(app_id,)).fetchall() if recruiter else []
    questions,tips=guidance(item["title"],a)
    return render_template("application.html",item=item,a=a,recruiter=recruiter,history=history,questions=questions,tips=tips)


@web.get("/applications/<int:app_id>/document")
@login_required()
def download_document(app_id):
    row=db().execute("""SELECT a.document,a.filename FROM applications a JOIN jobs j ON j.id=a.job_id
        WHERE a.id=? AND (a.candidate_id=? OR j.owner_id=?)""",(app_id,g.user["id"],g.user["id"])).fetchone()
    if not row:
        abort(404)
    return send_file(BytesIO(row["document"]),as_attachment=True,download_name=row["filename"],mimetype="application/octet-stream",max_age=0)


@web.post("/applications/<int:app_id>/review")
@login_required("recruiter")
def review(app_id):
    stage,note=request.form.get("stage",""),request.form.get("note","").strip()
    if stage not in STAGES or len(note)>1200:
        abort(400,"Choose a listed stage and keep notes under 1,200 characters.")
    with transaction() as conn:
        item=application_record(app_id)
        if item["version"]!=request.form.get("version",type=int):
            abort(409,"This application changed. Reload before saving.")
        if item["status"]==stage and not note:
            flash("Choose a new stage or add a note.","error")
        else:
            conn.execute("UPDATE applications SET status=?,version=version+1 WHERE id=?",(stage,app_id))
            conn.execute("INSERT INTO reviews(application_id,actor_id,previous_status,status,note) VALUES(?,?,?,?,?)",
                         (app_id,g.user["id"],item["status"],stage,note))
            flash("Review recorded.","success")
    return redirect(url_for("web.application",app_id=app_id))


@web.post("/applications/<int:app_id>/withdraw")
@login_required("candidate")
def withdraw(app_id):
    if request.form.get("confirm")!="yes":
        abort(400,"Confirm removal of this application first.")
    with transaction() as conn:
        item=application_record(app_id)
        conn.execute("DELETE FROM applications WHERE id=? AND candidate_id=?",(item["id"],g.user["id"]))
    flash("Application and its document withdrawn.","success")
    return redirect(url_for("web.dashboard"))


@web.get("/jobs/<int:job_id>/compare")
@login_required("recruiter")
def compare(job_id):
    job=readable_job(job_id,True)
    try:
        ids=list(dict.fromkeys(int(x) for x in request.args.getlist("id")))
    except ValueError:
        abort(400,"Choose applications from this opening.")
    if not 2<=len(ids)<=3:
        flash("Select two or three applications to compare.","error")
        return redirect(url_for("web.job_detail",job_id=job_id))
    rows=[r for r in ranking(job_id) if r["id"] in ids]
    if len(rows)!=len(ids):
        abort(404)
    return render_template("compare.html",job=job,rows=rows,required=json.loads(job["required_skills"]))


@web.get("/jobs/<int:job_id>/reports/<fmt>")
@login_required("recruiter")
def report(job_id,fmt):
    job=readable_job(job_id,True)
    rows=filtered(ranking(job_id),request.args)
    scope="Filters: "+(", ".join(f"{k}={v[:100]}" for k,v in filter_args().items()) or "all applications")
    if fmt=="pdf":
        out,mime=pdf_report(job,rows,scope),"application/pdf"
    elif fmt=="xlsx":
        out,mime=xlsx_report(job,rows,scope),"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    elif fmt=="csv":
        out,mime=csv_report(rows),"text/csv"
    else:
        abort(404)
    return send_file(out,as_attachment=True,download_name=f"TalentLens-job-{job_id}.{fmt}",mimetype=mime,max_age=0)


@web.post("/applications/<int:app_id>/delete")
@login_required("recruiter")
def delete_application(app_id):
    with transaction() as conn:
        item = application_record(app_id)
        if item["owner_id"] != g.user["id"]:
            abort(404)
        if request.form.get("confirm") != "yes":
            abort(400, "Confirm permanent deletion.")
        if request.form.get("version", type=int) != item["version"]:
            abort(409, "This application changed. Reload and review it first.")
        conn.execute("DELETE FROM applications WHERE id=?", (app_id,))
    flash("Application, resume and reviews deleted.", "success")
    return redirect(url_for("web.job_detail", job_id=item["job_id"]))


@web.post("/jobs/<int:job_id>/delete")
@login_required("recruiter")
def delete_job(job_id):
    with transaction() as conn:
        job = readable_job(job_id, True)
        if request.form.get("confirm") != "yes":
            abort(400, "Confirm permanent deletion.")
        if (job["state"] != "Closed" or request.form.get("revision", type=int) != job["revision"]
                or request.form.get("created") != job["created_at"]
                or conn.execute("SELECT 1 FROM applications WHERE job_id=?", (job_id,)).fetchone()):
            abort(409, "Reload the opening. Only closed openings without applications can be deleted.")
        conn.execute("INSERT OR IGNORE INTO retired_jobs VALUES (?)", (job_id,))
        conn.execute("DELETE FROM retired_jobs WHERE highest < (SELECT max(highest) FROM retired_jobs)")
        conn.execute("DELETE FROM jobs WHERE id=?", (job_id,))
    flash("Job deleted.", "success")
    return redirect(url_for("web.jobs"))

"""All dashboard panels share one owner-scoped cohort."""
from collections import Counter
from datetime import datetime, timedelta, timezone
import json

from flask import abort
from database import db
from recruitment import STAGES, ref


def dashboard_data(uid,args):
    jobs=db().execute("SELECT id,title,state FROM jobs WHERE owner_id=? ORDER BY id DESC",(uid,)).fetchall()
    selected,days,stage=args.get("job",""),args.get("days","all"),args.get("stage","")
    if days not in ("all","7","30","90") or stage and stage not in STAGES:
        abort(400,"Choose a listed period and stage.")
    sql="""SELECT a.id,a.job_id,a.score,a.status,a.analysis,a.created_at,j.title FROM applications a
           JOIN jobs j ON j.id=a.job_id WHERE j.owner_id=?"""
    params=[uid]
    if selected:
        if selected not in {str(j["id"]) for j in jobs}:
            abort(404)
        sql+=" AND j.id=?"
        params.append(selected)
    if days!="all":
        sql+=" AND a.created_at>=?"
        params.append((datetime.now(timezone.utc)-timedelta(days=int(days))).strftime("%Y-%m-%d %H:%M:%S"))
    if stage:
        sql+=" AND a.status=?"
        params.append(stage)
    rows=db().execute(sql+" ORDER BY a.created_at DESC,a.id DESC",params).fetchall()
    pipeline=Counter(r["status"] for r in rows)
    bands={"0–24":0,"25–49":0,"50–74":0,"75–100":0}
    gaps,scores=Counter(),[]
    for row in rows:
        gaps.update(json.loads(row["analysis"])["missing_skills"])
        if row["score"] is not None:
            scores.append(row["score"])
            bands[list(bands)[min(3,row["score"]//25)]]+=1
    return dict(jobs=jobs,selected=selected,days=days,stage=stage,count=len(rows),
                open_count=sum(j["state"]=="Open" for j in jobs if not selected or str(j["id"])==selected),
                average=round(sum(scores)/len(scores)) if scores else None,shortlisted=pipeline["Shortlisted"],
                unscored=len(rows)-len(scores),pipeline=[(s,pipeline[s]) for s in STAGES],bands=bands,
                gaps=gaps.most_common(6),recent=[{**dict(r),"ref":ref(r["id"])} for r in rows[:8]])

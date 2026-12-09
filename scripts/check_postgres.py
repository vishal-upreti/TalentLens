"""Run against a disposable PostgreSQL test database only."""
import os
from pathlib import Path
import sqlite3
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from postgres_backend import Postgres
from database import next_job_id

db = Postgres(os.environ["TEST_POSTGRES_URL"])
try:
    db.initialize(Path(__file__).resolve().parents[1])
    db.execute("BEGIN IMMEDIATE")
    uid = db.execute("INSERT INTO users(name,email,role,password_hash) VALUES(?,?,?,?)",
                     ("Test","check@example.invalid","recruiter","disabled")).lastrowid
    jid = next_job_id(db)
    db.execute("INSERT INTO jobs(id,owner_id,title,description,required_skills,mode) VALUES(?,?,?,?,?,?)",
               (jid,uid,"Test","Example","[]","baseline"))
    sql = "INSERT INTO applications(job_id,filename,digest,document,evidence,analysis) VALUES(?,?,?,?,?,?)"
    args = (jid,"sample.pdf","unique",b"sample","{}","{}")
    aid = db.execute(sql,args).lastrowid
    try:
        db.execute(sql,args)
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("Duplicate accepted")
    row = db.execute("SELECT id,document FROM applications WHERE id=?", (aid,)).fetchone()
    assert row["document"] == b"sample" and tuple(row) == (aid,b"sample")
    db.rollback()
finally:
    db.close()

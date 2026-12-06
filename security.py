"""Authentication, server-revocable sessions, invitation and CSRF protection."""
from functools import wraps
import hashlib
import hmac
import re
import secrets
import sqlite3
import time

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from database import db, transaction

auth = Blueprint("auth", __name__)
DUMMY_HASH = generate_password_hash(secrets.token_urlsafe(24))
EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")


def token_hash(value):
    return hashlib.sha256(value.strip().encode()).hexdigest()


def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


def guard_request():
    if request.endpoint == "static":
        return
    g.user = None
    if session.get("sid"):
        g.user = db().execute("""SELECT u.id,u.name,u.email,u.role FROM users u
            JOIN auth_sessions s ON s.user_id=u.id WHERE s.token_hash=? AND s.expires_at>?""",
            (token_hash(session["sid"]), int(time.time()))).fetchone()
        if g.user is None:
            session.clear()
    if request.method == "POST":
        expected, received = session.get("_csrf",""), request.form.get("csrf_token","")
        if not expected or not hmac.compare_digest(expected.encode(), received.encode()):
            abort(400, "This form expired. Reload and try again.")


def login_required(role=None):
    def decorate(view):
        @wraps(view)
        def guarded(*args, **kwargs):
            if g.user is None:
                return redirect(url_for("auth.login"))
            if role and g.user["role"] != role:
                abort(403)
            return view(*args, **kwargs)
        return guarded
    return decorate


def create_invite():
    value = secrets.token_urlsafe(18)
    now = int(time.time())
    with transaction() as conn:
        conn.execute("DELETE FROM recruiter_invites WHERE expires_at<=?", (now,))
        conn.execute("INSERT INTO recruiter_invites VALUES(?,?)",(token_hash(value),now+86400))
    return value


def start_session(uid):
    sid, now = secrets.token_urlsafe(32), int(time.time())
    with transaction() as conn:
        conn.execute("DELETE FROM auth_sessions WHERE expires_at<=?", (now,))
        if session.get("sid"):
            conn.execute("DELETE FROM auth_sessions WHERE token_hash=?", (token_hash(session["sid"]),))
        conn.execute("INSERT INTO auth_sessions VALUES(?,?,?)", (token_hash(sid),uid,now+8*3600))
    session.clear()
    session.permanent = True
    session["sid"] = sid
    csrf_token()


def bucket(scope,value):
    return hmac.new(current_app.secret_key.encode(), (scope+":"+value).encode(), hashlib.sha256).hexdigest()


def reserve_attempt(buckets):
    now = int(time.time())
    with transaction() as conn:
        conn.execute("DELETE FROM login_limits WHERE since<=?", (now-600,))
        for key,cap in buckets:
            row = conn.execute("SELECT attempts FROM login_limits WHERE bucket=?",(key,)).fetchone()
            if row and row[0]>=cap:
                return False
        for key,cap in buckets:
            conn.execute("""INSERT INTO login_limits VALUES(?,1,?) ON CONFLICT(bucket)
                DO UPDATE SET attempts=attempts+1""",(key,now))
    return True


@auth.route("/login",methods=["GET","POST"])
def login():
    if g.user:
        return redirect(url_for("web.dashboard"))
    if request.method=="POST":
        email = request.form.get("email","").strip().lower()[:254]
        password = request.form.get("password","")
        account = bucket("login",email)
        if not reserve_attempt([(account,8),(bucket("ip",request.remote_addr or ""),80)]):
            abort(429,"Too many attempts. Try again in ten minutes.")
        user = db().execute("SELECT id,password_hash FROM users WHERE email=?",(email,)).fetchone()
        hashed = user["password_hash"] if user else DUMMY_HASH
        if len(password)<=160 and check_password_hash(hashed,password) and user:
            db().execute("DELETE FROM login_limits WHERE bucket=?", (account,))
            start_session(user["id"])
            return redirect(url_for("web.dashboard"))
        flash("Email or password did not match.","error")
    return render_template("auth.html",register=False)


@auth.route("/register",methods=["GET","POST"])
def register():
    if g.user:
        return redirect(url_for("web.dashboard"))
    if request.method=="POST":
        if not reserve_attempt([(bucket("register",request.remote_addr or ""),40)]):
            abort(429,"Too many attempts. Try again in ten minutes.")
        form = request.form
        name,email = form.get("name","").strip(),form.get("email","").strip().lower()
        role,password = form.get("role","candidate"),form.get("password","")
        try:
            if not 1<=len(name)<=80 or len(email)>254 or not EMAIL.fullmatch(email):
                raise ValueError("Enter a name and a valid email address.")
            if not 12<=len(password)<=160:
                raise ValueError("Use a password between 12 and 160 characters.")
            if role not in ("candidate","recruiter"):
                raise ValueError("Choose a valid account type.")
            hashed = generate_password_hash(password)
            with transaction() as conn:
                if role=="recruiter":
                    used=conn.execute("DELETE FROM recruiter_invites WHERE token_hash=? AND expires_at>?",
                                      (token_hash(form.get("invite","")),int(time.time())))
                    if used.rowcount!=1:
                        raise ValueError("Enter a valid, unused recruiter invitation.")
                uid=conn.execute("INSERT INTO users(name,email,role,password_hash) VALUES(?,?,?,?)",
                                 (name,email,role,hashed)).lastrowid
            start_session(uid)
            return redirect(url_for("web.dashboard"))
        except sqlite3.IntegrityError:
            flash("This email is unavailable. Use your existing sign-in if you have an account.","error")
        except ValueError as exc:
            flash(str(exc),"error")
    return render_template("auth.html",register=True)


@auth.post("/logout")
def logout():
    if session.get("sid"):
        db().execute("DELETE FROM auth_sessions WHERE token_hash=?", (token_hash(session["sid"]),))
    session.clear()
    return redirect(url_for("auth.login"))

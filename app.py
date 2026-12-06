"""Application factory and Windows-friendly Waitress entry point."""
from datetime import timedelta
import os
from pathlib import Path
import secrets
from tempfile import NamedTemporaryFile

from flask import Flask, render_template, request
from werkzeug.exceptions import HTTPException
from database import close_db, initialize
from security import auth, csrf_token, guard_request


def local_secret(directory):
    target = directory / "session.key"
    if not target.exists():
        with NamedTemporaryFile(dir=directory,delete=False) as tmp:
            tmp.write(secrets.token_hex(32).encode("ascii"))
        try:
            try:
                os.link(tmp.name,target)
            except FileExistsError:
                pass
        finally:
            Path(tmp.name).unlink(missing_ok=True)
    return target.read_text(encoding="ascii").strip()


def create_app(config=None):
    config = config or {}
    instance = Path(config.get("INSTANCE_DIR") or os.getenv("TALENTLENS_INSTANCE")
                    or Path(__file__).resolve().parent/"instance").resolve()
    instance.mkdir(mode=0o700,parents=True,exist_ok=True)
    app = Flask(__name__,instance_path=str(instance))
    production = os.getenv("TALENTLENS_ENV") == "production"
    secret = config.get("SECRET_KEY") or os.getenv("RESUME_APP_SECRET")
    if production and (not secret or len(secret)<32):
        raise RuntimeError("Set a strong RESUME_APP_SECRET in production.")
    app.config.from_mapping(SECRET_KEY=secret or local_secret(instance), DATABASE=str(instance/"recruitment.sqlite3"),
        MAX_CONTENT_LENGTH=16*1024*1024, MAX_FORM_PARTS=48, MAX_FORM_MEMORY_SIZE=256*1024,
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SECURE=production, SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),SESSION_REFRESH_EACH_REQUEST=False)
    app.config.update(config)
    from routes import web
    app.register_blueprint(auth)
    app.register_blueprint(web)
    app.before_request(guard_request)
    app.teardown_appcontext(close_db)
    app.jinja_env.globals["csrf_token"]=csrf_token
    with app.app_context():
        initialize()

    @app.after_request
    def headers(response):
        response.headers.update({"X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY",
            "Referrer-Policy":"same-origin","Content-Security-Policy":
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"})
        if request.endpoint != "static":
            response.headers["Cache-Control"]="no-store, private"
        if production:
            response.headers["Strict-Transport-Security"]="max-age=31536000"
        return response

    @app.errorhandler(HTTPException)
    def http_error(error):
        messages={403:"Your account cannot perform that action.",404:"This item is unavailable.",
                  413:"The request exceeded 16 MiB. Upload fewer or smaller files."}
        return render_template("error.html",code=error.code,message=messages.get(error.code,error.description)),error.code
    return app


if __name__=="__main__":
    from waitress import serve
    port=int(os.getenv("PORT","5000"))
    print(f"Open http://127.0.0.1:{port}",flush=True)
    serve(create_app(),host="127.0.0.1",port=port,threads=4,max_request_body_size=17*1024*1024)

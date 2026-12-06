# GitHub and deployment

## Publish the source

Create an empty repository under your own GitHub account. From the extracted folder containing app.py and .github:

```console
git init
git add .
git status --short
git commit -m "Add TalentLens recruitment and resume analysis system"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/intelligent-recruitment-system.git
git push -u origin main
```

Replace the destination with your repository URL. Commit only fictional fixtures. The supplied .gitignore excludes databases, instance secrets, virtual environments and downloaded model assets. The GitHub Actions workflow installs requirements, downloads the pinned model and runs the checks on Windows/Python 3.12 and 3.13 plus Linux/Python 3.12. Its hosted results appear after the first push.

## Private demonstration

For evaluation, running locally with setup_windows.bat and run_windows.bat is sufficient. A private GitHub Codespace with Python 3.12/3.13 can also run it:

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/restore_model.py
.venv/bin/python manage.py model-check
.venv/bin/python manage.py demo
.venv/bin/python app.py
```

Forward port 5000 from the Codespaces Ports panel and keep its visibility private. GitHub Pages serves static files. This Flask application needs a Python server and persistent storage.

## Persistent host

Use one service instance behind HTTPS with a persistent directory for SQLite. Set TALENTLENS_ENV=production, TALENTLENS_INSTANCE to the private writable directory, and RESUME_APP_SECRET to a strong random secret stored in the host’s settings. Generate the secret with the Python secrets module, for example using secrets.token_hex(32). Keep originals, reviews, database backups and production secrets outside Git.

After cloning the repo, creating a virtual environment, installing requirements and restoring the model:

```bash
.venv/bin/python manage.py init
.venv/bin/python manage.py model-check
.venv/bin/python manage.py invite
.venv/bin/waitress-serve --listen=127.0.0.1:5000 --threads=4 --max-request-body-size=17825792 --call app:create_app
```

Have the HTTPS reverse proxy forward to the loopback listener. Container platforms may require their assigned port and a 0.0.0.0 listener. Production mode requires secure cookies and a separately supplied signing secret, and disables sample seeding. Stop the service before copying the entire SQLite instance for a consistent offline backup.

[Waitress with Flask](https://flask.palletsprojects.com/en/stable/deploying/waitress/) · [Codespaces port forwarding](https://docs.github.com/en/codespaces/developing-in-a-codespace/forwarding-ports-in-your-codespace)

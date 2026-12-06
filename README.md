# AI-Powered Intelligent Recruitment and Resume Analysis System

**TalentLens** is a Flask application for Vishal Upreti’s BCA major project. Candidates apply to a published opening. Recruiters compare resume evidence, see how scores were calculated and record their own decisions. Every submission starts at **Received**.

## Upgrade and use another device

Stop the previous server. Keep a backup of its entire folder. Extract this release separately. If you already have saved data, copy the old instance folder into the new TalentLens folder before setup. Use only one running copy. Existing demo passwords remain valid.

Run setup and start the app as described below. For private remote access install Tailscale on your laptop and phone from https://tailscale.com/download and sign both into your personal network. Run share_private.bat on the laptop, approve HTTPS setup if prompted and open the displayed HTTPS address on the phone. Sign in to TalentLens with the same account. Refresh after edits. Both devices read one SQLite database. Keep the laptop awake, connected and both windows open. Ctrl+C stops foreground sharing. Access is limited to permitted devices on your private network. This is self-hosted.

Recruiters can open an application and expand Delete application. Confirming removes its resume and reviews. To remove a job, close it, remove its applications individually and expand Delete job. Candidates can withdraw their own submissions. Deletion is permanent in the active database.

If Windows blocks the SciPy import, matcher.py uses two-document TF-IDF in standard Python with the same token rules and English stop words. At the 12,000-feature limit tied terms can be selected differently. SBERT still uses the bundled ONNX model. See docs/SCIKIT_LICENSE.txt for the stop word module license.

## Start on Windows 11

1. Extract the complete ZIP in a writable local folder, for example `C:\Projects\TalentLens`. Open the folder containing `app.py`.
2. Use 64-bit Python 3.12 or 3.13 with the Windows launcher. An existing 64-bit Python 3.13 installation is suitable. Check it with `py -0p`.
3. Double-click **setup_windows.bat**. Allow internet access on first setup. It installs the pinned Python requirements and checks the bundled SBERT weights and tokenizer, downloading missing or damaged assets. It checks their SHA-256 hashes, runs model inference and runs 49 tests in temporary databases. After the tests it creates three sample jobs, nine applications and two accounts. Save the generated emails and passwords printed in the window.
4. Double-click **run_windows.bat** and open **http://127.0.0.1:5000**. Use `recruiter@talentlens.test` for the recruiter dashboard. Open a private browser window for `candidate@talentlens.test`.
5. Stop the server with Ctrl+C. Your jobs and reviews survive a restart.

The model, font stack, app and reports work locally after setup. No GPU, paid API, subscription, Node.js or database service is needed.

### Run from PowerShell

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\restore_model.py
.\.venv\Scripts\python.exe manage.py model-check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe manage.py demo
.\.venv\Scripts\python.exe app.py
```

Direct interpreter paths avoid PowerShell activation issues. For a deliberate baseline-only demo after dependencies are installed, run `manage.py demo --baseline` in an empty instance. New hybrid jobs still require the real local model.

## Demonstrate the complete workflow

1. In **Overview**, filter to **Java Backend Developer**. The pipeline counts the stages recruiters actually assigned.
2. In **Job openings**, open that role. Select two applications and choose **Compare selected**. Examine their score, component scores and required skills side by side.
3. Open an application reference. Download the original PDF or DOCX, inspect the exact scoring terms, interview prompts and improvement tips. Record a stage and private note in **Recruiter review**.
4. Filter to the new stage and choose **Export**. PDF, Excel and CSV contain the same selected records. The workbook includes a scoring guide.
5. Use the candidate portal to apply to **Data Analyst** with `samples/Data_Reporting.docx`. The candidate can view their own feedback and withdraw the application.
6. Create a fresh opening to demonstrate bulk imports. Use the role text in `samples/jobs.json` and import `Java_API.pdf` and `Interface_Design.docx` together.

## Administration

| Command, using the virtual environment’s Python | Purpose |
|---|---|
| `python manage.py init` | Initialize an empty SQLite database. First launch also does this. |
| `python manage.py invite` | Print a single-use recruiter invitation valid for 24 hours. Candidates can register directly. |
| `python manage.py demo` | Install fictional data once. Repeating the command preserves the data. |
| `python manage.py demo --reset-passwords` | Regenerate both demo passwords and revoke their old sessions. |
| `python manage.py model-check` | Validate and run the real CPU model. Look for 384 output dimensions. |
| `python scripts/restore_model.py` | Restore missing or mismatched assets from a pinned upstream revision. |

## Scoring

| Setting | TF-IDF | SBERT | Required-skill coverage |
|---|---:|---:|---:|
| Hybrid with requirements | 30% | 40% | 30% |
| Hybrid without requirements | 45% | 55% | — |
| Baseline with requirements | 65% | — | 35% |
| Baseline without requirements | 100% | — | — |

Scores represent document alignment. Job performance and hiring probability have not been validated. The code projects recognized English work terms into both models, excludes account data and filenames, skips identified personal/education sections, and shows the exact terms used. Missing mentions, ambiguous wording and extraction errors require human judgment. A readable resume with no recognized work evidence stays available as **Unscored**. Only the recruiter can change a stage.

### File guide

| Module | Responsibility |
|---|---|
| `app.py`, `security.py`, `database.py`, `schema.sql` | Application factory, authentication, revocable sessions and database schema |
| `recruitment.py`, `routes.py` | Ownership checks, openings, submissions, comparisons and reviews |
| `documents.py`, `matcher.py`, `semantic.py` | In-memory PDF/DOCX parsing, skill evidence, TF-IDF and SBERT |
| `analytics.py`, `reports.py`, `guidance.py` | Dashboard cohorts, filtered exports and personalized feedback |
| `templates/`, `static/` | Responsive web interface and persistent light/dark mode |
| `samples/`, `tests/`, `.github/workflows/` | Demo fixtures, automated tests, optional browser test and CI |

[Audit and phased roadmap](docs/AUDIT_AND_ROADMAP.md) · [Architecture](docs/ARCHITECTURE.md) · [Testing](docs/TESTING.md) · [Viva guide](docs/VIVA.md) · [GitHub and deployment](docs/DEPLOYMENT.md)

### Troubleshooting

- **Python launcher missing.** Install 64-bit Python with the Windows py launcher, then reopen the terminal. The setup script tries 3.12, 3.13 and 3.11 in that order.
- **PyMuPDF error from the midterm.** Open this folder and use its new virtual environment. Its PDF reader is pypdf.
- **ONNX runtime cannot load.** Confirm Python is x64, install the Microsoft Visual C++ x64 runtime if Windows reports a missing runtime DLL, and run `manage.py model-check`.
- **Checksum or network error.** Reconnect during first setup and rerun it. The downloader verifies the revision and replaces incomplete downloads only after verification.
- **Port occupied.** In PowerShell set `$env:PORT="5001"` and relaunch the app from the same shell.
- **Scanned file.** Export a selectable-text PDF or DOCX. External OCR is needed for image-only resumes.
- **Forgot demo password.** Run the demo password-reset command above.

# Testing

This release includes 49 automated tests and an optional browser walkthrough. Check remote access by signing in on two devices, creating a fictional job, refreshing the other device, closing and deleting the job and refreshing again.

## Run

From the project root, after requirements and the two verified model files are installed:

```powershell
.\.venv\Scripts\python.exe manage.py model-check
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The Windows setup runs these automatically and stops if a check fails. Each integration test uses a disposable instance. Use the actual output on your laptop for the evaluation report.

| Test module | Count | Coverage |
|---|---:|---|
| test_matcher.py | 4 | Midterm baseline, score range, no-requirements behavior, phrase boundaries |
| test_scoring.py | 10 | Stable pairs, identity headers and education exclusion, aliases, negations, real model, long input, formula, missing components and tailored feedback |
| test_documents.py | 6 | Valid PDF/DOCX, tables, encryption, scans, size/page limits, wrong structure and filenames |
| test_app.py | 26 | Authentication, sessions, invitations, CSRF, ownership, submissions, job changes, manual reviews, concurrency, ties, reports, SQL state and demo idempotence |

The report checks open PDF bytes with pypdf, spreadsheets with openpyxl and CSV files with a real CSV reader. They check that filters select the same application references across screen and exports.

### Optional browser check

```powershell
.\.venv\Scripts\python.exe -m pip install playwright
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe tests\browser_smoke.py
```

This launches an isolated Waitress server, signs in with both roles and exercises theme persistence, dashboard filtering, job posting, multi-upload, comparison, private review, report download, mobile submission and withdrawal. To use an existing Chromium executable, set BROWSER_EXECUTABLE to its full path.

### Manual acceptance

- Restart after a review and verify that the stage and private note persist.
- Submit a good PDF, a good DOCX and an invalid file in a single recruiter batch. Check each result.
- Use a second candidate account to confirm that the first candidate’s resume is inaccessible.
- Compare two references, filter by stage, and open the exported PDF and Excel.
- Close an opening, verify it no longer accepts new applications, then reopen it.
- After setup, disconnect the internet and repeat a hybrid match. Readable missing evidence stays available to a human reviewer.

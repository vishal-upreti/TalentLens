# Source audit and phased roadmap

The original midterm archive contained 12 files, including Flask routes, a standalone matcher, one Jinja template, CSS/JavaScript, two Windows batch files, requirements, a README, a manual checklist and four matcher tests. The four tests passed during the first inspection.

| Starting point | Upgrade |
|---|---|
| The original pypdf/pdf reader and python-docx extractor already handled paragraphs and Word tables. A bad file did not block every other file. | Retain those extractors and per-file messages. Add content checks, byte/page limits, a parsing worker and private original-document storage for review. |
| The midterm vectorizer fitted the job and all applicants together. Adding a second applicant changed the first resume's lexical result from 23% to 28%. | Fit a separate TF-IDF pair for each job and resume. The regression test adds an unrelated applicant and checks the original result. |
| The existing lexical and coverage formula was 65/35. | Keep the baseline and original matcher entry point. Add a real semantic component in the hybrid rubric. |
| The dashboard counted scores of at least 50% as shortlisted. | New submissions always enter Received. Every human review change records actor, time and previous stage. |
| Results lasted one request. CSV data came from HTML cells. | Store jobs and applications in SQLite. Reuse one ranked, filtered list for the web UI, PDF, Excel and CSV. |
| The app included a known fallback signing secret, debug mode and minimal upload checks. | Generate or supply a private key, run Waitress, apply access and CSRF checks, hash passwords, revoke sessions and bound file parsing. |

## Implementation phases

1. **Foundation.** Add role registration, recruiter invitations, SQLite persistence and job creation/editing/closure.
2. **Document analysis.** Keep the baseline, bound parsing, add stable pairwise comparisons, pinned local SBERT, skill aliases and component explanations.
3. **Recruitment workflows.** Build filtered ranking, comparison, candidate feedback, audited stages, dashboard and reports.
4. **Delivery.** Supply Windows scripts, reproducible sample data, a 46-test suite, GitHub workflow and viva material.

The original project stored no historical records in a database. The upgraded authenticated application replaces the one-shot /analyze form and retains the analyze_candidates Python entry point.

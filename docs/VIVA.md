# Five-minute viva walkthrough

“My midterm project compared text from a job description and several resumes. I kept the PDF and Word readers and the lexical baseline. I found that a new applicant could change the score of an earlier applicant, so I moved to one job/resume pair at a time. The final app stores each explanation and allows a recruiter to decide which applications advance.”

| Time | Show | Explain |
|---|---|---|
| 0:00–0:45 | Overview filtered to the Java role | The application count and stage counts come from stored records. A shortlist requires a recorded human action. |
| 0:45–1:30 | Compare the backend and graduate applications | Both are scored under the same job, skill list, model and weights. |
| 1:30–2:20 | Open the original, work terms and component scores | Recreate the weighted sum from the screen. Required skills are explicit job requirements. |
| 2:20–3:15 | Personalized questions, a private note and a stage change | Questions come from local templates. The review audit records the decision maker and time. |
| 3:15–4:05 | Filter and export the list | The screen, PDF and Excel share the same filter and role check. |
| 4:05–5:00 | Submit Data_Reporting.docx in the candidate portal | The applicant sees personal feedback and can withdraw. |

## Scoring example

In the earlier tested Java sample, text similarity was 56%, semantic similarity 87% and skill coverage 100%. The hybrid formula gives 0.30 × 56 + 0.40 × 87 + 0.30 × 100 = 81.6, rounded to 82%. Use the component values displayed in your own demo if fixtures or package versions differ.

## Short interview answers

- **Why both models?** TF-IDF rewards shared technical wording. SBERT measures related wording in a learned embedding space. Separate components show the contribution of each.
- **Did you train a hiring model?** I use a pretrained English sentence transformer for inference and fit TF-IDF for each document pair. The scoring rubric is an explicit project design choice.
- **Why SQLite?** It is easy to run on a laptop and supports transactions, foreign keys and constraints. It fits a single-server demonstration.
- **What happens without required skills?** Coverage has zero weight. Hybrid uses a 45/55 text/semantic split. Baseline uses text alone.
- **How do two recruiters or browser tabs interact?** Owners can see only their own jobs. A version on each application catches stale reviews and the database records decisions atomically.
- **Can a missing skill mean inability?** It means the parser did not find a recognized mention. A reviewer should inspect the original and ask a relevant question.
- **What would you evaluate next?** Compare rankings with independent, consented reviewer judgments using relevance metrics. Check language, subgroup and extraction errors before interpreting the scores in real hiring.

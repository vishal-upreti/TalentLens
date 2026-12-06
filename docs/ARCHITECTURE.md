# Architecture

## An application from upload to review

The browser submits a CSRF-protected form. Flask checks the user and the job. Each PDF or DOCX is parsed in a subprocess with a 15-second timeout. The extractor retains PDF text or Word paragraphs and table cells. The original is kept in a private database BLOB so the recruiter can check context.

The matcher starts at a recognizable work section when available, drops recognized contact, personal and education fields, and projects remaining text onto a job-related English vocabulary. Simple negation rules handle expressions such as “no experience with Docker”. Aliases normalize terms such as Postgres and SpringBoot. Only the projected work text and required-skill list enter the scoring functions.

TF-IDF uses unigrams/bigrams and cosine similarity for one job/resume pair. MiniLM uses the official quantized ONNX weights and tokenizer, a CPUExecutionProvider, two intra-op threads, and chunks of up to 256 wordpieces. Masked mean pooling excludes padding. The final vector is normalized and its dot product with the role vector is clipped to 0–1. A role-only embedding cache avoids re-encoding a common job repeatedly. Raw identity and filenames are outside both model interfaces.

The score uses the displayed rounded component percentages and configured weights. Each application saves a JSON explanation including weights, mode, rubric and model revision. SQL RANK gives equal scores an equal rank. Stable IDs order ties. A missing entire body of work evidence receives NULL, remains reviewable and is omitted from averages.

## Database schema

| Table | Purpose |
|---|---|
| users | One role per account, case-insensitive unique email, salted password hash and demo flag |
| auth_sessions | Hashed opaque token, owning user and expiry; logout revokes the token |
| recruiter_invites | One-use token hash and expiry checked inside the registration transaction |
| login_limits | Keyed-hash buckets and attempt counts for throttling |
| jobs | Recruiter owner, requirements, mode, open/closed state and optimistic version |
| applications | Job, optional candidate, original bytes, digest, projected evidence, score, stage and version |
| reviews | Application, reviewer, previous/new stage, private note and timestamp |

A request uses one SQLite connection with foreign keys enabled. WAL permits concurrent reads. Transactions keep document, explanation and status consistent. A unique constraint allows one submission per candidate per job. A partial unique index deduplicates recruiter imports within a job. An opening edit checks its version and revalidates the applicant snapshot before replacing all scores atomically. A stale decision form yields HTTP 409. Candidate withdrawal deletes its original and associated reviews in one transaction.

## Limits and security

Each file may be up to 4 MiB, with at most ten per batch and 16 MiB per request. The PDF worker rejects encrypted documents and caps pages at 40. DOCX checks include container structure, entry count and expanded size. Plain-text output is limited to 120,000 characters. Linux applies a parser address-space limit. Windows uses the document and time limits. These checks do not implement malware scanning.

Originals and private review notes are visible only to the relevant parties. Reviewer notes are private to the recruiter. Database storage is not encrypted by the app. Restrict access to the instance folder, protect backups, and terminate HTTPS when hosting. Human oversight and a curated vocabulary reduce exposure to irrelevant text, but cannot prove fairness or job performance. Real use requires independent evaluation and an operational privacy policy.

Locally generated prompts use skill- and role-specific templates. SBERT provides embeddings only. Model gaps and unfamiliar work domains should prompt review of the original document. The stack is suited to a single-server college demo.

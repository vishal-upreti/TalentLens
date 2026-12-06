PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL COLLATE NOCASE UNIQUE,
    role TEXT NOT NULL CHECK(role IN ('candidate','recruiter')),
    password_hash TEXT NOT NULL,
    demo INTEGER NOT NULL DEFAULT 0 CHECK(demo IN (0,1))
);
CREATE TABLE IF NOT EXISTS auth_sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_user ON auth_sessions(user_id);
CREATE TABLE IF NOT EXISTS recruiter_invites (
    token_hash TEXT PRIMARY KEY,
    expires_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS login_limits (
    bucket TEXT PRIMARY KEY, attempts INTEGER NOT NULL, since INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY,
    owner_id INTEGER NOT NULL REFERENCES users(id),
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    required_skills TEXT NOT NULL,
    mode TEXT NOT NULL CHECK(mode IN ('hybrid','baseline')),
    state TEXT NOT NULL DEFAULT 'Open' CHECK(state IN ('Open','Closed')),
    revision INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS jobs_owner ON jobs(owner_id,id);
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    candidate_id INTEGER REFERENCES users(id),
    filename TEXT NOT NULL,
    digest TEXT NOT NULL,
    document BLOB NOT NULL,
    evidence TEXT NOT NULL,
    analysis TEXT NOT NULL,
    score INTEGER CHECK(score BETWEEN 0 AND 100),
    status TEXT NOT NULL DEFAULT 'Received' CHECK(status IN ('Received','In review','Shortlisted','Interview','Closed')),
    version INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(job_id,candidate_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS unique_import ON applications(job_id,digest) WHERE candidate_id IS NULL;
CREATE INDEX IF NOT EXISTS application_rank ON applications(job_id,score DESC,id);
CREATE INDEX IF NOT EXISTS application_candidate ON applications(candidate_id,job_id);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY,
    application_id INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    actor_id INTEGER NOT NULL REFERENCES users(id),
    previous_status TEXT NOT NULL, status TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS review_application ON reviews(application_id,id);
PRAGMA user_version=2;

CREATE TABLE IF NOT EXISTS retired_jobs (highest INTEGER PRIMARY KEY);

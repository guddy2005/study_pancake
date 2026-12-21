import sqlite3
from .config import DB_PATH

def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            job_key TEXT PRIMARY KEY,
            source TEXT NOT NULL,
            source_id TEXT NOT NULL,
            title TEXT,
            company TEXT,
            location TEXT,
            url TEXT,
            posted_at TEXT,
            experience TEXT,
            first_seen TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    columns = [row[1] for row in conn.execute("PRAGMA table_info(jobs)")]
    if "experience" not in columns:
        conn.execute("ALTER TABLE jobs ADD COLUMN experience TEXT")
    conn.commit()
    return conn

def exists(job):
    with connect() as conn:
        row = conn.execute("SELECT 1 FROM jobs WHERE job_key = ?", (job.key,)).fetchone()
        return row is not None

def save(job):
    with connect() as conn:
        conn.execute("""
            INSERT OR IGNORE INTO jobs
            (job_key, source, source_id, title, company, location, url, posted_at, experience)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (job.key, job.source, job.source_id, job.title, job.company,
              job.location, job.url, str(job.posted_at or ""),
              getattr(job, "experience", "") or ""))
        conn.commit()

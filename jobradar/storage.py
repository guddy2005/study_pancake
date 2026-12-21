import hashlib
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .config import DB_PATH, ROOT

DEDUP_INDEX = "idx_jobs_dedup"


def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def dedup_key(job):
    """Canonical cross-source identity: normalized company + title + location."""
    raw = f"{_norm(job.company)}|{_norm(job.title)}|{_norm(job.location)}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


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
            dedup_key TEXT,
            first_seen TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    columns = [row[1] for row in conn.execute("PRAGMA table_info(jobs)")]
    if "experience" not in columns:
        conn.execute("ALTER TABLE jobs ADD COLUMN experience TEXT")
    if "dedup_key" not in columns:
        conn.execute("ALTER TABLE jobs ADD COLUMN dedup_key TEXT")
    conn.execute(
        f"CREATE UNIQUE INDEX IF NOT EXISTS {DEDUP_INDEX} ON jobs(dedup_key)"
    )
    # Backfill dedup keys for rows saved before this column existed.
    rows = conn.execute(
        "SELECT job_key, company, title, location FROM jobs WHERE dedup_key IS NULL"
    ).fetchall()
    for job_key, company, title, location in rows:
        raw = f"{_norm(company)}|{_norm(title)}|{_norm(location)}"
        conn.execute(
            "UPDATE jobs SET dedup_key = ? WHERE job_key = ?",
            (hashlib.sha1(raw.encode("utf-8")).hexdigest(), job_key),
        )
    conn.commit()
    return conn


def exists(job):
    """True when the job was seen before — by source key OR canonical company+title."""
    with connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM jobs WHERE job_key = ? OR dedup_key = ?",
            (job.key, dedup_key(job)),
        ).fetchone()
        return row is not None


def save(job):
    with connect() as conn:
        conn.execute("""
            INSERT OR IGNORE INTO jobs
            (job_key, source, source_id, title, company, location, url, posted_at, experience, dedup_key)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (job.key, job.source, job.source_id, job.title, job.company,
              job.location, job.url, str(job.posted_at or ""),
              getattr(job, "experience", "") or "", dedup_key(job)))
        conn.commit()

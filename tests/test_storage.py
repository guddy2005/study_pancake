import jobradar.storage as storage
from jobradar.models import Job

def _job(source="test", source_id="abc123", title="Fresher React Developer",
         company="Acme", location="Noida"):
    return Job(source=source, source_id=source_id, title=title,
               company=company, location=location,
               url=f"https://example.com/jobs/{source_id}",
               experience="Fresher / Entry-level (0-1 Yrs)")

def test_duplicate_detection(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "jobs.db")
    job = _job()
    assert not storage.exists(job)
    storage.save(job)
    assert storage.exists(job)
    # A genuinely different posting (different title) is not a duplicate.
    other = _job(source_id="xyz789", title="Python Developer")
    assert not storage.exists(other)
    storage.save(other)
    assert storage.exists(other)

def test_save_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "jobs.db")
    job = _job()
    storage.save(job)
    storage.save(job)
    assert storage.exists(job)

def test_cross_source_dedup(tmp_path, monkeypatch):
    """Same company+title+location from two sources counts as one job."""
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "jobs.db")
    a = _job(source="greenhouse", source_id="1")
    b = _job(source="lever", source_id="2")  # same company/title/location
    storage.save(a)
    assert storage.exists(b)
    # Different location is a genuinely different posting.
    c = _job(source="lever", source_id="3", location="Remote - India")
    assert not storage.exists(c)

def test_dedup_key_backfill(tmp_path, monkeypatch):
    """Old rows without dedup_key get backfilled on connect()."""
    import sqlite3
    db = tmp_path / "jobs.db"
    conn = sqlite3.connect(db)
    conn.execute("""CREATE TABLE jobs (job_key TEXT PRIMARY KEY, source TEXT NOT NULL,
        source_id TEXT NOT NULL, title TEXT, company TEXT, location TEXT, url TEXT,
        posted_at TEXT, first_seen TEXT DEFAULT CURRENT_TIMESTAMP)""")
    conn.execute("INSERT INTO jobs (job_key, source, source_id, title, company, location, url) VALUES ('s:1','s','1','T','C','Noida','https://x.com')")
    conn.commit(); conn.close()
    monkeypatch.setattr(storage, "DB_PATH", db)
    storage.connect()
    conn = sqlite3.connect(db)
    row = conn.execute("SELECT dedup_key FROM jobs WHERE job_key='s:1'").fetchone()
    conn.close()
    assert row and row[0]

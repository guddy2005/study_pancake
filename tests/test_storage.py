import jobradar.storage as storage
from jobradar.models import Job

def _job(source_id="abc123", title="Fresher React Developer"):
    return Job(source="test", source_id=source_id, title=title,
               company="Acme", location="Noida",
               url="https://example.com/jobs/abc123",
               experience="Fresher / Entry-level (0-1 Yrs)")

def test_duplicate_detection(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "jobs.db")
    job = _job()
    assert not storage.exists(job)
    storage.save(job)
    assert storage.exists(job)
    # A different job from the same source is not a duplicate.
    other = _job(source_id="xyz789")
    assert not storage.exists(other)
    storage.save(other)
    assert storage.exists(other)

def test_save_is_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "jobs.db")
    job = _job()
    storage.save(job)
    storage.save(job)  # INSERT OR IGNORE: no error, still a single row
    assert storage.exists(job)

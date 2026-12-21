import html
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlparse

import requests

from .config import COMPANIES, ROOT
from .models import Job

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "NCRJobRadar/1.0 (personal job-search utility)"})
TIMEOUT = 20

# Remotive asks that its public API not be polled aggressively; fetch at most once per 20 hours.
REMOTIVE_MIN_INTERVAL_HOURS = 20


def clean_text(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", html.unescape(value)).strip()


def is_valid_url(url):
    try:
        parsed = urlparse(url or "")
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except ValueError:
        return False


def _iso_from_unix(timestamp):
    try:
        return datetime.fromtimestamp(int(timestamp), tz=timezone.utc).isoformat()
    except (TypeError, ValueError, OSError):
        return str(timestamp or "") or None


def greenhouse_jobs(board_token, company=None):
    url = f"https://boards-api.greenhouse.io/v1/boards/{quote(board_token)}/jobs"
    response = SESSION.get(url, params={"content": "true"}, timeout=TIMEOUT)
    response.raise_for_status()
    payload = response.json()
    for item in payload.get("jobs", []):
        location = (item.get("location") or {}).get("name", "")
        yield Job(
            source="greenhouse",
            source_id=str(item.get("id")),
            title=item.get("title", ""),
            company=company or board_token,
            location=location,
            url=item.get("absolute_url", ""),
            description=clean_text(item.get("content", "")),
            posted_at=item.get("updated_at"),
            remote="remote" in location.lower()
        )


def lever_jobs(site, company=None):
    url = f"https://api.lever.co/v0/postings/{quote(site)}"
    response = SESSION.get(url, params={"mode": "json"}, timeout=TIMEOUT)
    response.raise_for_status()
    for item in response.json():
        categories = item.get("categories") or {}
        location = categories.get("location", "")
        desc = " ".join([
            item.get("descriptionPlain", ""),
            item.get("additional", "") if isinstance(item.get("additional"), str) else ""
        ])
        yield Job(
            source="lever",
            source_id=str(item.get("id")),
            title=item.get("text", ""),
            company=company or site,
            location=location,
            url=item.get("hostedUrl", ""),
            description=clean_text(desc),
            posted_at=_iso_from_unix(item.get("createdAt")) if item.get("createdAt") else None,
            remote="remote" in location.lower()
        )


def arbeitnow_jobs():
    url = "https://www.arbeitnow.com/api/job-board-api"
    response = SESSION.get(url, timeout=TIMEOUT)
    response.raise_for_status()
    payload = response.json()
    for item in payload.get("data", []):
        location = item.get("location") or ""
        yield Job(
            source="arbeitnow",
            source_id=str(item.get("slug") or item.get("url", "")),
            title=item.get("title", ""),
            company=item.get("company_name", "Unknown"),
            location=location,
            url=item.get("url", ""),
            description=clean_text(item.get("description", "")),
            posted_at=_iso_from_unix(item.get("created_at")),
            remote=bool(item.get("remote"))
        )


def remotive_jobs():
    url = "https://remotive.com/api/remote-jobs"
    response = SESSION.get(url, params={"category": "software-dev", "limit": 200}, timeout=TIMEOUT)
    response.raise_for_status()
    for item in response.json().get("jobs", []):
        location = item.get("candidate_required_location") or "Remote"
        yield Job(
            source="remotive",
            source_id=str(item.get("id")),
            title=item.get("title", ""),
            company=item.get("company_name", "Unknown"),
            location=location,
            url=item.get("url", ""),
            description=clean_text(item.get("description", "")),
            posted_at=item.get("published"),
            remote=True
        )


def _remotive_state_path():
    return ROOT / "data" / ".remotive_last_fetch"


def _remotive_due():
    path = _remotive_state_path()
    try:
        last = float(path.read_text().strip())
    except (OSError, ValueError):
        return True
    return (time.time() - last) > REMOTIVE_MIN_INTERVAL_HOURS * 3600


def _mark_remotive_fetched():
    path = _remotive_state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(str(time.time()))


def _board_entry(entry):
    """Companies.json entries may be a plain token string or {"token"/"site": ..., "name": ...}."""
    if isinstance(entry, dict):
        return entry
    return {"token": entry, "site": entry, "name": None}


def fetch_all():
    """Yield jobs from configured providers. A provider failure won't stop other sources."""
    for board in COMPANIES.get("greenhouse", []):
        entry = _board_entry(board)
        token = entry.get("token") or entry.get("site")
        try:
            yield from greenhouse_jobs(token, company=entry.get("name"))
        except (requests.RequestException, ValueError, KeyError) as exc:
            print(f"[WARN] Greenhouse ({token}): {exc}")
    for site in COMPANIES.get("lever", []):
        entry = _board_entry(site)
        token = entry.get("site") or entry.get("token")
        try:
            yield from lever_jobs(token, company=entry.get("name"))
        except (requests.RequestException, ValueError, KeyError) as exc:
            print(f"[WARN] Lever ({token}): {exc}")

    try:
        yield from arbeitnow_jobs()
    except (requests.RequestException, ValueError, KeyError) as exc:
        print(f"[WARN] Arbeitnow: {exc}")

    if _remotive_due():
        try:
            count = 0
            for job in remotive_jobs():
                count += 1
                yield job
            _mark_remotive_fetched()
            print(f"[INFO] Remotive: fetched {count} jobs")
        except (requests.RequestException, ValueError, KeyError) as exc:
            print(f"[WARN] Remotive: {exc}")
    else:
        print("[INFO] Remotive skipped (fetched within the last 20 hours)")

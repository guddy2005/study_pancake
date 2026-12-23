import html
import re
import time
from datetime import datetime, timezone
from urllib.parse import quote, urlparse

import requests

from .config import COMPANIES
from .models import Job

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "NCRJobRadar/1.0 (personal job-search utility)"})
TIMEOUT = 20

# Remotive asks that its public API not be polled aggressively; fetch at most once per 20 hours.
REMOTIVE_MIN_INTERVAL_HOURS = 20

# Per-source health stats for the daily summary and monitoring. Reset each process,
# persisted to data/source_stats.json by the runner.
SOURCE_STATS = {}


def _bump(source, fetched=0, error=None):
    st = SOURCE_STATS.setdefault(
        source, {"fetched": 0, "errors": 0, "last_error": None, "last_success": None}
    )
    st["fetched"] += fetched
    if error:
        st["errors"] += 1
        st["last_error"] = str(error)[:300]
    else:
        st["last_success"] = datetime.now(timezone.utc).isoformat()


def _iter_source(source, fn, *args, label=None, **kwargs):
    """Yield jobs from fn while recording per-source fetch/error stats."""
    count = 0
    try:
        for job in fn(*args, **kwargs):
            count += 1
            yield job
        _bump(source, fetched=count)
    except (requests.RequestException, ValueError, KeyError) as exc:
        _bump(source, error=exc)
        print(f"[WARN] {label or source}: {exc}")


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


def _expired(epoch_or_iso):
    """True when a provider-supplied expiry timestamp is in the past."""
    if not epoch_or_iso:
        return False
    try:
        if isinstance(epoch_or_iso, (int, float)) or str(epoch_or_iso).isdigit():
            return float(epoch_or_iso) < time.time()
        dt = datetime.fromisoformat(str(epoch_or_iso).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt < datetime.now(timezone.utc)
    except (ValueError, TypeError):
        return False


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


def himalayas_jobs(pages=5):
    """Himalayas public job API (20 jobs/page, cursor-paginated).
    locationRestrictions lists the countries each remote job accepts."""
    url = "https://himalayas.app/jobs/api"
    cursor = None
    for _ in range(pages):
        params = {"limit": 100}
        if cursor:
            params["cursor"] = cursor
        response = SESSION.get(url, params=params, timeout=TIMEOUT)
        response.raise_for_status()
        payload = response.json()
        for item in payload.get("jobs", []):
            if _expired(item.get("expiryDate")):
                continue
            restrictions = item.get("locationRestrictions") or []
            location = ", ".join(str(r) for r in restrictions) if restrictions else "Remote"
            yield Job(
                source="himalayas",
                source_id=str(item.get("guid") or item.get("applicationLink", "")),
                title=item.get("title", ""),
                company=item.get("companyName", "Unknown"),
                location=location,
                url=item.get("applicationLink") or item.get("guid", ""),
                description=clean_text(item.get("description", "")),
                posted_at=_iso_from_unix(item.get("pubDate")),
                remote=True
            )
        cursor = payload.get("nextCursor")
        if not cursor:
            break


def jobicy_jobs(count=100):
    """Jobicy public remote-jobs API."""
    url = "https://jobicy.com/api/v2/remote-jobs"
    response = SESSION.get(url, params={"count": count, "geo": "india"}, timeout=TIMEOUT)
    response.raise_for_status()
    for item in response.json().get("jobs", []):
        if _expired(item.get("expiryDate")):
            continue
        yield Job(
            source="jobicy",
            source_id=str(item.get("id") or item.get("jobSlug", "")),
            title=item.get("jobTitle", ""),
            company=item.get("companyName", "Unknown"),
            location=item.get("jobGeo") or "Remote",
            url=item.get("url", ""),
            description=clean_text(item.get("jobDescription", "")),
            posted_at=item.get("pubDate"),
            remote=True
        )


def remoteok_jobs():
    """RemoteOK public JSON API (first array element is a legal notice, skipped)."""
    url = "https://remoteok.com/api"
    response = SESSION.get(url, timeout=TIMEOUT)
    response.raise_for_status()
    for item in response.json():
        if not isinstance(item, dict) or not item.get("position"):
            continue
        yield Job(
            source="remoteok",
            source_id=str(item.get("id") or item.get("slug", "")),
            title=item.get("position", ""),
            company=item.get("company", "Unknown"),
            location=item.get("location") or "Remote",
            url=item.get("apply_url") or item.get("url", ""),
            description=clean_text(item.get("description", "")),
            posted_at=item.get("date"),
            remote=True
        )


def workingnomads_jobs():
    """Working Nomads public jobs API (remote-only board)."""
    url = "https://www.workingnomads.com/api/exposed_jobs/"
    response = SESSION.get(url, timeout=TIMEOUT)
    response.raise_for_status()
    for item in response.json():
        yield Job(
            source="workingnomads",
            source_id=str(item.get("url", "")),
            title=item.get("title", ""),
            company=item.get("company_name", "Unknown"),
            location=item.get("location") or "Remote",
            url=item.get("url", ""),
            description=clean_text(item.get("description", "")),
            posted_at=item.get("pub_date"),
            remote=True
        )


def wwr_rss_jobs():
    """We Work Remotely public RSS feed (remote programming jobs).
    Item links point directly at the employer's application page."""
    import xml.etree.ElementTree as ET
    url = "https://weworkremotely.com/categories/remote-programming-jobs.rss"
    response = SESSION.get(url, timeout=TIMEOUT)
    response.raise_for_status()
    root = ET.fromstring(response.content)
    for item in root.iter("item"):
        def tag(name):
            el = item.find(name)
            return (el.text or "").strip() if el is not None else ""
        title = tag("title")
        company = tag("{http://purl.org/dc/elements/1.1/}creator") or title.split(":", 1)[0]
        link = tag("link")
        if not link:
            continue
        yield Job(
            source="wwr",
            source_id=tag("guid") or link,
            title=title.split(":", 1)[-1].strip() if ":" in title else title,
            company=company,
            location="Remote",
            url=link,
            description=clean_text(tag("description")),
            posted_at=tag("pubDate"),
            remote=True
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
    from .config import ROOT
    from pathlib import Path
    return Path(ROOT) / "data" / ".remotive_last_fetch"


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
    """Yield jobs from all configured providers. A provider failure won't stop others."""
    for board in COMPANIES.get("greenhouse", []):
        entry = _board_entry(board)
        token = entry.get("token") or entry.get("site")
        yield from _iter_source("greenhouse", greenhouse_jobs, token,
                                entry.get("name"), label=f"greenhouse:{token}")
    for site in COMPANIES.get("lever", []):
        entry = _board_entry(site)
        token = entry.get("site") or entry.get("token")
        yield from _iter_source("lever", lever_jobs, token,
                                entry.get("name"), label=f"lever:{token}")

    yield from _iter_source("arbeitnow", arbeitnow_jobs)
    yield from _iter_source("himalayas", himalayas_jobs)
    yield from _iter_source("jobicy", jobicy_jobs)
    yield from _iter_source("remoteok", remoteok_jobs)
    yield from _iter_source("workingnomads", workingnomads_jobs)
    yield from _iter_source("wwr", wwr_rss_jobs)

    if _remotive_due():
        count = 0
        try:
            for job in remotive_jobs():
                count += 1
                yield job
            _mark_remotive_fetched()
            _bump("remotive", fetched=count)
            print(f"[INFO] Remotive: fetched {count} jobs")
        except (requests.RequestException, ValueError, KeyError) as exc:
            _bump("remotive", error=exc)
            print(f"[WARN] Remotive: {exc}")
    else:
        _bump("remotive")
        print("[INFO] Remotive skipped (fetched within the last 20 hours)")

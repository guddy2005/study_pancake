import json
from datetime import datetime, timezone, date
from pathlib import Path

from .config import ROOT
from .providers import SOURCE_STATS

DATA_DIR = Path(ROOT) / "data"
SOURCE_STATS_PATH = DATA_DIR / "source_stats.json"
DAILY_PATH = DATA_DIR / "daily_stats.json"


def _load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _location_bucket(location, category=None):
    if category == "ncr":
        return "NCR Local"
    if category == "remote":
        return "Remote India"
    return "Other"


def record_scan(summary):
    """Persist per-source health and accumulate today's daily counters."""
    # Source health snapshot.
    stats = _load_json(SOURCE_STATS_PATH, {})
    for source, st in SOURCE_STATS.items():
        entry = stats.setdefault(source, {"total_fetched": 0, "total_errors": 0})
        entry["total_fetched"] += st.get("fetched", 0)
        entry["total_errors"] += st.get("errors", 0)
        if st.get("last_error"):
            entry["last_error"] = st["last_error"]
        if st.get("last_success"):
            entry["last_success"] = st["last_success"]
    _save_json(SOURCE_STATS_PATH, stats)

    # Daily counters.
    today = date.today().isoformat()
    daily = _load_json(DAILY_PATH, {"days": {}, "sent_summaries": []})
    day = daily.setdefault("days", {}).setdefault(today, {
        "fetched": 0, "matched": 0, "new": 0, "invalid_urls": 0,
        "duplicates": 0, "rejected": {}, "by_source": {}, "by_location": {},
        "by_category": {}, "companies": [], "source_errors": {},
    })
    day["fetched"] += summary.get("fetched", 0)
    day["matched"] += summary.get("matched", 0)
    day["new"] += summary.get("new", 0)
    day["invalid_urls"] += summary.get("invalid_urls", 0)
    day["duplicates"] += summary.get("duplicates", 0)
    for k, v in summary.get("rejected", {}).items():
        day["rejected"][k] = day["rejected"].get(k, 0) + v
    for k, v in summary.get("by_source", {}).items():
        day["by_source"][k] = day["by_source"].get(k, 0) + v
    for k, v in summary.get("by_location", {}).items():
        day["by_location"][k] = day["by_location"].get(k, 0) + v
    for k, v in summary.get("by_category", {}).items():
        day["by_category"][k] = day["by_category"].get(k, 0) + v
    companies = set(day.get("companies", []))
    companies.update(summary.get("companies", []))
    day["companies"] = sorted(companies)
    new_jobs = day.setdefault("new_jobs", [])
    for job in summary.get("new_jobs", [])[:15]:
        new_jobs.append(job)
    day["new_jobs"] = new_jobs[-30:]
    for source, st in SOURCE_STATS.items():
        if st.get("last_error"):
            day["source_errors"][source] = st["last_error"]
    daily.setdefault("sent_summaries", [])
    _save_json(DAILY_PATH, daily)


def _fmt_counts(d):
    return ", ".join(f"{k}: {v}" for k, v in sorted(d.items(), key=lambda x: -x[1])) or "none"


def pending_summaries():
    """Return completed days that have not had a summary sent yet (most recent first)."""
    daily = _load_json(DAILY_PATH, {"days": {}, "sent_summaries": []})
    sent = set(daily.get("sent_summaries", []))
    days = daily.get("days", {})
    today = date.today().isoformat()
    return [d for d in sorted(days.keys(), reverse=True)
            if d < today and d not in sent]


def mark_summary_sent(day):
    daily = _load_json(DAILY_PATH, {"days": {}, "sent_summaries": []})
    sent = daily.setdefault("sent_summaries", [])
    if day not in sent:
        sent.append(day)
    _save_json(DAILY_PATH, daily)


def get_day(day):
    daily = _load_json(DAILY_PATH, {"days": {}, "sent_summaries": []})
    return daily.get("days", {}).get(day, {})


def format_daily_summary(day):
    d = get_day(day)
    lines = [
        f"📊 NCR Job Radar — Daily Summary ({day})",
        "",
        f"• Jobs discovered: {d.get('fetched', 0)}",
        f"• New matches sent: {d.get('new', 0)}",
        f"• Matched (incl. known): {d.get('matched', 0)}",
        f"• NCR local: {d.get('by_category', {}).get('ncr', 0)} | "
        f"Remote India: {d.get('by_category', {}).get('remote', 0)}",
        f"• Companies covered: {len(d.get('companies', []))}",
        f"• Duplicates skipped: {d.get('duplicates', 0)}",
        f"• Invalid URLs skipped: {d.get('invalid_urls', 0)}",
        "",
        f"By source: {_fmt_counts(d.get('by_source', {}))}",
        f"By location: {_fmt_counts(d.get('by_location', {}))}",
        f"Rejected — experience: {d.get('rejected', {}).get('experience', 0)}",
        f"Rejected — location: {d.get('rejected', {}).get('location', 0)}",
        f"Rejected — role/keywords: {sum(v for k, v in d.get('rejected', {}).items() if k != 'experience')}",
    ]
    errors = d.get("source_errors", {})
    if errors:
        lines += ["", "⚠️ Source failures:"]
        lines += [f"• {src}: {err}" for src, err in errors.items()]
    new_jobs = d.get("new_jobs", [])
    if new_jobs:
        lines += ["", "🧾 New matches today:"]
        for job in new_jobs[:15]:
            lines.append(
                f"• {job.get('title', '?')} — {job.get('company', '?')} "
                f"({job.get('location', '?')})\n  {job.get('url', '')}"
            )
    return "\n".join(lines)

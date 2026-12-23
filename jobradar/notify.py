import os
from datetime import datetime, timezone

import requests


def send_telegram(text):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        raise RuntimeError("Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env")
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    response = requests.post(url, data={
        "chat_id": chat_id,
        "text": text,
        "disable_web_page_preview": True
    }, timeout=20)
    response.raise_for_status()
    payload = response.json()
    if not payload.get("ok"):
        raise RuntimeError(f"Telegram API error: {payload}")
    return True


def work_mode(job):
    """Infer On-site / Hybrid / Remote from flags and location text."""
    loc = (job.location or "").lower()
    desc = (getattr(job, "description", "") or "")[:2000].lower()
    if "hybrid" in loc or "hybrid" in desc:
        return "Hybrid"
    if job.remote or "remote" in loc:
        return "Remote"
    return "On-site"


def _age_flag(posted_at):
    """Flag postings older than 14 days so stale jobs are clearly identified."""
    if not posted_at:
        return ""
    try:
        dt = datetime.fromisoformat(str(posted_at).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        days = (datetime.now(timezone.utc) - dt).days
        return f" — ⚠️ {days} days old" if days > 14 else ""
    except (ValueError, TypeError):
        return ""


def format_job(job):
    location = job.location or "Location not specified"
    experience = getattr(job, "experience", "") or "Unknown / not specified"
    mode = getattr(job, "work_mode", "") or work_mode(job)
    posted = job.posted_at or "Not available"
    if getattr(job, "category", "") == "ncr":
        header = "📍 NCR LOCAL JOB"
    elif getattr(job, "category", "") == "remote":
        header = "🌐 REMOTE INDIA JOB"
    else:
        header = "🆕 NCR JOB MATCH"
    return (
        f"{header}\n\n"
        f"💼 {job.title}\n"
        f"🏢 {job.company}\n"
        f"📍 {location}\n"
        f"🏠 Mode: {mode}\n"
        f"💼 Experience: {experience}\n"
        f"🗓 Posted: {posted}{_age_flag(job.posted_at)}\n"
        f"🔎 Source: {job.source}\n"
        f"🔗 {job.url}"
    )

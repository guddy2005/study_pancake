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
    posted = job.posted_at or "Not available"
    return (
        "🆕 NCR JOB MATCH\n\n"
        f"💼 {job.title}\n"
        f"🏢 {job.company}\n"
        f"📍 {location}\n"
        f"💼 Experience: {experience}\n"
        f"🗓 Posted: {posted}{_age_flag(job.posted_at)}\n"
        f"🔎 Source: {job.source}\n"
        f"🔗 {job.url}"
    )

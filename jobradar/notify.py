import os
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

def format_job(job):
    location = job.location or "Location not specified"
    experience = getattr(job, "experience", "") or "Not specified"
    posted = job.posted_at or "Not available"
    return (
        "🆕 NCR JOB MATCH\n\n"
        f"💼 {job.title}\n"
        f"🏢 {job.company}\n"
        f"📍 {location}\n"
        f"💼 Experience: {experience}\n"
        f"🗓 Posted: {posted}\n"
        f"🔎 Source: {job.source}\n"
        f"🔗 {job.url}"
    )

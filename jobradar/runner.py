from .providers import fetch_all, is_valid_url
from .matching import matches, experience_label
from .storage import exists, save
from .notify import send_telegram, format_job

def scan_once(notify=True):
    seen_in_scan = set()
    new_count = 0
    matched_count = 0
    fetched_count = 0
    for job in fetch_all():
        fetched_count += 1
        if not job.title or not is_valid_url(job.url):
            continue
        if job.key in seen_in_scan:
            continue
        seen_in_scan.add(job.key)
        if not matches(job):
            continue
        job.experience = experience_label(job)
        matched_count += 1
        if exists(job):
            continue
        if notify:
            try:
                send_telegram(format_job(job))
            except Exception as exc:
                # Do not save it yet: the next scan can retry the notification.
                print(f"[ERROR] Telegram notification failed; will retry: {exc}")
                continue
        save(job)
        new_count += 1
        print(f"[NEW] {job.title} — {job.company} ({job.location})")
    print(f"[DONE] fetched={fetched_count}, matched={matched_count}, new={new_count}")
    return {"fetched": fetched_count, "matched": matched_count, "new": new_count}

from .providers import fetch_all, SOURCE_STATS, is_valid_url
from .matching import reject_reason, category, experience_label
from .storage import exists, save
from .notify import send_telegram, format_job, work_mode
from . import stats as job_stats


def scan_once(notify=True):
    seen_in_scan = set()
    new_count = 0
    matched_count = 0
    fetched_count = 0
    invalid_urls = 0
    duplicates = 0
    rejected = {}
    by_source = {}
    by_location = {}
    by_category = {"ncr": 0, "remote": 0}
    companies = set()
    new_jobs = []

    for job in fetch_all():
        fetched_count += 1
        source = getattr(job, "source", "unknown")
        by_source[source] = by_source.get(source, 0) + 1
        if not job.title or not is_valid_url(job.url):
            invalid_urls += 1
            continue
        if job.key in seen_in_scan:
            continue
        seen_in_scan.add(job.key)
        reason = reject_reason(job)
        if reason:
            rejected[reason] = rejected.get(reason, 0) + 1
            continue
        job.experience = experience_label(job)
        job.category = category(job)
        job.work_mode = work_mode(job)
        matched_count += 1
        by_category[job.category or "other"] = by_category.get(job.category or "other", 0) + 1
        companies.add(job.company)
        bucket = job_stats._location_bucket(job.location, job.category)
        by_location[bucket] = by_location.get(bucket, 0) + 1
        if exists(job):
            duplicates += 1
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
        new_jobs.append({
            "title": job.title, "company": job.company,
            "location": job.location, "url": job.url,
        })
        print(f"[NEW] {job.title} — {job.company} ({job.location})")

    summary = {
        "fetched": fetched_count,
        "matched": matched_count,
        "new": new_count,
        "invalid_urls": invalid_urls,
        "duplicates": duplicates,
        "rejected": rejected,
        "by_source": by_source,
        "by_location": by_location,
        "by_category": by_category,
        "companies": sorted(companies),
        "new_jobs": new_jobs,
    }
    job_stats.record_scan(summary)
    if notify:
        _send_pending_daily_summaries()
    print(f"[DONE] fetched={fetched_count}, matched={matched_count}, new={new_count}")
    return summary


def _send_pending_daily_summaries():
    for day in job_stats.pending_summaries():
        try:
            send_telegram(job_stats.format_daily_summary(day))
            job_stats.mark_summary_sent(day)
            print(f"[SUMMARY] Sent daily summary for {day}")
        except Exception as exc:
            print(f"[ERROR] Daily summary failed for {day}: {exc}")

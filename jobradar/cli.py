import argparse
import os
import webbrowser
from apscheduler.schedulers.blocking import BlockingScheduler
from .config import SCAN_INTERVAL_MINUTES, PREFERENCES
from .runner import scan_once
from .notify import send_telegram

def search_links():
    roles = [
        "Software Developer", "Software Engineer", "React Developer",
        "MERN Developer", "Frontend Developer", "Full Stack Developer",
        "JavaScript Developer", "Python Developer", "AI Application Developer",
        "Backend Developer", "Application Developer", "UI Developer",
        "Graduate Engineer Trainee", "Associate Software Engineer"
    ]
    places = ["Noida", "Greater Noida", "Gurugram", "Delhi NCR",
              "Bengaluru", "Hyderabad", "Pune", "Remote India"]
    sites = ["linkedin.com/jobs", "naukri.com", "indeed.com", "wellfound.com/jobs",
             "cutshort.io", "instahyre.com", "internshala.com", "foundit.in",
             "shine.com", "freshersworld.com"]
    print("Targeted browser searches (open manually; these sites are not scraped):")
    for place in places:
        for role in roles:
            query = f'site:({" OR ".join(sites)}) "{role}" "{place}" jobs'
            url = "https://www.google.com/search?q=" + __import__("urllib.parse").parse.quote(query)
            print(url)

def main():
    parser = argparse.ArgumentParser(description="NCR Job Radar")
    parser.add_argument("command", choices=["once", "baseline", "run", "test-telegram", "search-links"])
    args = parser.parse_args()

    if args.command == "once":
        scan_once(notify=True)
    elif args.command == "baseline":
        print("[BASELINE] Saving existing matches without Telegram alerts...")
        scan_once(notify=False)
    elif args.command == "run":
        print(f"[START] NCR Job Radar scanning every {SCAN_INTERVAL_MINUTES} minutes.")
        scan_once()
        scheduler = BlockingScheduler(timezone="Asia/Kolkata")
        scheduler.add_job(scan_once, "interval", minutes=SCAN_INTERVAL_MINUTES,
                          id="job_scan", max_instances=1, coalesce=True)
        try:
            scheduler.start()
        except (KeyboardInterrupt, SystemExit):
            print("\n[STOP] Job Radar stopped.")
    elif args.command == "test-telegram":
        send_telegram("✅ NCR Job Radar Telegram test successful. Your job alerts are connected!")
        print("Telegram test sent.")
    elif args.command == "search-links":
        search_links()

if __name__ == "__main__":
    main()

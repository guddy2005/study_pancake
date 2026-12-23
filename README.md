# NCR Job Radar

A personal, open-source-style Python job alert tool that checks configured public job APIs and public company ATS feeds, filters matches for NCR developer roles, deduplicates listings in SQLite, and sends new matches to Telegram.

## What it searches

All API sources are free public job feeds — no paid credentials required.

**Integrated APIs (verified working):**
- **Greenhouse public job boards** — 23 company boards configured (Stripe, Airbnb, Figma, Duolingo, Coinbase, GitLab, Vercel, Reddit, DevRev, Groww, Slice, Porter, TCS, MongoDB, Elastic, Datadog, Canonical, PlanetScale, Algolia, Mozilla, Khan Academy, Turing, Remote.com).
- **Lever public postings** — 7 company sites (Zeta, Cred, Paytm, Meesho, Porter, Neon, Toptal).
- **Arbeitnow public job board API** — no auth.
- **Himalayas public job API** — remote jobs with explicit eligible-country lists; cursor-paginated.
- **Jobicy public remote-jobs API** — geo=india filter.
- **RemoteOK public JSON API** — prefers direct `apply_url` links.
- **Remotive public API** — polled at most once every 20 hours per its usage guidance.

**Search links only (no permitted free API — not scraped):**
LinkedIn, Naukri, Indeed, Wellfound, Cutshort, Instahyre, Internshala, Foundit, Shine, Freshersworld — use `python -m jobradar.cli search-links` to open targeted searches in your browser.

This does **not** scrape any site that prohibits automated access. Coverage depends on the boards you configure; no tool can guarantee every job.

## 1. Setup

Python 3.10+ recommended.

```bash
# Windows PowerShell
py -m venv .venv
.venv\Scripts\Activate.ps1

# Linux/macOS
python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
```

Copy `.env.example` to `.env`, then fill in Telegram details:

```env
TELEGRAM_BOT_TOKEN=123456:replace_me
TELEGRAM_CHAT_ID=replace_me
```

### Create Telegram bot

1. Open Telegram and message `@BotFather`.
2. Run `/newbot`, follow the steps, and copy the bot token.
3. Open your new bot and press **Start**.
4. Get your chat ID:
   - Easiest: open `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates` after sending your bot a message.
   - Find `message.chat.id` in the response.
5. Put token and chat ID in `.env`. Never commit `.env` or share the token.

## 2. Configure job sources

### Company career pages (Greenhouse / Lever)
Edit `config/companies.json`. Every entry was verified against the live public API — do not add tokens without checking they resolve. Entries may be plain strings or objects with a display name: `{"token": "board_token", "name": "Company"}` (Greenhouse) or `{"site": "site-name", "name": "Company"}` (Lever). To verify a token: `curl "https://boards-api.greenhouse.io/v1/boards/<token>/jobs"` or `curl "https://api.lever.co/v0/postings/<site>?mode=json"`.

```json
{
  "greenhouse": ["company_board_token"],
  "lever": ["company-site-name"]
}
```

Entries may also be objects with a display name: `{"token": "board_token", "name": "Company"}` for Greenhouse or `{"site": "site-name", "name": "Company"}` for Lever.

Greenhouse API: `https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs`
Lever API: `https://api.lever.co/v0/postings/{site}?mode=json`

### Preferred roles, locations, and experience
Edit `config/preferences.json`. Defaults target **fresher / 0–1 year NCR developer roles**:

- **Locations (NCR only):** Gurugram/Gurgaon, Noida, Greater Noida, Delhi/New Delhi, Faridabad, Ghaziabad. Bengaluru, Hyderabad, Pune, Mumbai etc. are NOT NCR and are rejected. Remote roles are a **separate category** — only India-friendly ones (India/Worldwide/APAC/generic Remote); roles restricted to the USA, Canada, Europe, or any other country are rejected.
- **Roles:** Software Developer/Engineer, Frontend, React(.js/Native), JavaScript, Node, MERN, Full Stack, Web, Python, Java, Android, iOS, PHP, .NET, Mean, AI/ML Application Developer, Backend, Application, UI Developer, Junior, Associate, Graduate Trainee.
- **Strict role gating:** a bare "engineer" never qualifies — titles must contain a software qualifier (software/backend/frontend/mobile/data/devops/etc.) or a configured role, and non-software disciplines (Field, Sales, Hardware, Network, Civil, Mechanical, Electrical, Robotics, Telecom, Support, Customer, BPO, Test/QA, Solutions, Validator…) are always rejected. Ambiguous "Engineer" titles must show real development responsibilities in the description.
- **Seniority:** Senior/Staff/Principal/Lead/Manager/Director/Mid-level titles and Roman-numeral levels (Engineer II/III/IV…) are excluded.
- **Experience:** `max_experience_years` (default `1`) rejects explicit 2+ year requirements; "preferred"-only mentions don't count. Internships and trainee roles are included. Jobs with no stated experience are labeled **Unknown / not specified**.
- Jobs older than 14 days are flagged with their age in the notification.

## 3. Run

```bash
# One scan now (recommended first test)
python -m jobradar.cli once

# Test Telegram configuration
python -m jobradar.cli test-telegram

# Optional: record current matches silently, so only future discoveries alert
python -m jobradar.cli baseline

# Run every 30 minutes in the foreground
python -m jobradar.cli run

# Or run in the background (Linux/WSL)
./scripts/start_background.sh

# View live logs
 tail -f logs/jobradar.log

# Stop background monitoring
./scripts/stop_background.sh

# Print browser search links for job sites
python -m jobradar.cli search-links
```

Keep `run` active on your laptop/server for continuous monitoring. It scans immediately at startup, then every 30 minutes. On Linux/WSL, `./scripts/start_background.sh` runs it in the background and `./scripts/stop_background.sh` stops it. Your machine and internet must remain available; a background process alone does not guarantee restart after a reboot or WSL shutdown.

## 4. Data, persistence, and monitoring

- SQLite database is stored at `data/jobs.db` (includes a `dedup_key` column — normalized company+title+location — so the same job found on two sources alerts only once).
- **GitHub Actions persistence:** the `job-radar-data` branch holds `data/` (database, Remotive throttle, daily stats). Each run restores it before scanning and commits the updated state back with `GITHUB_TOKEN` — no Actions cache eviction risk. The `job-radar` concurrency group prevents overlapping writes.
- Source health is tracked in `data/source_stats.json` (fetched counts, errors, last success per source) and per-day counters in `data/daily_stats.json`.
- A **daily Telegram summary** (jobs discovered, new matches, by source/location, experience rejections, source failures) is sent once per day on the first scan of a new day.
- Only newly discovered matching jobs are sent to Telegram. Use `baseline` on the first run if you want to avoid receiving alerts for every currently-open matching job.
- Job descriptions are treated as untrusted data; the app does not execute them.
- Respect source API terms, rate limits, robots/access restrictions, and attribution requirements. Remotive is fetched at most once per 20 hours per its published guidance.
- Never put API keys or Telegram tokens in source files or GitHub.

## 5. GitHub

```bash
git init
git add .
git commit -m "Initial NCR Job Radar"
```

`.gitignore` excludes `.env`, database files, and virtual environments.

## Troubleshooting

- **No jobs found:** Add verified Greenhouse/Lever board tokens to `config/companies.json`. Fresher-filtering is strict — most senior or 2+ year roles are intentionally excluded. Rejections are tallied per reason in `data/daily_stats.json`.
- **A source failing:** Other sources continue unaffected; the failure is logged (`[WARN]`) and appears in the daily summary under "Source failures" and in `data/source_stats.json`.
- **GitHub Actions DB issues:** check the "Persist database to data branch" step — it pushes `data/` to the `job-radar-data` branch. If pushes are rejected, another run may have raced (the concurrency group should prevent this).
- **No Telegram message:** Check bot token/chat ID, press Start in the bot chat, then run `python -m jobradar.cli test-telegram`.
- **No duplicates / old jobs:** The first scan records current matches and alerts for newly discovered jobs. You can clear `data/jobs.db` if you intentionally want to re-alert everything.
- **429 / API errors:** Wait and retry; do not increase polling frequency.

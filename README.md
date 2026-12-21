# NCR Job Radar

A personal, open-source-style Python job alert tool that checks configured public job APIs and public company ATS feeds, filters matches for NCR developer roles, deduplicates listings in SQLite, and sends new matches to Telegram.

## What it searches

All sources are free public job feeds — no paid API credentials required.

- **Arbeitnow public job board API** (no auth; EU-focused but includes remote roles).
- **Remotive public API** (remote software jobs; polled at most once every 20 hours per its published usage guidance).
- **Greenhouse public job boards** (configure board tokens for companies you care about).
- **Lever public postings** (configure site names for companies you care about).
- More providers can be added in `jobradar/providers.py`.

This does **not** scrape LinkedIn, Naukri, Indeed, or other sites that prohibit automated access. The project includes a `search_links` command that opens targeted search pages for those sites in your browser. Coverage depends on the APIs and company board IDs you configure; no tool can guarantee every job on every website.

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
Edit `config/companies.json`. Add public board tokens/site names for employers you want to monitor. Examples below are placeholders; replace them with real public board identifiers from the employer's career page URL.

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
Edit `config/preferences.json`. Defaults target **fresher / 0–1 year** roles only:
- Locations: Gurugram/Gurgaon, Noida, Greater Noida, Delhi, Faridabad, Ghaziabad, plus remote roles when `include_remote` is true.
- Roles: Software Developer/Engineer, Frontend, React.js, JavaScript, MERN, Full Stack, Web, Python, AI Application Developer, Junior and Associate roles.
- `max_experience_years` (default `1`): jobs whose description demands more than this many years are excluded, as are Senior/Lead/Principal/Manager/Staff titles via `exclude_keywords`.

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

## 4. Data and safety

- SQLite database is stored at `data/jobs.db`.
- Only newly discovered matching jobs are sent to Telegram. Use `baseline` on the first run if you want to avoid receiving alerts for every currently-open matching job.
- Existing jobs are stored to prevent repeat alerts.
- Job descriptions are treated as untrusted data; the app does not execute them.
- Respect source API terms, rate limits, robots/access restrictions, and attribution requirements.
- Remotive's public API is deliberately not polled every 30 minutes: the app fetches it at most once every 20 hours, per its published usage guidance, and requires source attribution when redistributing its data.
- Never put API keys or Telegram tokens in source files or GitHub.

## 5. GitHub

```bash
git init
git add .
git commit -m "Initial NCR Job Radar"
```

`.gitignore` excludes `.env`, database files, and virtual environments.

## Troubleshooting

- **No jobs found:** Configure more Greenhouse/Lever boards in `config/companies.json`. Fresher-filtering is strict — most senior or 2+ year roles are intentionally excluded, and NCR/remote matches may be rare on the free sources.
- **No Telegram message:** Check bot token/chat ID, press Start in the bot chat, then run `python -m jobradar.cli test-telegram`.
- **No duplicates / old jobs:** The first scan records current matches and alerts for newly discovered jobs. You can clear `data/jobs.db` if you intentionally want to re-alert everything.
- **429 / API errors:** Wait and retry; do not increase polling frequency.

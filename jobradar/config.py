import json
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

def load_json(path, default):
    try:
        return json.loads((ROOT / path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default

PREFERENCES = load_json("config/preferences.json", {})
COMPANIES = load_json("config/companies.json", {"greenhouse": [], "lever": []})
DB_PATH = ROOT / os.getenv("JOB_RADAR_DB", "data/jobs.db")
SCAN_INTERVAL_MINUTES = max(5, int(os.getenv("SCAN_INTERVAL_MINUTES", "30")))

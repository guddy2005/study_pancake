#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"

if [[ ! -x ".venv/bin/python" ]]; then
  echo "Virtual environment not found. Run setup first:"
  echo "  python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"
  exit 1
fi

mkdir -p logs data

if [[ -f "data/jobradar.pid" ]] && kill -0 "$(cat data/jobradar.pid)" 2>/dev/null; then
  echo "NCR Job Radar is already running (PID $(cat data/jobradar.pid))."
  exit 0
fi

nohup .venv/bin/python -m jobradar.cli run >> logs/jobradar.log 2>&1 &
PID=$!
echo "$PID" > data/jobradar.pid
sleep 1

if kill -0 "$PID" 2>/dev/null; then
  echo "NCR Job Radar started in background (PID $PID)."
  echo "Log: $PROJECT_DIR/logs/jobradar.log"
  echo "Watch logs: tail -f logs/jobradar.log"
else
  echo "Job Radar did not stay running. Check logs/jobradar.log"
  exit 1
fi

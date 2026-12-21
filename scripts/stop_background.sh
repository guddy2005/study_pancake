#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"

PID_FILE="data/jobradar.pid"
if [[ ! -f "$PID_FILE" ]]; then
  echo "No PID file found; Job Radar may not be running."
  exit 0
fi

PID="$(cat "$PID_FILE")"
if kill -0 "$PID" 2>/dev/null; then
  kill "$PID"
  echo "Stop signal sent to NCR Job Radar (PID $PID)."
else
  echo "Process $PID is not running."
fi
rm -f "$PID_FILE"

"""Capture the live API's GET responses as the frozen snapshot the static
GitHub Pages demo falls back to when no backend is reachable.

Run with the FastAPI server on localhost:8000:

    python scripts/capture_snapshot.py

Writes frontend/public/snapshot/*.json. No invented numbers: every file
is a verbatim GET response from the real API.
"""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path

BASE = "http://localhost:8000"
OUT = Path(__file__).resolve().parent.parent / "frontend" / "public" / "snapshot"

ENDPOINTS = {
    "health": "/api/health",
    "scenarios": "/api/scenarios",
    "regressions": "/api/regressions",
    "calibration": "/api/calibration",
    "report": "/api/report",
    "cases": "/api/cases",
    "eval": "/api/eval",
    "audit": "/api/audit",
    "platform_runs": "/api/platform/runs",
    "platform_leaderboard": "/api/platform/leaderboard",
    "platform_reviews": "/api/platform/reviews",
    "assistant_quality": "/api/assistant-quality",
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, path in ENDPOINTS.items():
        with urllib.request.urlopen(BASE + path, timeout=30) as response:
            data = json.loads(response.read())
        target = OUT / f"{name}.json"
        target.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        print(f"{name}: {target} ({target.stat().st_size} bytes)")


if __name__ == "__main__":
    main()

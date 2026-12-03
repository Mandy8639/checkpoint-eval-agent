"""Local JSON store for human platform reviews.

Reviews are kept strictly separate from automated verdicts: a review
records what a human reviewer decided about one case of one run, with a
short reason. The store is a single JSON file whose path comes from the
``CHECKPOINT_REVIEW_STORE`` environment variable (default
``platform_data/reviews.local.json``, a runtime file that is gitignored).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_STORE = ROOT / "platform_data" / "reviews.local.json"

VERDICTS = ("agree", "disagree", "needs-follow-up")


def store_path() -> Path:
    override = os.environ.get("CHECKPOINT_REVIEW_STORE")
    return Path(override) if override else DEFAULT_STORE


def load_reviews(path: Path | None = None) -> list[dict]:
    path = path or store_path()
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []


def add_review(review: dict, path: Path | None = None) -> dict:
    """Append a review; assigns a sequential ``RV-NNN`` id. Returns it."""
    path = path or store_path()
    reviews = load_reviews(path)
    stored = {
        "review_id": f"RV-{len(reviews) + 1:03d}",
        "run_id": review.get("run_id", ""),
        "candidate_id": review.get("candidate_id", ""),
        "case_id": review["case_id"],
        "verdict": review["verdict"],
        "reason": review.get("reason", ""),
        "reviewer": review.get("reviewer", ""),
        "automated_verdict": review.get("automated_verdict", ""),
    }
    reviews.append(stored)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(reviews, indent=2) + "\n", encoding="utf-8")
    return stored

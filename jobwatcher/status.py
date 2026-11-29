"""Write data/status.json describing the latest run."""
from __future__ import annotations

import json
from pathlib import Path

from .build import DATA, raw_days

STATUS = DATA / "status.json"
RUNS = DATA / "runs"


def compute_status(history: list[dict], run: dict, days: list[str]) -> dict:
    """history: built rows; run: {"run_time", "date", "sources": [...]}; days: dates with raw files."""
    today = run["date"]
    return {
        "run_time": run["run_time"],
        "first_run_date": days[0] if days else None,
        "days_with_success": len(days),
        "open": sum(1 for r in history if r["status"] == "open"),
        "new_today": sum(1 for r in history if r["first_seen"] == today and not r["first_run"]),
        "removed_today": sum(1 for r in history if r["removed_date"] == today),
        "sources": [
            {"name": s["name"], "employer": s["employer"], "ats": s["ats"],
             "ok": s["ok"], "count": s["count"], "error": s.get("error", "")}
            for s in run["sources"]
        ],
    }


def write_status(status: dict, path: Path = STATUS) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")


def latest_run() -> dict | None:
    files = sorted(RUNS.glob("*.json")) if RUNS.exists() else []
    return json.loads(files[-1].read_text()) if files else None


def days_with_raw() -> list[str]:
    return raw_days()

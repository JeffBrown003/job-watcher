"""Build data/history.csv from the raw files alone.

    python -m jobwatcher.build

The history depends only on data/raw/<date>/<source>.json.gz, so running this again
produces the same file, and a change to a rule (e.g. the title rule) applies to every day.
"""
from __future__ import annotations

import csv
import gzip
import json
import sys
from pathlib import Path

from . import sources as S
from .rules import in_role

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"
HISTORY = DATA / "history.csv"

HISTORY_COLUMNS = S.COLUMNS + [
    "in_role", "first_run", "first_seen", "last_seen", "status", "removed_date",
]


def raw_days(raw_dir: Path = RAW) -> list[str]:
    """Dates (YYYY-MM-DD) that have at least one raw file, oldest first."""
    if not raw_dir.exists():
        return []
    return sorted(d.name for d in raw_dir.iterdir() if d.is_dir() and any(d.glob("*.json.gz")))


def read_raw(path: Path) -> dict:
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return json.load(fh)


def load_day(day_dir: Path, catalog: dict) -> dict[str, list[dict]]:
    """{source_name: [normalized rows]} for every raw file of one day."""
    out = {}
    for path in sorted(day_dir.glob("*.json.gz")):
        name = path.name[: -len(".json.gz")]
        src = catalog.get(name)
        if src is None:  # a source that has since been dropped from the watch list
            continue
        out[name] = S.normalize(src, read_raw(path))
    return out


def apply_day(history: dict[str, dict], day: str, day_rows: dict[str, list[dict]],
              first_day_of_source: dict[str, str]) -> None:
    """Update the history in place with one day's listings.

    - first time seen  -> first_seen = day (first_run = True if this is the source's first raw day)
    - listed today     -> last_seen = day; a removed posting becomes open again (first_seen kept)
    - open, its source has a raw file today, but not listed -> removed with removed_date = day
    Sources without a raw file today are left untouched.
    """
    for source, rows in day_rows.items():
        first_day_of_source.setdefault(source, day)
        listed = set()
        for row in rows:
            pid = row["posting_id"]
            listed.add(pid)
            rec = history.get(pid)
            if rec is None:
                rec = {
                    "first_run": first_day_of_source[source] == day,
                    "first_seen": day,
                }
                history[pid] = rec
            rec.update(row)  # latest title/location/url wins
            rec["in_role"] = in_role(row["title"])
            rec["last_seen"] = day
            rec["status"] = "open"
            rec["removed_date"] = ""
        for pid, rec in history.items():
            if rec["source"] == source and rec["status"] == "open" and pid not in listed:
                rec["status"] = "removed"
                rec["removed_date"] = day


def build_history(raw_dir: Path = RAW, catalog: dict | None = None) -> list[dict]:
    catalog = catalog or S.by_name()
    history: dict[str, dict] = {}
    first_day_of_source: dict[str, str] = {}
    for day in raw_days(raw_dir):
        apply_day(history, day, load_day(raw_dir / day, catalog), first_day_of_source)
    return [history[pid] for pid in sorted(history)]


def _fmt(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return "" if value is None else str(value)


def write_history(rows: list[dict], path: Path = HISTORY) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh, lineterminator="\n")
        writer.writerow(HISTORY_COLUMNS)
        for rec in rows:
            writer.writerow([_fmt(rec.get(c)) for c in HISTORY_COLUMNS])


def main() -> int:
    rows = build_history()
    write_history(rows)
    print(f"wrote {HISTORY.relative_to(ROOT)}: {len(rows)} postings from {len(raw_days())} day(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

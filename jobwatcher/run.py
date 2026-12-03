"""Daily pipeline (run by GitHub Actions):

    python -m jobwatcher.run

1. Call every source and save data/raw/<date>/<source>.json.gz (a failing source writes no file).
   The result of every source is recorded in data/runs/<date>.json.
2. Rebuild data/history.csv from the raw files.
3. Write data/status.json.
4. Open/update today's GitHub Issue and close the previous one.
(The workflow then commits the files.)

A second run on the same UTC day replaces that day's raw files and run record.
"""
from __future__ import annotations

import gzip
import json
import os
import shutil
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from . import sources as S
from .build import RAW, build_history, raw_days, write_history
from .issues import issue_body, publish_issue
from .status import RUNS, compute_status, write_status


def fetch_one(src: dict, day_dir) -> dict:
    result = {"name": src["name"], "employer": src["employer"], "ats": src["ats"], "ok": False, "count": 0}
    try:
        raw = S.fetch(src)
        count = len(S.normalize(src, raw))
        if count == 0:
            raise RuntimeError("board returned no postings")
        day_dir.mkdir(parents=True, exist_ok=True)
        with gzip.open(day_dir / f"{src['name']}.json.gz", "wt", encoding="utf-8") as fh:
            json.dump(raw, fh, ensure_ascii=False, sort_keys=True)
        result.update(ok=True, count=count)
    except Exception as err:
        result["error"] = f"{type(err).__name__}: {err}"[:300]
        traceback.print_exc()
    print(f"  {'OK  ' if result['ok'] else 'FAIL'} {src['name']:<14} {result['count']:>6} {result.get('error', '')}")
    return result


def main() -> int:
    now = datetime.now(timezone.utc)
    date = now.strftime("%Y-%m-%d")
    run_time = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"Job Watcher run {run_time}")

    # 1. fetch — a same-day rerun replaces the day's raw files
    day_dir = RAW / date
    if day_dir.exists():
        shutil.rmtree(day_dir)
    # Workday boards share one rate limit, so they are fetched one at a time in a single
    # worker; the other ATSs run alongside it.
    workday = [s for s in S.SOURCES if s["ats"] == "workday"]
    others = [s for s in S.SOURCES if s["ats"] != "workday"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        wd_future = pool.submit(lambda: [fetch_one(s, day_dir) for s in workday])
        other_results = list(pool.map(lambda s: fetch_one(s, day_dir), others))
        by_name = {r["name"]: r for r in wd_future.result() + other_results}
    results = [by_name[s["name"]] for s in S.SOURCES]
    run = {"run_time": run_time, "date": date, "sources": results}
    RUNS.mkdir(parents=True, exist_ok=True)
    (RUNS / f"{date}.json").write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")

    # 2. history
    history = build_history()
    write_history(history)

    # 3. status
    status = compute_status(history, run, raw_days())
    write_status(status)
    print(f"open={status['open']} new_today={status['new_today']} removed_today={status['removed_today']} "
          f"days_with_success={status['days_with_success']}")

    # 4. issue (never fails the run)
    try:
        repo = os.environ.get("GITHUB_REPOSITORY", "")
        owner, _, name = repo.partition("/")
        site = f"https://{owner.lower()}.github.io/{name}/" if repo else ""
        print(publish_issue(date, issue_body(date, history, status, site)))
    except Exception:
        print("issue step failed:")
        traceback.print_exc()
    return 0


if __name__ == "__main__":
    sys.exit(main())

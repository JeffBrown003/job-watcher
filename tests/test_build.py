"""First-seen, last-seen, removed and reopen logic, and building from raw files."""
import gzip
import json

from jobwatcher.build import build_history, write_history, HISTORY_COLUMNS
from jobwatcher.status import compute_status

CATALOG = {
    "a": {"name": "a", "employer": "Employer A", "ats": "greenhouse", "board": "a"},
    "b": {"name": "b", "employer": "Employer B", "ats": "greenhouse", "board": "b"},
}


def gh(*jobs):
    return {"data": {"jobs": [{"id": j, "title": t, "absolute_url": f"https://x/{j}"} for j, t in jobs]}}


def write_raw(root, day, source, payload):
    d = root / day
    d.mkdir(parents=True, exist_ok=True)
    with gzip.open(d / f"{source}.json.gz", "wt") as fh:
        json.dump(payload, fh)


def by_id(rows):
    return {r["posting_id"]: r for r in rows}


def test_first_seen_last_seen_removed_reopen(tmp_path):
    write_raw(tmp_path, "2026-11-01", "a", gh((1, "Financial Analyst"), (2, "Nurse")))
    write_raw(tmp_path, "2026-11-02", "a", gh((1, "Financial Analyst"), (3, "FP&A Manager")))
    write_raw(tmp_path, "2026-11-03", "a", gh((3, "FP&A Manager"), (2, "Nurse")))
    h = by_id(build_history(tmp_path, CATALOG))

    one, two, three = h["a:1"], h["a:2"], h["a:3"]
    # first raw file of the source -> first_run
    assert one["first_run"] and two["first_run"] and not three["first_run"]
    assert one["first_seen"] == "2026-11-01" and one["last_seen"] == "2026-11-02"
    assert one["status"] == "removed" and one["removed_date"] == "2026-11-03"
    # 2 was removed on 11-02, then listed again on 11-03: open, removed date cleared, first_seen unchanged
    assert two["status"] == "open" and two["removed_date"] == ""
    assert two["first_seen"] == "2026-11-01" and two["last_seen"] == "2026-11-03"
    assert three["first_seen"] == "2026-11-02" and three["status"] == "open"
    assert one["in_role"] and three["in_role"] and not two["in_role"]


def test_missing_raw_file_does_not_remove(tmp_path):
    # source b fails on day 2 (no raw file) -> its postings stay open
    write_raw(tmp_path, "2026-11-01", "a", gh((1, "x")))
    write_raw(tmp_path, "2026-11-01", "b", gh((9, "y")))
    write_raw(tmp_path, "2026-11-02", "a", gh((1, "x")))
    h = by_id(build_history(tmp_path, CATALOG))
    assert h["b:9"]["status"] == "open" and h["b:9"]["last_seen"] == "2026-11-01"
    assert h["a:1"]["last_seen"] == "2026-11-02"


def test_first_run_is_per_source(tmp_path):
    # b's first successful day is day 2, so its postings that day are first-run
    write_raw(tmp_path, "2026-11-01", "a", gh((1, "x")))
    write_raw(tmp_path, "2026-11-02", "a", gh((1, "x"), (2, "x")))
    write_raw(tmp_path, "2026-11-02", "b", gh((5, "y")))
    h = by_id(build_history(tmp_path, CATALOG))
    assert h["b:5"]["first_run"] is True
    assert h["a:2"]["first_run"] is False


def test_rows_sorted_and_rebuild_is_identical(tmp_path):
    raw = tmp_path / "raw"
    write_raw(raw, "2026-11-01", "b", gh((2, "x"), (1, "y")))
    write_raw(raw, "2026-11-01", "a", gh((10, "z")))
    rows = build_history(raw, CATALOG)
    assert [r["posting_id"] for r in rows] == sorted(r["posting_id"] for r in rows)
    out1, out2 = tmp_path / "h1.csv", tmp_path / "h2.csv"
    write_history(rows, out1)
    write_history(build_history(raw, CATALOG), out2)
    assert out1.read_bytes() == out2.read_bytes()
    assert out1.read_text().splitlines()[0] == ",".join(HISTORY_COLUMNS)


def test_status_counts(tmp_path):
    write_raw(tmp_path, "2026-11-01", "a", gh((1, "x"), (2, "x")))
    write_raw(tmp_path, "2026-11-02", "a", gh((2, "x"), (3, "x")))
    rows = build_history(tmp_path, CATALOG)
    run = {"run_time": "2026-11-02T13:00:00Z", "date": "2026-11-02",
           "sources": [{"name": "a", "employer": "Employer A", "ats": "greenhouse", "ok": True, "count": 2}]}
    st = compute_status(rows, run, ["2026-11-01", "2026-11-02"])
    assert st["first_run_date"] == "2026-11-01"
    assert st["days_with_success"] == 2
    assert st["open"] == 2 and st["new_today"] == 1 and st["removed_today"] == 1
    assert st["sources"][0]["ok"] is True and st["sources"][0]["count"] == 2

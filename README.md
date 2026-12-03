# Job Watcher — Financial Analyst / FP&A

[![Tests](https://github.com/JeffBrown003/job-watcher/actions/workflows/tests.yml/badge.svg)](https://github.com/JeffBrown003/job-watcher/actions/workflows/tests.yml)
[![Daily run](https://github.com/JeffBrown003/job-watcher/actions/workflows/daily.yml/badge.svg)](https://github.com/JeffBrown003/job-watcher/actions/workflows/daily.yml)

**Live site:** https://jeffbrown003.github.io/job-watcher/

Every day GitHub Actions runs a Python pipeline that reads the public job boards of
16 Arkansas-area and healthcare employers, compares them with the day before, records
what is new and what is gone, opens a GitHub Issue for the day, and publishes the
result to a GitHub Pages site. The role watched is **Financial Analyst / FP&A**.

## Sources

Every board is read through its applicant tracking system's public JSON API, with no
login and without reading any web page HTML.

| Source (`source`) | Employer | Applicant tracking system | Search term |
|---|---|---|---|
| `walmart` | Walmart (Bentonville, AR) | Workday | `financial analyst` |
| `tyson` | Tyson Foods (Springdale, AR) | Workday | — |
| `jbhunt` | J.B. Hunt (Lowell, AR) | Workday | — |
| `simmons` | Simmons Bank (Pine Bluff / Little Rock, AR) | Workday | — |
| `arkbluecross` | Arkansas Blue Cross Blue Shield (Little Rock, AR) | Workday | — |
| `archildrens` | Arkansas Children's (Little Rock, AR) | Workday | — |
| `uams` | UAMS — Univ. of Arkansas for Medical Sciences (Little Rock, AR) | Workday | — |
| `mercy` | Mercy (hospitals in NW Arkansas) | Workday | `finance` |
| `cvs` | CVS Health | Workday | `finance` |
| `centene` | Centene | Workday | — |
| `elevance` | Elevance Health | Workday | — |
| `davita` | DaVita | Workday | `finance` |
| `oscar` | Oscar Health | Greenhouse | — |
| `cloverhealth` | Clover Health | Greenhouse | — |
| `aledade` | Aledade | Lever | — |
| `abbvie` | AbbVie | SmartRecruiters | — |

**Search terms.** Boards that return more than 5,000 postings are requested with a search
term: **Walmart** (`financial analyst`), **CVS Health** (`finance`, ~17,700 postings
unfiltered) and **Mercy** (`finance`; Workday caps the reported total at 2,000 for this
board, so the true size can't be confirmed under 5,000). **DaVita** (~3,200 postings) is also
read with `finance` starting 2026-12-03 to cut the number of Workday requests after Workday
began rate-limiting the pipeline (HTTP 429). All other boards are read in full.

**Rate limits.** Workday boards are fetched one at a time with a pause between pages. A board
that answers HTTP 429 is retried briefly and then recorded as failed for that day, so the run
always finishes; a failed source writes no raw file and removes nothing from the history.

## Title rule

A posting is **in my role** (`in_role = true`) when its title, lower-cased:

1. mentions **FP&A** or **financial planning**, **or**
2. contains the word **analyst** together with a finance word — *finance/financial, budget,
   treasury, cost, reimbursement, revenue, decision support, investment, pricing, accounting*;

**and** it does not mention *financial aid*, *financial counsel(or)* or *financial clearance*
(student and patient financial-services jobs). The rule is in `jobwatcher/rules.py`.

## Commands

```bash
python -m jobwatcher.build    # build data/history.csv from the raw files alone
python -m jobwatcher.run      # full daily run: fetch, build, status, issue
python -m pytest              # run the tests
```

The pipeline uses only the Python standard library (3.9+); tests need `pip install -r requirements.txt`.

## How it works

1. **Fetch.** Each source is called and its response saved, compressed, to
   `data/raw/<date>/<source>.json.gz`. A failing source writes no raw file that day; the
   result of every source (ok, count, error) is recorded in `data/runs/<date>.json`. A
   second run on the same UTC day deletes and replaces that day's raw files and run record,
   so each day counts once.
2. **Build.** `data/history.csv` is rebuilt from scratch from every raw file, day by day:
   each posting is converted to common columns, marked with the title rule, and the
   first-seen / last-seen / removed / reopened rules are applied. Rows are sorted by
   `posting_id`. Because it depends only on the raw files, re-running the build produces
   the identical file, and a rule change applies to every day.
3. **Status.** `data/status.json` describes the latest run.
4. **Issue.** An issue titled with the date (label `daily-report`) lists the new and removed
   postings with links; the previous day's issue is closed. A same-day rerun updates the
   existing issue.
5. **Commit.** The workflow commits `data/` back to the repository; GitHub Pages republishes.

A run is successful when it finishes and commits, even if some sources failed.

### History rules

- First time a posting is seen → `first_seen` = that day. If it was in the **first raw file of
  its source**, `first_run = true` (it was already open before watching began).
- Every posting a source lists that day → `last_seen` = that day.
- An open posting is marked `removed` with `removed_date` = that day when its source **has a
  raw file that day** and no longer lists it (a failed source removes nothing).
- A removed posting that is listed again becomes `open`, `removed_date` cleared,
  `first_seen` unchanged.

## Data files

**`data/history.csv`** — one row per posting:
`posting_id` (`<source>:<source_id>`), `source`, `source_id`, `employer`, `title`, `location`,
`department`, `posted_date`, `url`, `in_role`, `first_run`, `first_seen`, `last_seen`,
`status` (`open`/`removed`), `removed_date`. Dates are UTC `YYYY-MM-DD`. Columns a source
does not provide are empty (Workday gives no department or absolute posted date; Greenhouse
gives no department without extra calls).

**`data/status.json`** — `run_time` (UTC), `first_run_date`, `days_with_success`, `open`,
`new_today`, `removed_today`, and `sources` (`name`, `ok`, `count`, plus `employer`, `ats`,
`error`).

## Site

| Page | What it shows |
|---|---|
| `index.html` — Today | Last run time, status of every source, the four counts, new and removed postings in the latest run |
| `browse.html` — Browse | Open postings; My role / All switch (role is default); employer, location and days-open filters; title search; sort by first seen; Apply link; ★ shortlist saved in the browser (`localStorage`) |
| `market.html` — Market | Six findings computed in the browser from `history.csv`, each with a heading, explanation and chart |
| `tracker.html` — My Tracker (extra) | Every ★ starred posting with application status (Saved → Preparing → Applied → Interviewing → Offer / Rejected / Not pursuing), apply-by date with countdown and overdue alerts, 1–5 interest rating, notes, and CSV export; stored in the browser (`localStorage`) |

The site is an installable web app (`manifest.webmanifest` + `sw.js`). The service worker
loads pages and data from the network when online and falls back to the last cached copy
when offline.

## Files

| Path | Purpose |
|---|---|
| `jobwatcher/sources.py` | Watch list (employer, ATS, board settings), fetchers for Workday / Greenhouse / Lever / SmartRecruiters, and normalizers to the common columns |
| `jobwatcher/rules.py` | Title rule for Financial Analyst / FP&A |
| `jobwatcher/build.py` | Builds `data/history.csv` from the raw files (`python -m jobwatcher.build`) |
| `jobwatcher/status.py` | Computes and writes `data/status.json` |
| `jobwatcher/issues.py` | Opens/updates the daily GitHub Issue and closes the previous one |
| `jobwatcher/run.py` | Daily pipeline entry point (`python -m jobwatcher.run`) |
| `jobwatcher/__init__.py` | Package marker |
| `tests/test_sources.py` | Tests converting each ATS's JSON to the common columns |
| `tests/test_rules.py` | Tests the title rule |
| `tests/test_build.py` | Tests first-seen, last-seen, removed, reopen, first-run, rebuild, status counts |
| `tests/__init__.py` | Package marker for tests |
| `pytest.ini` | Pytest configuration |
| `requirements.txt` | Test dependency (pytest) |
| `.github/workflows/daily.yml` | Scheduled daily run (13:17 UTC, backup 21:43 UTC) + manual trigger; commits `data/` |
| `.github/workflows/tests.yml` | Runs pytest on every push |
| `data/raw/<date>/<source>.json.gz` | Raw board responses, one file per successful source per day |
| `data/runs/<date>.json` | Result of every source for each day's latest run |
| `data/history.csv` | History of every posting (built from raw files) |
| `data/status.json` | Summary of the latest run |
| `index.html`, `browse.html`, `market.html` | The three required site pages |
| `tracker.html` | Extra page: personal application tracker for starred postings |
| `assets/style.css` | Shared fonts, colors, navigation and layout |
| `assets/app.js` | Shared navigation, animated background, data loading, CSV parser, date helpers, shortlist/tracker storage, service-worker registration |
| `manifest.webmanifest` | Web app manifest (installable) |
| `sw.js` | Service worker (offline support) |
| `icons/` | App icons |
| `.nojekyll` | Serve the site as plain static files on GitHub Pages |
| `.gitignore` | Files git ignores |

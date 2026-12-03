"""Sources: the employers the tool watches, how to fetch each job board, and how to
convert each board's JSON into the common set of columns.

Every board is read through its applicant tracking system's public JSON API
(no login, no HTML scraping).
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

USER_AGENT = "job-watcher/1.0 (student project; daily job-board snapshot)"
TIMEOUT = 45
WORKDAY_DELAY = 0.8  # seconds between Workday page requests

# Each source: slug (used in file names and posting_id), employer name, ATS, and ATS settings.
# "search" is only used for boards that return too many postings (see README).
SOURCES = [
    # --- Workday ---
    {"name": "walmart", "employer": "Walmart", "ats": "workday",
     "host": "walmart.wd504.myworkdayjobs.com", "site": "WalmartExternal", "search": "financial analyst"},
    {"name": "tyson", "employer": "Tyson Foods", "ats": "workday",
     "host": "tysonfoods.wd5.myworkdayjobs.com", "site": "TSN"},
    {"name": "jbhunt", "employer": "J.B. Hunt", "ats": "workday",
     "host": "jbhunt.wd501.myworkdayjobs.com", "site": "Careers"},
    {"name": "simmons", "employer": "Simmons Bank", "ats": "workday",
     "host": "simmonsbank.wd5.myworkdayjobs.com", "site": "SimmonsCareers"},
    {"name": "arkbluecross", "employer": "Arkansas Blue Cross Blue Shield", "ats": "workday",
     "host": "arkbluecross.wd1.myworkdayjobs.com", "site": "ABCBS_External_Careers"},
    {"name": "archildrens", "employer": "Arkansas Children's", "ats": "workday",
     "host": "archildrens.wd1.myworkdayjobs.com", "site": "External_Career_Site"},
    {"name": "uams", "employer": "UAMS", "ats": "workday",
     "host": "uasys.wd5.myworkdayjobs.com", "site": "UAMS_All_Careers"},
    {"name": "mercy", "employer": "Mercy", "ats": "workday",
     "host": "mercy.wd1.myworkdayjobs.com", "site": "mercycareers", "search": "finance"},
    {"name": "cvs", "employer": "CVS Health", "ats": "workday",
     "host": "cvshealth.wd1.myworkdayjobs.com", "site": "CVS_Health_Careers", "search": "finance"},
    {"name": "centene", "employer": "Centene", "ats": "workday",
     "host": "centene.wd5.myworkdayjobs.com", "site": "Centene_External"},
    {"name": "elevance", "employer": "Elevance Health", "ats": "workday",
     "host": "elevancehealth.wd1.myworkdayjobs.com", "site": "ANT"},
    {"name": "davita", "employer": "DaVita", "ats": "workday",
     "host": "davita.wd1.myworkdayjobs.com", "site": "DKC_External", "search": "finance"},
    # --- Greenhouse ---
    {"name": "oscar", "employer": "Oscar Health", "ats": "greenhouse", "board": "oscar"},
    {"name": "cloverhealth", "employer": "Clover Health", "ats": "greenhouse", "board": "cloverhealth"},
    # --- Lever ---
    {"name": "aledade", "employer": "Aledade", "ats": "lever", "board": "aledade"},
    # --- SmartRecruiters ---
    {"name": "abbvie", "employer": "AbbVie", "ats": "smartrecruiters", "board": "AbbVie"},
]

COLUMNS = [
    "posting_id", "source", "source_id", "employer", "title", "location",
    "department", "posted_date", "url",
]


# ---------------------------------------------------------------- HTTP helpers
def _request(url: str, body: dict | None = None) -> object:
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
    if data is not None:
        headers["Content-Type"] = "application/json"
    last_err: Exception | None = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as err:
            last_err = err
            if err.code in (429, 502, 503, 504):  # rate limited / busy: back off and retry
                retry_after = err.headers.get("Retry-After", "") if err.headers else ""
                wait = int(retry_after) if retry_after.isdigit() else 8 * (attempt + 1)
                time.sleep(min(wait, 20))  # keep it short: a blocked board must fail fast so the run finishes
            elif err.code >= 500:
                time.sleep(3 * (attempt + 1))
            else:
                break  # 4xx other than 429 will not fix itself
        except Exception as err:  # network hiccup: retry
            last_err = err
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"{url}: {last_err}")


# ---------------------------------------------------------------- fetchers
def fetch_workday(src: dict) -> dict:
    tenant = src["host"].split(".")[0]
    url = f"https://{src['host']}/wday/cxs/{tenant}/{src['site']}/jobs"
    search = src.get("search", "")
    pages, offset, total = [], 0, None
    while True:
        page = _request(url, {"limit": 20, "offset": offset, "searchText": search, "appliedFacets": {}})
        if not isinstance(page, dict) or "jobPostings" not in page:
            raise RuntimeError("unexpected Workday response")
        page.pop("facets", None)  # filter menus, not postings
        pages.append(page)
        if total is None:
            total = page.get("total") or 0  # Workday only reports total on the first page
        offset += 20
        if not page["jobPostings"] or offset >= total or offset >= 10000:
            break
        time.sleep(WORKDAY_DELAY)  # Workday rate-limits bursts (HTTP 429)
    return {"request": {"url": url, "searchText": search}, "pages": pages}


def fetch_greenhouse(src: dict) -> dict:
    url = f"https://boards-api.greenhouse.io/v1/boards/{src['board']}/jobs"
    return {"request": {"url": url}, "data": _request(url)}


def fetch_lever(src: dict) -> dict:
    url = f"https://api.lever.co/v0/postings/{src['board']}?mode=json"
    return {"request": {"url": url}, "data": _request(url)}


def fetch_smartrecruiters(src: dict) -> dict:
    base = f"https://api.smartrecruiters.com/v1/companies/{src['board']}/postings"
    pages, offset = [], 0
    while True:
        page = _request(f"{base}?limit=100&offset={offset}")
        pages.append(page)
        offset += 100
        if not page.get("content") or offset >= page.get("totalFound", 0) or offset >= 10000:
            break
        time.sleep(0.2)
    return {"request": {"url": base}, "pages": pages}


FETCHERS = {
    "workday": fetch_workday,
    "greenhouse": fetch_greenhouse,
    "lever": fetch_lever,
    "smartrecruiters": fetch_smartrecruiters,
}


def fetch(src: dict) -> dict:
    """Call one source's board and return the raw payload to save."""
    payload = FETCHERS[src["ats"]](src)
    payload["source"] = src["name"]
    payload["ats"] = src["ats"]
    return payload


# ---------------------------------------------------------------- normalizers
def _utc_date(value: str | None) -> str:
    """ISO timestamp (any offset) -> UTC date YYYY-MM-DD; empty if missing/unparseable."""
    if not value:
        return ""
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d")


def _row(src: dict, source_id, title, location="", department="", posted_date="", url="") -> dict:
    source_id = str(source_id).strip()
    return {
        "posting_id": f"{src['name']}:{source_id}",
        "source": src["name"],
        "source_id": source_id,
        "employer": src["employer"],
        "title": (title or "").strip(),
        "location": (location or "").strip(),
        "department": (department or "").strip(),
        "posted_date": posted_date or "",
        "url": url or "",
    }


def normalize_workday(src: dict, raw: dict) -> list[dict]:
    rows = []
    for page in raw.get("pages", []):
        for job in page.get("jobPostings", []):
            path = job.get("externalPath") or ""
            if not path:
                continue
            # externalPath ends with "<Title>_<RequisitionId>", e.g. /job/Little-Rock-AR/Analyst_R0013884
            source_id = path.rsplit("_", 1)[-1] if "_" in path else path.rsplit("/", 1)[-1]
            rows.append(_row(
                src, source_id, job.get("title"),
                location=job.get("locationsText", ""),
                url=f"https://{src['host']}/{src['site']}{path}",
            ))
    return rows


def normalize_greenhouse(src: dict, raw: dict) -> list[dict]:
    rows = []
    for job in (raw.get("data") or {}).get("jobs", []):
        depts = job.get("departments") or []
        rows.append(_row(
            src, job["id"], job.get("title"),
            location=(job.get("location") or {}).get("name", ""),
            department=depts[0].get("name", "") if depts else "",
            posted_date=_utc_date(job.get("first_published")),
            url=job.get("absolute_url", ""),
        ))
    return rows


def normalize_lever(src: dict, raw: dict) -> list[dict]:
    rows = []
    for job in raw.get("data") or []:
        cats = job.get("categories") or {}
        created = job.get("createdAt")
        posted = (datetime.fromtimestamp(created / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
                  if isinstance(created, (int, float)) else "")
        rows.append(_row(
            src, job["id"], job.get("text"),
            location=cats.get("location", ""),
            department=cats.get("department") or cats.get("team") or "",
            posted_date=posted,
            url=job.get("hostedUrl", ""),
        ))
    return rows


def normalize_smartrecruiters(src: dict, raw: dict) -> list[dict]:
    rows = []
    for page in raw.get("pages", []):
        for job in page.get("content", []):
            loc = job.get("location") or {}
            location = loc.get("fullLocation") or ", ".join(
                x for x in (loc.get("city"), loc.get("region"), loc.get("country")) if x)
            rows.append(_row(
                src, job["id"], job.get("name"),
                location=location,
                department=(job.get("department") or {}).get("label", ""),
                posted_date=_utc_date(job.get("releasedDate")),
                url=f"https://jobs.smartrecruiters.com/{src['board']}/{job['id']}",
            ))
    return rows


NORMALIZERS = {
    "workday": normalize_workday,
    "greenhouse": normalize_greenhouse,
    "lever": normalize_lever,
    "smartrecruiters": normalize_smartrecruiters,
}


def normalize(src: dict, raw: dict) -> list[dict]:
    """Convert one raw file into common-column rows, one per unique posting."""
    seen, out = set(), []
    for row in NORMALIZERS[src["ats"]](src, raw):
        if row["source_id"] and row["posting_id"] not in seen:
            seen.add(row["posting_id"])
            out.append(row)
    return out


def by_name() -> dict:
    return {s["name"]: s for s in SOURCES}

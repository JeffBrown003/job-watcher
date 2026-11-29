"""Open (or update) today's GitHub Issue listing new and removed postings, and close earlier ones.

Needs GITHUB_TOKEN and GITHUB_REPOSITORY (set automatically in GitHub Actions).
"""
from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request

LABEL = "daily-report"
MAX_BODY = 60000  # GitHub's limit is 65,536 characters


def _api(method: str, path: str, token: str, body: dict | None = None):
    req = urllib.request.Request(
        f"https://api.github.com{path}",
        data=json.dumps(body).encode() if body is not None else None,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "job-watcher",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        text = resp.read().decode()
        return json.loads(text) if text else None


def _line(r: dict) -> str:
    star = "⭐ " if r["in_role"] else ""
    title = r["title"].replace("[", "(").replace("]", ")")
    loc = f" — {r['location']}" if r["location"] else ""
    return f"- {star}[{title}]({r['url']}) — {r['employer']}{loc}"


def issue_body(date: str, history: list[dict], status: dict, site_url: str = "") -> str:
    new = [r for r in history if r["first_seen"] == date and not r["first_run"]]
    removed = [r for r in history if r["removed_date"] == date]
    key = lambda r: (not r["in_role"], r["employer"], r["title"])  # in-role first
    new.sort(key=key)
    removed.sort(key=key)

    failed = [s["name"] for s in status["sources"] if not s["ok"]]
    head = [
        f"**Job Watcher report for {date}** (run at {status['run_time']})",
        "",
        f"- Open postings: **{status['open']}**",
        f"- New today: **{len(new)}** (⭐ = Financial Analyst / FP&A: {sum(r['in_role'] for r in new)})",
        f"- Removed today: **{len(removed)}**",
        f"- Sources OK: {sum(s['ok'] for s in status['sources'])}/{len(status['sources'])}"
        + (f" (failed: {', '.join(failed)})" if failed else ""),
    ]
    if site_url:
        head.append(f"- Site: {site_url}")

    def section(title: str, rows: list[dict]) -> list[str]:
        return ["", f"## {title} ({len(rows)})", ""] + ([_line(r) for r in rows] or ["_None today._"])

    lines = head + section("New postings", new) + section("Removed postings", removed)
    body, out = "", []
    for ln in lines:
        if len(body) + len(ln) + 200 > MAX_BODY:
            out.append("")
            out.append(f"_List truncated to fit GitHub's size limit — see the site for the full list._")
            break
        out.append(ln)
        body += ln + "\n"
    return "\n".join(out) + "\n"


def publish_issue(date: str, body: str) -> str:
    token = os.environ.get("GITHUB_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not token or not repo:
        return "skipped (no GITHUB_TOKEN / GITHUB_REPOSITORY)"

    try:  # make sure the label exists
        _api("POST", f"/repos/{repo}/labels", token,
             {"name": LABEL, "color": "1f6feb", "description": "Daily Job Watcher report"})
    except Exception:
        pass  # already exists

    q = urllib.parse.urlencode({"state": "open", "labels": LABEL, "per_page": 100})
    open_issues = [i for i in _api("GET", f"/repos/{repo}/issues?{q}", token) if "pull_request" not in i]

    today = next((i for i in open_issues if i["title"] == date), None)
    if today is None:  # also reuse a same-day issue that was closed by mistake
        q2 = urllib.parse.urlencode({"state": "closed", "labels": LABEL, "per_page": 30})
        today = next((i for i in _api("GET", f"/repos/{repo}/issues?{q2}", token) if i["title"] == date), None)

    if today:
        _api("PATCH", f"/repos/{repo}/issues/{today['number']}", token, {"body": body, "state": "open"})
        number, action = today["number"], "updated"
    else:
        number = _api("POST", f"/repos/{repo}/issues", token,
                      {"title": date, "body": body, "labels": [LABEL]})["number"]
        action = "opened"

    for issue in open_issues:
        if issue["number"] != number and issue["title"] < date:
            _api("PATCH", f"/repos/{repo}/issues/{issue['number']}", token,
                 {"state": "closed", "state_reason": "completed"})
    return f"{action} issue #{number}"

"""Conversion of each source type to the common columns."""
from jobwatcher import sources as S

COMMON = set(S.COLUMNS)

WD = {"name": "uams", "employer": "UAMS", "ats": "workday",
      "host": "uasys.wd5.myworkdayjobs.com", "site": "UAMS_All_Careers"}
GH = {"name": "oscar", "employer": "Oscar Health", "ats": "greenhouse", "board": "oscar"}
LV = {"name": "aledade", "employer": "Aledade", "ats": "lever", "board": "aledade"}
SR = {"name": "abbvie", "employer": "AbbVie", "ats": "smartrecruiters", "board": "AbbVie"}


def test_every_source_has_a_known_ats_and_unique_name():
    names = [s["name"] for s in S.SOURCES]
    assert len(names) == len(set(names))
    assert len(S.SOURCES) >= 15
    for s in S.SOURCES:
        assert s["ats"] in S.FETCHERS and s["ats"] in S.NORMALIZERS


def test_workday():
    raw = {"pages": [
        {"total": 2, "jobPostings": [
            {"title": " Financial Analyst ", "externalPath": "/job/Little-Rock-AR/Financial-Analyst_R0091234",
             "locationsText": "Little Rock, AR", "postedOn": "Posted Today", "bulletFields": ["R0091234"]},
            {"title": "Nurse", "externalPath": "/job/Benton/Nurse_R0095555-1", "locationsText": "2 Locations"},
        ]},
        {"total": 0, "jobPostings": [  # duplicate across pages is dropped
            {"title": "Financial Analyst", "externalPath": "/job/Little-Rock-AR/Financial-Analyst_R0091234"},
        ]},
    ]}
    rows = S.normalize(WD, raw)
    assert len(rows) == 2
    r = rows[0]
    assert set(r) == COMMON
    assert r == {
        "posting_id": "uams:R0091234", "source": "uams", "source_id": "R0091234", "employer": "UAMS",
        "title": "Financial Analyst", "location": "Little Rock, AR", "department": "", "posted_date": "",
        "url": "https://uasys.wd5.myworkdayjobs.com/UAMS_All_Careers/job/Little-Rock-AR/Financial-Analyst_R0091234",
    }
    assert rows[1]["source_id"] == "R0095555-1"


def test_greenhouse():
    raw = {"data": {"jobs": [{
        "id": 8245236, "title": "Associate Director, FP&A", "location": {"name": "New York, NY"},
        "absolute_url": "https://oscarhealth.com/careers/jobs?gh_jid=8245236",
        "first_published": "2026-11-17T22:16:26-05:00",
    }]}}
    [r] = S.normalize(GH, raw)
    assert set(r) == COMMON
    assert r["posting_id"] == "oscar:8245236"
    assert r["location"] == "New York, NY"
    assert r["posted_date"] == "2026-11-18"  # converted to UTC
    assert r["department"] == ""
    assert r["url"].endswith("gh_jid=8245236")


def test_lever():
    raw = {"data": [{
        "id": "674eaea9-09cc", "text": "Senior Financial Analyst",
        "categories": {"location": "Fayetteville, AR", "department": "Finance", "team": "FP&A"},
        "createdAt": 1764374400000,  # 2025-11-29T00:00:00Z
        "hostedUrl": "https://jobs.lever.co/aledade/674eaea9-09cc",
    }]}
    [r] = S.normalize(LV, raw)
    assert set(r) == COMMON
    assert r["posting_id"] == "aledade:674eaea9-09cc"
    assert r["title"] == "Senior Financial Analyst"
    assert r["department"] == "Finance"
    assert r["posted_date"] == "2025-11-29"
    assert r["url"] == "https://jobs.lever.co/aledade/674eaea9-09cc"


def test_smartrecruiters():
    raw = {"pages": [{"totalFound": 1, "content": [{
        "id": "3743990017120336", "name": "FP&A Analyst",
        "location": {"city": "North Chicago", "region": "IL", "country": "us",
                     "fullLocation": "North Chicago, IL, United States"},
        "department": {"label": "Finance"}, "releasedDate": "2026-11-29T09:37:25.501Z",
    }]}]}
    [r] = S.normalize(SR, raw)
    assert set(r) == COMMON
    assert r["posting_id"] == "abbvie:3743990017120336"
    assert r["location"] == "North Chicago, IL, United States"
    assert r["department"] == "Finance"
    assert r["posted_date"] == "2026-11-29"
    assert r["url"] == "https://jobs.smartrecruiters.com/AbbVie/3743990017120336"


def test_empty_payloads_give_no_rows():
    assert S.normalize(WD, {"pages": []}) == []
    assert S.normalize(GH, {"data": {"jobs": []}}) == []
    assert S.normalize(LV, {"data": []}) == []
    assert S.normalize(SR, {"pages": [{"content": []}]}) == []

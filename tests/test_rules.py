"""The Financial Analyst / FP&A title rule."""
import pytest

from jobwatcher.rules import in_role


@pytest.mark.parametrize("title", [
    "Financial Analyst",
    "Sr. Financial Analyst",
    "Senior Analyst, Finance",
    "Finance Analyst II",
    "FP&A Analyst",
    "Manager, FP&A",
    "FP & A Senior Manager",
    "Financial Planning and Analysis Manager",
    "Budget Analyst",
    "Reimbursement Analyst",
    "Decision Support Analyst",
    "Treasury Analyst",
    "Senior Cost Accounting Analyst",
])
def test_in_role(title):
    assert in_role(title)


@pytest.mark.parametrize("title", [
    "Registered Nurse",
    "Data Analyst",
    "Business Systems Analyst",
    "Financial Aid Analyst",
    "Patient Financial Counselor",
    "Financial Clearance Specialist",
    "Finance Manager",       # finance but not an analyst / FP&A role
    "Staff Accountant",
    "",
])
def test_not_in_role(title):
    assert not in_role(title)


def test_case_insensitive():
    assert in_role("SENIOR FINANCIAL ANALYST")

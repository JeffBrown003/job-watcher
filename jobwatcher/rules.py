"""Title rule: decides whether a posting is in the Financial Analyst / FP&A role.

A title is IN the role when, after lower-casing, it
  1. mentions FP&A or financial planning (e.g. "FP&A Manager", "Financial Planning Analyst"), OR
  2. contains the word "analyst" AND a finance word:
     finance/financial, budget, treasury, cost, reimbursement, revenue, decision support,
     investment, pricing, accounting;
and it does NOT mention "financial aid", "financial counselor" or "financial clearance"
(patient/student financial-services jobs that are not analysis roles).
"""
from __future__ import annotations

import re

_FPA = re.compile(r"fp\s*&\s*a|fp&amp;a|\bfpa\b|financial planning")
_ANALYST = re.compile(r"\banalyst\b")
_FINANCE_WORD = re.compile(
    r"\bfinanc(e|ial)\b|\bbudget\b|\btreasury\b|\bcost\b|\breimbursement\b|\brevenue\b"
    r"|decision support|\binvestment\b|\bpricing\b|\baccounting\b"
)
_EXCLUDE = re.compile(r"financial aid|financial counsel|financial clearance")


def in_role(title: str) -> bool:
    t = (title or "").lower()
    if _EXCLUDE.search(t):
        return False
    if _FPA.search(t):
        return True
    return bool(_ANALYST.search(t) and _FINANCE_WORD.search(t))

"""How July pension increases accumulate, shared by the one-retiree costing and the financing view.

O.M. 9(3)R-6/2024-403 (1 January 2025) makes each increase a share of a baseline pension and says the baseline "will be
reviewed by Pay and Pension Committee after every 3 years". Three methods are offered: no review (the default),
a review every three years that resets the baseline to the pension then being drawn (an assumed reading of that
sentence), and compounding (an upper bound).
"""
from __future__ import annotations

REVIEW_YEARS = 3
BASELINE_FY = 2025                      # baseline date 30.06.2025 is the end of FY2025; the O.M. is dated 01.01.2025
INCREASE_METHODS = {"baseline": (False, None), "baseline_review": (False, REVIEW_YEARS), "compounding": (True, None)}


def review_follows(fiscal_year: int, review_years: int | None) -> bool:
    """True if the baseline is reset after the July increase of `fiscal_year` (first reset after FY2028 for 3 years)."""
    return bool(review_years) and fiscal_year > BASELINE_FY and (fiscal_year - BASELINE_FY) % review_years == 0

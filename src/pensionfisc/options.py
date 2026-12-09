"""Design-option costing for one new retiree: commuted share, averaging window and indexation rule.

One BPS-16-maximum retiree, superannuating at 60 with 30 years' service on 1 January 2027 (FY2027), valued at the
date of retirement in nominal rupees. Only rules read from primary sources enter the headline cost: the 7/300
formula, the 24-month averaging rule (a 36-month window is a hypothetical option), the 2001 commutation table, the
restoration of the commuted portion after 12 years, the 75% family pension, the 7% increase of 1 July 2026 that
O.M. 4(1)/REG.6/2026 para 2 extends to those retiring on or after that date, and the retained increases of 2022 and
2025 that its para 3 names. The other retained increases and the medical allowance are costed
separately (`pv_unverified_extra`) because the rules for retirees from FY2027 are unverified (see
data/pakistan/retained_increases.csv).

Increases follow the indexation method in force since 1 January 2025: each increase is a share of a fixed baseline
pension, so they add up rather than compound (O.M. F.No.9(3)R-6/2024-403). Compounding is a labelled upper bound.
Under a review of that baseline every three years (O.M. para (d); an assumed reading, off by default) the baseline is reset
to the pension being drawn, the retained increases included; the restored commuted portion and the medical allowance keep
their own baselines. Increases take effect on 1 July. A retirement on 1 January therefore draws each year's pension half at the old level and
half at the new one, which the annual steps average. The restored commuted portion is assumed to receive the same
increases as the pension (an assumption; if it were restored at its nominal value its present value would be lower).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from itertools import product
from typing import Any

from pensionfisc import cohort, datasets, db, demography, indexation, retirees
from pensionfisc.cohort_engine import alive_probability, widowed_probability
from pensionfisc.increase_method import INCREASE_METHODS, review_follows
from pensionfisc.scheme import load_scheme

PAK = load_scheme("pakistan", "federal_civil_db")
RETIREMENT_FY = 2027
RETIREMENT_DATE = date(2027, 1, 1)
RETIREMENT_AGE = 60
SERVICE_YEARS = 30
GRADE = 16
HORIZON_YEARS = 41                       # to age 101
MONTHS_PER_YEAR = 12
VERIFIED_RETAINED_EFFECTIVE = (date(2022, 7, 1), date(2025, 7, 1), date(2026, 7, 1))   # O.M. 4(1)/REG.6/2026 paras 2 and 3
MARRIED_SHARE = 0.80                     # assumption, as in the cohort engine (A13)
SPOUSE_AGE_GAP = 3
LATEST_E0 = 67.8                         # Economic Survey of Pakistan 2025-26, Table 11.1: life expectancy at birth, 2024
LIFE_TABLE_YEAR = 2024

RULES = {"two_year_cpi": (2, 1.0), "scenario_80pct_three_year": (3, 0.8)}   # (years averaged, share of the average)
GRID_COMMUTED_SHARES = (0.25, 0.35)
GRID_AVERAGING_MONTHS = (24, 36)
GRID_LONG_RUN_CPI_PCT = (5.0, 7.0, 9.0)
GRID_DISCOUNT_RATES = (0.08, 0.10, 0.12)


@dataclass(frozen=True)
class RetireeOption:
    commuted_share: float = 0.35
    averaging_months: int = 24
    indexation_rule: str = "two_year_cpi"
    long_run_cpi_pct: float = 7.0         # CPI inflation from FY2027 on; FY2021-FY2026 are actual
    compounding: bool = False             # False = baseline method in force since 2025; True = upper bound
    review_years: int | None = None       # baseline reviewed every n years (O.M. 9(3)R-6/2024-403 para (d)); None = never
    include_unverified_items: bool = False
    discount_rate: float = 0.10


@dataclass(frozen=True)
class RetireeCost:
    pensionable_pay: float
    gross_pension: float
    net_pension: float
    lump_sum: float
    pv_lump_sum: float
    pv_pension: float
    pv_restoration: float
    pv_unverified_extra: float
    pv_total: float


def pay_before_retirement(retirement_date: date, months: int) -> list[float]:
    """Monthly basic pay of the reference retiree for the `months` before retirement, oldest first."""
    scales = retirees.load_pay_scales()
    out = []
    for back in range(months, 0, -1):
        total = retirement_date.year * 12 + retirement_date.month - 1 - back
        on = date(total // 12, total % 12 + 1, 1)
        scale = retirees.scale_in_force(on, GRADE, scales)
        out.append(float(min(scale.minimum + SERVICE_YEARS * scale.increment, scale.maximum)))
    return out


def average_pay(retirement_date: date, months: int) -> float:
    if months < 1:
        raise ValueError("averaging_months must be at least 1")
    window = pay_before_retirement(retirement_date, months)
    return sum(window) / months


@lru_cache(maxsize=1)
def _tables() -> tuple[demography.LifeTable, demography.LifeTable]:
    male, female = demography.load_life_table("male", LIFE_TABLE_YEAR), demography.load_life_table("female", LIFE_TABLE_YEAR)
    factor = demography.calibrate_both_sexes_at_birth(male, female, LATEST_E0)
    return demography.scaled(male, factor), demography.scaled(female, factor)


def _increase_rates(choice: RetireeOption) -> list[float]:
    """Increase (fraction) effective on 1 July of fiscal year RETIREMENT_FY + k, for k = 1..HORIZON."""
    years, share = RULES[choice.indexation_rule]
    inflation = dict(datasets.cpi_fiscal_year_inflation())
    last = RETIREMENT_FY + HORIZON_YEARS
    for fy in range(RETIREMENT_FY, last + 1):
        inflation.setdefault(fy, choice.long_run_cpi_pct)
    return [indexation.cpi_average_rule(inflation, RETIREMENT_FY + k, years, share) / 100 for k in range(1, HORIZON_YEARS + 1)]


def _index_levels(rates: list[float], compounding: bool, review_years: int | None = None, carried: float = 0.0) -> list[float]:
    """Pension level relative to the net pension at retirement after each July increase, k = 0..HORIZON.

    Without compounding each increase is a share of a baseline. With `review_years` the baseline is reset to the
    full pension being drawn after the increase of every n-th year (the committee review in the 2025 O.M.), so later
    increases are shares of a larger baseline. `carried` is the retained increases (and other fixed amounts) as a
    multiple of the net pension at retirement: they stay separate amounts until a review folds them into the baseline.
    """
    levels, level, baseline = [1.0], 1.0, 1.0
    for k, r in enumerate(rates, start=1):
        level = level * (1 + r) if compounding else level + r * baseline
        levels.append(level)
        if review_follows(RETIREMENT_FY + k, review_years):
            baseline = level + carried
    return levels


def _year_levels(levels: list[float]) -> list[float]:
    """Average level over the calendar year k after a 1 January retirement: half at level k, half after the July step."""
    return [(levels[k] + levels[k + 1]) / 2 for k in range(HORIZON_YEARS)]


def _validate(choice: RetireeOption) -> None:
    if not 0 <= choice.commuted_share <= PAK.value("max_commutation_share", RETIREMENT_DATE):
        raise ValueError("commuted_share is outside the permitted range")
    if choice.averaging_months < 1:
        raise ValueError("averaging_months must be at least 1")
    if choice.indexation_rule not in RULES:
        raise ValueError(f"indexation_rule must be one of {sorted(RULES)}")
    if choice.review_years is not None and (choice.review_years < 1 or choice.compounding):
        raise ValueError("review_years must be at least 1 and cannot be combined with compounding")
    if choice.discount_rate <= -1:
        raise ValueError("discount_rate must be above -100%")


def evaluate(choice: RetireeOption = RetireeOption()) -> RetireeCost:
    _validate(choice)
    pay = average_pay(RETIREMENT_DATE, choice.averaging_months)
    gross = db.gross_pension(pay, SERVICE_YEARS, RETIREMENT_DATE, PAK)
    c = choice.commuted_share
    net, commuted = gross * (1 - c), gross * c
    factor = retirees.commutation_factor(RETIREMENT_AGE)
    lump = commuted * MONTHS_PER_YEAR * factor
    restoration_years = round(factor)
    member, spouse = _tables()
    all_retained = retirees.load_retained_increases()
    verified_retained = [r for r in all_retained if r.effective in VERIFIED_RETAINED_EFFECTIVE]
    assumptions = cohort.CohortAssumptions(
        commuted_share=c, medical_allowance_rate=PAK.value("medical_allowance_rate_bps16_22", RETIREMENT_DATE))
    increases, scales = datasets.load_pension_increases(), retirees.load_pay_scales()
    entry = cohort.cohort_entry(RETIREMENT_FY, PAK, increases, all_retained, scales, assumptions)
    kept = cohort.cohort_entry(RETIREMENT_FY, PAK, increases, verified_retained, scales, assumptions).retained_multiplier
    rates = _increase_rates(choice)
    levels = _year_levels(_index_levels(rates, choice.compounding, choice.review_years, kept - 1))
    restored_levels = _year_levels(_index_levels(rates, choice.compounding, choice.review_years))   # no retained amounts
    all_levels = _year_levels(_index_levels(rates, choice.compounding, choice.review_years, entry.retained_multiplier - 1))
    pv_pension = pv_restoration = pv_extra = 0.0
    for k, level in enumerate(levels):
        t = RETIREMENT_FY + k
        family_rate = PAK.value("family_pension_rate", date(t, 1, 1))
        people = alive_probability(member, RETIREMENT_AGE, k) + MARRIED_SHARE * family_rate * widowed_probability(
            member, spouse, RETIREMENT_AGE, SPOUSE_AGE_GAP, k)
        weight = MONTHS_PER_YEAR * people / (1 + choice.discount_rate) ** (k + 0.5)
        pv_pension += weight * net * (kept * level if choice.compounding else kept - 1 + level)
        if k >= restoration_years:
            pv_restoration += weight * commuted * restored_levels[k]
        # unverified retained amounts: fixed amounts, plus what a review would add by folding them into the baseline
        extra_retained = (entry.retained_multiplier - kept) * level if choice.compounding \
            else (entry.retained_multiplier - kept) + all_levels[k] - level
        medical = entry.medical_share * PAK.value("medical_allowance_multiplier", date(t, 1, 1))
        pv_extra += weight * net * (extra_retained + medical)
    pv_lump = lump                                   # paid at retirement
    total = pv_lump + pv_pension + pv_restoration + (pv_extra if choice.include_unverified_items else 0.0)
    return RetireeCost(pay, gross, net, lump, pv_lump, pv_pension, pv_restoration, pv_extra, total)


def option_grid() -> list[dict[str, Any]]:
    """Every combination of the page's options on the verified basis, with the unverified extra alongside."""
    rows = []
    for c, months, rule, cpi, method, rate in product(
            GRID_COMMUTED_SHARES, GRID_AVERAGING_MONTHS, RULES, GRID_LONG_RUN_CPI_PCT, INCREASE_METHODS,
            GRID_DISCOUNT_RATES):
        compounding, review = INCREASE_METHODS[method]
        cost = evaluate(RetireeOption(c, months, rule, cpi, compounding, review, False, rate))
        rows.append({
            "commuted_share": c, "averaging_months": months, "indexation_rule": rule, "long_run_cpi_pct": cpi,
            "increase_method": method, "discount_rate": rate,
            "pensionable_pay": cost.pensionable_pay, "gross_pension": cost.gross_pension,
            "net_pension": cost.net_pension, "lump_sum": cost.lump_sum,
            "pv_lump_sum": cost.pv_lump_sum, "pv_pension": cost.pv_pension, "pv_restoration": cost.pv_restoration,
            "pv_total": cost.pv_total, "pv_unverified_extra": cost.pv_unverified_extra,
            "pv_total_with_unverified_items": cost.pv_total + cost.pv_unverified_extra,
        })
    return rows

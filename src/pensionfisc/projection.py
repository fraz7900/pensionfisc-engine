"""Financing view: the federal pension bill against net federal revenue and GDP over twenty years.

An aggregate scenario tool, not a valuation. Starting point: the FY2027 budget (Budget in Brief 2026-27, Table 1).
Each year the bill grows by the effective indexation rate on the pension being drawn and by a residual stock growth
`g` (new retirees net of deaths and composition), calibrated on public actuals; DC employer contributions (CP12,
civil only, uprated with CPI) are added. Net federal revenue holds a constant share of nominal GDP, a neutral
baseline rather than a forecast.

Indexation: from 1 January 2025 each increase is a share of a fixed baseline pension, so the increase as a share of
the pension being drawn falls as increases accumulate (non-compounding). Two alternatives are labelled: a baseline reset
every three years, as the O.M. provides for the committee review (an assumed reading, off by default), and compounding
(an upper bound).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from itertools import product
from typing import Any

from pensionfisc import datasets, indexation, retirees, transition
from pensionfisc.increase_method import INCREASE_METHODS, review_follows
from pensionfisc.scheme import load_scheme

PAK = load_scheme("pakistan", "federal_civil_db")
FIRST_FY = 2027
LAST_FY = 2047
BILL_FY27_PKR_BN = 1169.0                # Budget in Brief 2026-27, Table 1: Pension (A. Current expenditure)
NET_REVENUE_FY27_PKR_BN = 11751.0        # Budget in Brief 2026-27, Table 1: I. Net Revenue Receipts (a-b)
BASELINE_INCREASE_FYS = (2026, 2027)     # increases granted since the baseline date, 30.06.2025
INDEXATION_RULES = {"two_year_cpi": (2, 1.0), "scenario_80pct_three_year": (3, 0.8)}
GRID_LONG_RUN_CPI_PCT = (5.0, 7.0, 9.0)
GRID_STOCK_GROWTH = (0.02, 0.035, 0.05)
LONG_RUN_REAL_GROWTH_PCT = 4.5           # the last IMF WEO projection year, held afterwards
MAX_STOCK_GROWTH = 0.20


@dataclass(frozen=True)
class ProjectionScenario:
    indexation_rule: str = "two_year_cpi"
    long_run_cpi_pct: float = 7.0
    compounding: bool = False
    stock_growth: float = 0.035
    review_years: int | None = None          # baseline reviewed every n years (O.M. 9(3)R-6/2024-403 para (d)); None = never


@dataclass(frozen=True)
class ProjectionYear:
    fiscal_year: int
    db_bill_pkr_bn: float
    dc_pkr_bn: float
    total_pkr_bn: float
    gdp_pkr_bn: float
    net_revenue_pkr_bn: float

    @property
    def pct_of_net_revenue(self) -> float:
        return 100 * self.total_pkr_bn / self.net_revenue_pkr_bn

    @property
    def pct_of_gdp(self) -> float:
        return 100 * self.total_pkr_bn / self.gdp_pkr_bn


def calibrate_stock_growth(start_fy: int, end_fy: int) -> float:
    """Yearly residual growth of the federal pension bill after indexation, from public actuals (CP3 decomposition)."""
    actual = datasets.actual_expenditure()
    increases = datasets.load_pension_increases()
    path = indexation.pension_path(increases, PAK, date(2001, 6, 1), date(end_fy, 6, 30))
    index = indexation.fiscal_year_average(path)
    bill_ratio = actual[end_fy] / actual[start_fy]
    index_ratio = index[end_fy] / index[start_fy]
    return (bill_ratio / index_ratio) ** (1 / (end_fy - start_fy)) - 1


def baseline_level_fy27() -> float:
    """Pension drawn in FY2027 relative to the 30.06.2025 baseline, from the increases granted since."""
    granted = indexation.july_increase_by_fiscal_year(datasets.load_pension_increases())
    return 1 + sum(granted[fy] for fy in BASELINE_INCREASE_FYS) / 100


def _validate(s: ProjectionScenario) -> None:
    if s.indexation_rule not in INDEXATION_RULES:
        raise ValueError(f"indexation_rule must be one of {sorted(INDEXATION_RULES)}")
    if not -MAX_STOCK_GROWTH <= s.stock_growth <= MAX_STOCK_GROWTH:
        raise ValueError("stock_growth must be within +/-20% a year")
    if s.review_years is not None and (s.review_years < 1 or s.compounding):
        raise ValueError("review_years must be at least 1 and cannot be combined with compounding")


def _cpi_path(s: ProjectionScenario) -> dict[int, float]:
    path = dict(datasets.cpi_fiscal_year_inflation())
    for fy in range(FIRST_FY, LAST_FY + 1):
        path.setdefault(fy, s.long_run_cpi_pct)          # actual CPI wins once published, as in options.py
    return path


def increase_rates(s: ProjectionScenario) -> dict[int, float]:
    """Headline increase (fraction) from 1 July of each projected fiscal year FY2028 onward."""
    years, share = INDEXATION_RULES[s.indexation_rule]
    path = _cpi_path(s)
    return {fy: indexation.cpi_average_rule(path, fy, years, share) / 100 for fy in range(FIRST_FY + 1, LAST_FY + 1)}


def effective_rates(s: ProjectionScenario) -> dict[int, float]:
    """Increase as a share of the pension being drawn, by fiscal year (FY2028 onward)."""
    _validate(s)
    headline = increase_rates(s)
    if s.compounding:
        return dict(headline)
    level, baseline, out = baseline_level_fy27(), 1.0, {}
    for fy in sorted(headline):
        out[fy] = headline[fy] * baseline / level
        level += headline[fy] * baseline
        if review_follows(fy, s.review_years):
            baseline = level                  # the committee review resets the baseline to the pension being drawn
    return out


def real_value_index(s: ProjectionScenario) -> dict[int, float]:
    """Real value of a pension drawn in FY2027 (= 1.0), by fiscal year, under the scenario's increases and CPI."""
    _validate(s)
    headline = increase_rates(s)
    nominal, level, baseline, cpi, out = 1.0, baseline_level_fy27(), 1.0, 1.0, {FIRST_FY: 1.0}
    for fy in sorted(headline):
        if s.compounding:
            nominal *= 1 + headline[fy]
        else:
            nominal = (level + headline[fy] * baseline) / baseline_level_fy27()
            level += headline[fy] * baseline
            if review_follows(fy, s.review_years):
                baseline = level
        cpi *= 1 + s.long_run_cpi_pct / 100
        out[fy] = nominal / cpi
    return out


def _gdp_path(s: ProjectionScenario) -> dict[int, float]:
    macro = datasets.load_gdp_weo_inputs()
    gdp = {2025: macro[2025].nominal_gdp_pkr_bn}
    for fy in range(2026, LAST_FY + 1):
        weo = macro.get(fy)
        real = weo.weo_real_growth_pct if weo else LONG_RUN_REAL_GROWTH_PCT
        cpi = weo.weo_cpi_pct if weo and fy <= FIRST_FY else s.long_run_cpi_pct
        gdp[fy] = gdp[fy - 1] * (1 + real / 100) * (1 + cpi / 100)
    return gdp


def _dc_contributions_pkr_bn(s: ProjectionScenario) -> dict[int, float]:
    central = transition.project(range(FIRST_FY, LAST_FY + 1), transition.load_workforce(), retirees.load_pay_scales())
    out = {}
    for y in central:
        uprate = (1 + s.long_run_cpi_pct / 100) ** (y.fiscal_year - FIRST_FY)     # pay scales rise with CPI
        out[y.fiscal_year] = y.employer_contribution_pkr_mn / 1e3 * uprate
    return out


def project(s: ProjectionScenario = ProjectionScenario()) -> list[ProjectionYear]:
    rates = effective_rates(s)
    gdp, dc = _gdp_path(s), _dc_contributions_pkr_bn(s)
    ratio = NET_REVENUE_FY27_PKR_BN / gdp[FIRST_FY]
    rows, bill = [], BILL_FY27_PKR_BN
    for fy in range(FIRST_FY, LAST_FY + 1):
        if fy > FIRST_FY:
            bill *= (1 + rates[fy]) * (1 + s.stock_growth)
        rows.append(ProjectionYear(fy, bill, dc[fy], bill + dc[fy], gdp[fy], ratio * gdp[fy]))
    return rows


def projection_grid() -> list[dict[str, Any]]:
    """Every scenario combination the page offers, as compact yearly series."""
    out = []
    for rule, cpi, method, g in product(INDEXATION_RULES, GRID_LONG_RUN_CPI_PCT, INCREASE_METHODS, GRID_STOCK_GROWTH):
        compounding, review = INCREASE_METHODS[method]
        scenario = ProjectionScenario(rule, cpi, compounding, g, review)
        real = real_value_index(scenario)
        out.append({
            "indexation_rule": rule, "long_run_cpi_pct": cpi, "increase_method": method, "stock_growth": g,
            "series": [{"fiscal_year": y.fiscal_year, "total_pkr_bn": y.total_pkr_bn, "pct_of_net_revenue": y.pct_of_net_revenue,
                        "pct_of_gdp": y.pct_of_gdp, "real_value_index": real[y.fiscal_year]}
                       for y in project(scenario)],
        })
    return out

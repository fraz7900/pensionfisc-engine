"""Financing view with the federal pension line split into military and civil defined-benefit pensions.

`projection.py` grows the whole Rs1,169bn line with one residual stock growth `g`. About 70% of the line is
military pensions, and military and civil stocks need not grow at the same rate. This module gives each part its own
`g`, keeping everything else
as in `projection.py`: the same July increases (the 2026 O.M. applies them to civil and armed-forces pensioners
alike), the same GDP and net-revenue baseline, and the same civil DC employer contributions.

Public inputs only. The split comes from the Budget in Brief military and civil pension lines; the small remainder
of the line (Federal Pension Fund item and the provision for pension increases) is allocated in proportion to the
two lines. The split is as budgeted, not as spent: the civil share of the two lines moves between 22% and 29% over
FY2020-FY2027 partly because of classification and timing, so the separate growth rates are rougher than the
single one. An illustrative scenario tool, not a valuation.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date

from pensionfisc import datasets, indexation
from pensionfisc.projection import (BILL_FY27_PKR_BN, FIRST_FY, LAST_FY, MAX_STOCK_GROWTH, NET_REVENUE_FY27_PKR_BN, PAK,
                                    ProjectionScenario, _dc_contributions_pkr_bn, _gdp_path, effective_rates)

DEFAULT_WINDOW = (2020, 2026)
SERIES_PREFERENCE = ("revised_estimate", "budget_estimate")      # revised estimates are closer to outturn


@dataclass(frozen=True)
class SplitScenario:
    """`base` supplies the indexation rule, CPI path and increase method only; its `stock_growth` is not used."""

    base: ProjectionScenario = ProjectionScenario()
    military_growth: float | None = None      # None: calibrated on DEFAULT_WINDOW
    civil_growth: float | None = None


@dataclass(frozen=True)
class SplitYear:
    fiscal_year: int
    military_pkr_bn: float
    civil_db_pkr_bn: float
    dc_pkr_bn: float
    gdp_pkr_bn: float
    net_revenue_pkr_bn: float

    @property
    def total_pkr_bn(self) -> float:
        return self.military_pkr_bn + self.civil_db_pkr_bn + self.dc_pkr_bn

    @property
    def pct_of_net_revenue(self) -> float:
        return 100 * self.total_pkr_bn / self.net_revenue_pkr_bn

    @property
    def military_share_of_db(self) -> float:
        return self.military_pkr_bn / (self.military_pkr_bn + self.civil_db_pkr_bn)


def military_share_of_db(fiscal_year: int) -> float:
    """Military share of military + civil budgeted pension lines for a fiscal year (revised estimate, else budget)."""
    rows = [e for e in datasets.load_pension_expenditure()
            if e.fiscal_year == fiscal_year and e.military_pkr_mn is not None and e.civil_pkr_mn is not None]
    for series in SERIES_PREFERENCE:
        for e in rows:
            if e.series == series:
                return e.military_pkr_mn / (e.military_pkr_mn + e.civil_pkr_mn)
    raise ValueError(f"no military/civil split published for FY{fiscal_year}")


def jump_off_split_pkr_bn() -> tuple[float, float]:
    """FY2027 line (Rs1,169bn) as (military, civil DB): the two budget lines plus a pro-rata share of the remainder."""
    military_share = military_share_of_db(FIRST_FY)
    return BILL_FY27_PKR_BN * military_share, BILL_FY27_PKR_BN * (1 - military_share)


def _component_index(end_fy: int) -> dict[int, float]:
    increases = datasets.load_pension_increases()
    path = indexation.pension_path(increases, PAK, date(2001, 6, 1), date(end_fy, 6, 30))
    return indexation.fiscal_year_average(path)


def calibrate_growth(start_fy: int = DEFAULT_WINDOW[0], end_fy: int = DEFAULT_WINDOW[1]) -> tuple[float, float]:
    """Residual yearly growth after indexation as (military, civil), from actual outturn split by budgeted share."""
    actual = datasets.actual_expenditure()
    index = _component_index(end_fy)
    years = end_fy - start_fy
    index_ratio = index[end_fy] / index[start_fy]
    out = []
    for military in (True, False):
        def part(fy: int) -> float:
            share = military_share_of_db(fy)
            return actual[fy] * (share if military else 1 - share)
        out.append((part(end_fy) / part(start_fy) / index_ratio) ** (1 / years) - 1)
    return out[0], out[1]


def _growth(s: SplitScenario) -> tuple[float, float]:
    if s.military_growth is not None and s.civil_growth is not None:
        military, civil = s.military_growth, s.civil_growth
    else:
        cal_military, cal_civil = calibrate_growth()
        military = cal_military if s.military_growth is None else s.military_growth
        civil = cal_civil if s.civil_growth is None else s.civil_growth
    for name, g in (("military_growth", military), ("civil_growth", civil)):
        if not -MAX_STOCK_GROWTH <= g <= MAX_STOCK_GROWTH:
            raise ValueError(f"{name} must be within +/-{MAX_STOCK_GROWTH:.0%} a year")
    return military, civil


def project_split(s: SplitScenario = SplitScenario()) -> list[SplitYear]:
    rates = effective_rates(s.base)
    gdp, dc = _gdp_path(s.base), _dc_contributions_pkr_bn(s.base)
    ratio = NET_REVENUE_FY27_PKR_BN / gdp[FIRST_FY]
    g_mil, g_civil = _growth(s)
    military, civil = jump_off_split_pkr_bn()
    rows = []
    for fy in range(FIRST_FY, LAST_FY + 1):
        if fy > FIRST_FY:
            military *= (1 + rates[fy]) * (1 + g_mil)
            civil *= (1 + rates[fy]) * (1 + g_civil)
        rows.append(SplitYear(fy, military, civil, dc[fy], gdp[fy], ratio * gdp[fy]))
    return rows


def with_common_growth(g: float, base: ProjectionScenario = ProjectionScenario()) -> list[SplitYear]:
    """Both parts at the same growth: reproduces `projection.project` exactly (consistency check)."""
    return project_split(SplitScenario(replace(base, stock_growth=g), g, g))

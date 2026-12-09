"""Loaders for the bundled public datasets, validated on read."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
from importlib import resources

EXPENDITURE_SERIES = frozenset({"actual", "actual_provisional", "budget_estimate", "revised_estimate"})


class DataError(ValueError):
    """Raised when a bundled dataset fails validation."""


@dataclass(frozen=True)
class CpiMonth:
    year: int
    month: int
    index: float
    published: bool


@dataclass(frozen=True)
class PensionIncrease:
    effective: date
    percent: float
    base: str
    note: str
    source_om: str


@dataclass(frozen=True)
class Expenditure:
    fiscal_year: int  # year in which the fiscal year ends, e.g. FY2023-24 -> 2024
    series: str
    total_pkr_mn: float
    military_pkr_mn: float | None
    civil_pkr_mn: float | None
    source_file: str
    note: str


def _rows(country: str, filename: str) -> list[dict]:
    path = resources.files("pensionfisc") / "data" / country / filename
    if not path.is_file():
        raise DataError(f"missing bundled dataset {country}/{filename}")
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _optional_float(text: str) -> float | None:
    return float(text) if text.strip() else None


def load_cpi_monthly() -> tuple[CpiMonth, ...]:
    """Pakistan National CPI (PBS, base 2015-16), monthly from July 2019; gaps rebuilt from urban/rural."""
    months = tuple(CpiMonth(int(r["year"]), int(r["month"]), float(r["index"]), r["method"] == "published")
                   for r in _rows("pakistan", "cpi_national_monthly_base2015-16.csv"))
    keys = [(m.year, m.month) for m in months]
    if keys != sorted(keys) or len(set(keys)) != len(keys):
        raise DataError("CPI months must be unique and in order")
    if any(not 50 < m.index < 1000 for m in months):
        raise DataError("CPI index outside plausible range")
    return months


def fiscal_year_of(year: int, month: int) -> int:
    """Pakistan's fiscal year runs July-June and is named by the year in which it ends."""
    return year + 1 if month >= 7 else year


def cpi_fiscal_year_inflation() -> dict[int, float]:
    """Average-over-average CPI inflation (%) for each complete fiscal year with a complete prior year."""
    by_fy: dict[int, list[float]] = {}
    for m in load_cpi_monthly():
        by_fy.setdefault(fiscal_year_of(m.year, m.month), []).append(m.index)
    averages = {fy: sum(v) / len(v) for fy, v in by_fy.items() if len(v) == 12}
    return {fy: 100 * (avg / averages[fy - 1] - 1) for fy, avg in averages.items() if fy - 1 in averages}


def load_pension_increases() -> tuple[PensionIncrease, ...]:
    """Federal pension increases by effective date (Finance Division O.M.s), including years with none."""
    increases = tuple(PensionIncrease(date.fromisoformat(r["effective_date"]), float(r["increase_pct"]),
                                      r["base"], r["differentiated_rates"], r["source_om"])
                      for r in _rows("pakistan", "pension_increases_federal_2006_2026.csv"))
    dates = [i.effective for i in increases]
    if dates != sorted(dates):
        raise DataError("pension increases must be in date order")
    if any(not 0 <= i.percent <= 50 for i in increases):
        raise DataError("pension increase outside 0-50%")
    return increases


def load_pension_expenditure() -> tuple[Expenditure, ...]:
    """Federal pension expenditure (PKR million): actuals from Fiscal Operations, estimates from Budget in Brief."""
    records = []
    for r in _rows("pakistan", "federal_pension_expenditure.csv"):
        if r["series"] not in EXPENDITURE_SERIES:
            raise DataError(f"unknown expenditure series '{r['series']}'")
        records.append(Expenditure(int(r["fiscal_year"][2:6]) + 1, r["series"], float(r["total_pkr_mn"]),
                                   _optional_float(r["military_pkr_mn"]), _optional_float(r["civil_pkr_mn"]),
                                   r["source_file"], r["note"]))
    return tuple(records)


def actual_expenditure() -> dict[int, float]:
    """Actual (or provisional actual) federal pension spending by fiscal year, PKR million."""
    return {e.fiscal_year: e.total_pkr_mn for e in load_pension_expenditure()
            if e.series in ("actual", "actual_provisional")}


@dataclass(frozen=True)
class QuarterlyPension:
    fiscal_year: int
    cumulative_pkr_mn: tuple[float, float, float, float]   # Jul-Sep, Jul-Dec, Jul-Mar, Jul-Jun

    @property
    def q4_share(self) -> float:
        return 1 - self.cumulative_pkr_mn[2] / self.cumulative_pkr_mn[3]

    def timing_normalised(self, q4_share: float) -> float:
        """Full-year spending if April-June had taken `q4_share` of the year, given the July-March outturn."""
        if not 0 < q4_share < 1:
            raise ValueError("fourth-quarter share must be between 0 and 1")
        return self.cumulative_pkr_mn[2] / (1 - q4_share)


def load_pension_quarterly() -> tuple[QuarterlyPension, ...]:
    """Cumulative quarterly federal pension spending (PKR million) from the Fiscal Operations tables."""
    records = []
    for r in _rows("pakistan", "federal_pension_quarterly.csv"):
        cumulative = tuple(float(r[k]) for k in ("jul_sep_pkr_mn", "jul_dec_pkr_mn", "jul_mar_pkr_mn", "jul_jun_pkr_mn"))
        if list(cumulative) != sorted(cumulative) or cumulative[0] <= 0:
            raise DataError(f"cumulative quarterly spending must be positive and rising ({r['fiscal_year']})")
        records.append(QuarterlyPension(int(r["fiscal_year"][2:6]) + 1, cumulative))
    return tuple(records)


@dataclass(frozen=True)
class MacroInput:
    fiscal_year: int
    nominal_gdp_pkr_bn: float | None
    weo_real_growth_pct: float
    weo_cpi_pct: float


def load_gdp_weo_inputs() -> dict[int, MacroInput]:
    """Nominal GDP (WDI, FY2025) and IMF WEO real growth and CPI by fiscal year, as published."""
    return {int(r["fiscal_year"]): MacroInput(int(r["fiscal_year"]), _optional_float(r["nominal_gdp_pkr_bn"]),
                                              float(r["weo_real_growth_pct"]), float(r["weo_cpi_pct"]))
            for r in _rows("pakistan", "gdp_weo_inputs.csv")}

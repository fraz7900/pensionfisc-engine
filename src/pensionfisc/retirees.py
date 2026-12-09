"""New retirees: retained past increases, pay scales, commutation, and the pension in payment over time."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Sequence

from pensionfisc.datasets import PensionIncrease, _rows, fiscal_year_of
from pensionfisc.indexation import REPLACED_INCREASES
from pensionfisc.scheme import Scheme

MONTHS_PER_YEAR = 12
OFFICER_GRADE = 16              # medical allowance rates and some old increases split at BPS 16 / BPS 17
MEDICAL_ALLOWANCE_START = date(2010, 7, 1)
MEDICAL_ALLOWANCE_INCREASE = date(2010, 7, 1)  # MA is allowed after the 2010 increases (O.M. F.16(1)-Reg.6/2010-778 para 2)


@dataclass(frozen=True)
class RetainedIncrease:
    effective: date
    percent_bps1_16: float
    percent_bps17_22: float
    first_retirement_fy: int
    last_retirement_fy: int | None

    def percent(self, bps: int) -> float:
        return self.percent_bps1_16 if bps <= OFFICER_GRADE else self.percent_bps17_22

    def applies_to(self, retirement_fy: int) -> bool:
        return self.first_retirement_fy <= retirement_fy and (
            self.last_retirement_fy is None or retirement_fy <= self.last_retirement_fy)


@dataclass(frozen=True)
class PayScale:
    scale: int
    effective: date
    bps: int
    minimum: int
    increment: int
    maximum: int


@dataclass(frozen=True)
class PensionInPayment:
    net_pension: float          # gross pension less the commuted portion, at retirement
    retained_increases: float   # past increases granted at retirement
    later_increases: float      # increases (and minimum-pension top-ups) received as a pensioner
    medical_allowance: float    # frozen at retirement, then uprated by the medical-allowance multiplier

    @property
    def total(self) -> float:
        return self.net_pension + self.retained_increases + self.later_increases + self.medical_allowance


def load_retained_increases() -> tuple[RetainedIncrease, ...]:
    return tuple(RetainedIncrease(date.fromisoformat(r["effective"]), float(r["percent_bps1_16"]),
                                  float(r["percent_bps17_22"]), int(r["first_retirement_fy"]),
                                  int(r["last_retirement_fy"]) if r["last_retirement_fy"] else None)
                 for r in _rows("pakistan", "retained_increases.csv"))


def retained_for(retirement_fy: int, retained: Sequence[RetainedIncrease]) -> tuple[RetainedIncrease, ...]:
    return tuple(sorted((r for r in retained if r.applies_to(retirement_fy)), key=lambda r: r.effective))


def load_pay_scales() -> tuple[PayScale, ...]:
    return tuple(PayScale(int(r["scale"]), date.fromisoformat(r["effective"]), int(r["bps"]), int(r["min"]),
                          int(r["increment"]), int(r["max"])) for r in _rows("pakistan", "basic_pay_scales.csv"))


def scale_in_force(on: date, bps: int, scales: Sequence[PayScale]) -> PayScale:
    candidates = [s for s in scales if s.bps == bps and s.effective <= on]
    if not candidates:
        raise ValueError(f"no BPS-{bps} pay scale in force on {on.isoformat()}")
    return max(candidates, key=lambda s: s.effective)


def commutation_factor(age_next_birthday: int) -> float:
    table = {int(r["age_next_birthday"]): float(r["commutation_factor"])
             for r in _rows("pakistan", "commutation_table_2001.csv")}
    if age_next_birthday not in table:
        raise ValueError(f"commutation table covers ages {min(table)}-{max(table)}")
    return table[age_next_birthday]


def commuted_lump_sum(gross_pension: float, commuted_share: float, age_next_birthday: int) -> float:
    """Lump sum = commuted monthly pension x 12 x commutation factor (age 60 is used on superannuation)."""
    return gross_pension * commuted_share * MONTHS_PER_YEAR * commutation_factor(age_next_birthday)


def _medical_allowance_rate(bps: int, scheme: Scheme) -> float:
    rule = "medical_allowance_rate_bps1_15" if bps <= 15 else "medical_allowance_rate_bps16_22"
    return scheme.value(rule, MEDICAL_ALLOWANCE_START)


def pension_in_payment(net_pension: float, retirement_date: date, bps: int, as_of: date, scheme: Scheme,
                       increases: Sequence[PensionIncrease], retained: Sequence[RetainedIncrease],
                       apply_minimum: bool = True) -> PensionInPayment:
    """Monthly pension of a retiree on `as_of`: net pension, retained increases, later increases, medical allowance.

    Retained increases compound on the net pension (they are additive on a baseline from 1 Jan 2025). Later
    increases follow the indexation method in force on each increase date. The medical allowance is a share of
    the net pension after the 2010 increase (when that increase applies), frozen at retirement.
    """
    if as_of < retirement_date:
        raise ValueError("as_of must not be before the retirement date")
    baseline_at_retirement = scheme.value("indexation_method", retirement_date) == "baseline"
    level, ma_base = net_pension, None
    for inc in retained_for(fiscal_year_of(retirement_date.year, retirement_date.month), retained):
        level += inc.percent(bps) / 100 * (net_pension if baseline_at_retirement else level)
        if inc.effective == MEDICAL_ALLOWANCE_INCREASE:
            ma_base = level
    if retirement_date >= MEDICAL_ALLOWANCE_START:
        ma_base = net_pension if ma_base is None else ma_base
    level = _floor(level, retirement_date, scheme, apply_minimum)
    after_retirement = level
    baseline = net_pension if baseline_at_retirement else None  # O.M. 9(3)R-6/2024-403: baseline = net pension
    level, ma_base = _later_increases(level, ma_base, baseline, retirement_date, as_of, scheme, increases,
                                      apply_minimum)
    medical = 0.0 if ma_base is None else (_medical_allowance_rate(bps, scheme) * ma_base
                                            * scheme.value("medical_allowance_multiplier", as_of))
    return PensionInPayment(net_pension, after_retirement - net_pension, level - after_retirement, medical)


def _later_increases(level: float, ma_base: float | None, baseline: float | None, retirement_date: date,
                     as_of: date, scheme: Scheme, increases: Sequence[PensionIncrease],
                     apply_minimum: bool) -> tuple[float, float | None]:
    """Increases as a pensioner. Pensioners retired before the baseline method get a baseline equal to the
    pension being drawn at the first baseline-method increase (O.M. 4(1)REG.6/2025)."""
    granted: dict[date, float] = {}
    minimum_dates = [v.effective_from for v in scheme.rule("minimum_pension_pkr_month").versions]
    events = sorted({i.effective for i in increases if retirement_date < i.effective <= as_of}
                    | {d for d in minimum_dates if retirement_date < d <= as_of})
    by_date = {i.effective: i for i in increases}
    for when in events:
        inc = by_date.get(when)
        if inc is not None and inc.percent > 0:
            replaced = REPLACED_INCREASES.get(when)
            if replaced in granted:
                level -= granted.pop(replaced)
            if scheme.value("indexation_method", when) == "baseline":
                baseline = level if baseline is None else baseline
                step = inc.percent / 100 * baseline
            else:
                step = inc.percent / 100 * level
            granted[when] = step
            level += step
            if when == MEDICAL_ALLOWANCE_INCREASE and ma_base is None:
                ma_base = level  # pensioners already retired on 01.07.2010 get MA on the pension after the 2010 increase
        level = _floor(level, when, scheme, apply_minimum)
    return level, ma_base


def _floor(level: float, on: date, scheme: Scheme, apply_minimum: bool) -> float:
    if not apply_minimum:
        return level
    minimum_from = scheme.rule("minimum_pension_pkr_month").versions[0].effective_from
    return level if on < minimum_from else max(level, float(scheme.value("minimum_pension_pkr_month", on)))

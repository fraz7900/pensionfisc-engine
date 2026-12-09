"""Cohort-lite aggregate: the pension bill as an old stock plus retirement cohorts that enter with retained increases.

Bill_t = a * OldStock_t + k * Cohorts_t. OldStock covers everyone retired before the first modelled cohort and is
indexed and run off at the exit rate. Each later cohort enters with a pension proportional to the pensionable pay
in force (BPS-16 maximum), multiplied by the past increases it retains, plus a frozen medical allowance, and gets
its commuted portion restored after the restoration period. a and k are fitted; everything else is fixed in advance.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Iterable, Mapping, Sequence

from pensionfisc.retirees import (PayScale, RetainedIncrease, pension_in_payment, scale_in_force)
from pensionfisc.scheme import Scheme

MEDICAL_ALLOWANCE_FIRST_FY = 2011
REFERENCE_GRADE = 16


@dataclass(frozen=True)
class CohortAssumptions:
    exit_rate: float = 0.02            # money-weighted: deaths net of family pensions continuing
    retirement_growth: float = 0.0     # growth in the number of retirements per year
    commuted_share: float = 0.35
    restoration_years: int = 12        # commutation factor at age 60 is 12.37 (2001 table)
    restoration_from_fy: int = 2016    # O.M. F.15(2)-Reg.6/2015-699 dated 07.07.2015
    medical_allowance_rate: float = 0.25
    first_cohort_fy: int = 2002        # first cohort under the 2001 rules (restoration for retirements from Dec 2001)
    pay_point: str = "maximum"         # "maximum" or "minimum" of the BPS-16 scale


@dataclass(frozen=True)
class CohortEntry:
    retirement_fy: int
    pay: float
    retained_multiplier: float   # pension after retained increases / net pension
    medical_share: float         # frozen medical allowance / net pension (0 before FY2011 retirements)


def cohort_entry(retirement_fy: int, scheme: Scheme, increases, retained: Sequence[RetainedIncrease],
                 scales: Sequence[PayScale], assumptions: CohortAssumptions) -> CohortEntry:
    mid_year = date(retirement_fy, 1, 1)
    scale = scale_in_force(mid_year, REFERENCE_GRADE, scales)
    pay = scale.maximum if assumptions.pay_point == "maximum" else scale.minimum
    p = pension_in_payment(1.0, mid_year, REFERENCE_GRADE, mid_year, scheme, increases, retained, apply_minimum=False)
    medical = 0.0
    if p.medical_allowance:
        # MA base per unit net pension, re-rated from the BPS-16 rate to the assumed all-grade rate
        base = p.medical_allowance / (scheme.value("medical_allowance_multiplier", mid_year)
                                      * scheme.value("medical_allowance_rate_bps16_22", mid_year))
        medical = base * assumptions.medical_allowance_rate
    return CohortEntry(retirement_fy, float(pay), 1.0 + p.retained_increases, medical)


def cohort_bill(years: Iterable[int], index: Mapping[int, float], entries: Mapping[int, CohortEntry],
                scheme: Scheme, assumptions: CohortAssumptions) -> dict[int, float]:
    """Bill per unit of k: sum over cohorts of indexed pension, medical allowance and restored commutation."""
    survival = 1 - assumptions.exit_rate
    c = assumptions.commuted_share
    out = {}
    for t in years:
        total = 0.0
        for tau, e in entries.items():
            if tau > t:
                continue
            weight = 0.5 if tau == t else 1.0       # retirements are spread through the year
            net = (1 + assumptions.retirement_growth) ** (tau - assumptions.first_cohort_fy) * e.pay * (1 - c)
            alive = survival ** (t - tau)
            growth = index[t] / index[tau]
            pension = net * e.retained_multiplier * growth
            medical = _medical(net, e, tau, t, index, scheme, assumptions)
            restored = (net * c / (1 - c) * growth
                        if t >= max(tau + assumptions.restoration_years, assumptions.restoration_from_fy) else 0.0)
            total += weight * alive * (pension + medical + restored)
        out[t] = total
    return out


def _medical(net: float, e: CohortEntry, tau: int, t: int, index: Mapping[int, float], scheme: Scheme,
             assumptions: CohortAssumptions) -> float:
    if t < MEDICAL_ALLOWANCE_FIRST_FY:
        return 0.0
    multiplier = scheme.value("medical_allowance_multiplier", date(t, 1, 1))
    if tau >= MEDICAL_ALLOWANCE_FIRST_FY:
        return net * e.medical_share * multiplier
    # retired before 01.07.2010: rate x pension drawn after the 2010 increase, frozen
    at_2010 = net * e.retained_multiplier * index[MEDICAL_ALLOWANCE_FIRST_FY] / index[tau]
    return assumptions.medical_allowance_rate * at_2010 * multiplier


def old_stock(years: Iterable[int], index: Mapping[int, float], base_year: int, exit_rate: float) -> dict[int, float]:
    """Pensions of those retired before the first modelled cohort: indexed and running off (1.0 in base year)."""
    return {t: index[t] / index[base_year] * (1 - exit_rate) ** (t - base_year) for t in years}

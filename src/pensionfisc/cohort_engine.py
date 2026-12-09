"""Cohort engine (Phase 1): the federal pension bill by retirement cohort, retirement type and survival.

Replaces the flat money-weighted exit rate of `cohort.py` with explicit demography:

- each fiscal-year cohort of BPS-16-equivalent retirees is split between superannuation (age 60, 30 years' service)
  and voluntary retirement (age 55, 25 years' service), the latter with the 2024 reduction where it applies;
- retirees die on a male life table; a wife (married share, 3 years younger) survives on a female table and draws
  the family pension at the rate in force;
- the cash bill includes the commutation lump sum in the year of retirement, the indexed pension with retained
  increases, the frozen medical allowance and the restored commuted portion.

The bill is linear in two fitted coefficients (old stock, cohort size), as in CP5; everything else is fixed in
advance and listed in AUDIT.md (CP13 assumptions).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Iterable, Mapping, Sequence

from pensionfisc import db
from pensionfisc.cohort import REFERENCE_GRADE, CohortAssumptions, CohortEntry, _medical, cohort_entry
from pensionfisc.demography import LifeTable
from pensionfisc.retirees import PayScale, RetainedIncrease, commutation_factor, scale_in_force
from pensionfisc.scheme import Scheme

MONTHS = 12
SUPERANNUATION_AGE = 60


@dataclass(frozen=True)
class RetirementType:
    label: str
    age: int
    service_years: int
    voluntary: bool                 # subject to the voluntary-retirement reduction (O.M. -264, from 10.09.2024)

    @property
    def age_next_birthday(self) -> int:
        """Commutation table age: 60 is used on superannuation (table note); otherwise the next birthday."""
        return self.age if self.age == SUPERANNUATION_AGE else self.age + 1


SUPERANNUATION = RetirementType("superannuation", SUPERANNUATION_AGE, 30, False)
VOLUNTARY_25 = RetirementType("voluntary after 25 years", 55, 25, True)


@dataclass(frozen=True)
class EngineAssumptions:
    early_share: float = 0.15                   # share of each cohort retiring voluntarily (no verified federal figure)
    early: RetirementType = VOLUNTARY_25
    normal: RetirementType = SUPERANNUATION
    commuted_share: float = 0.35
    restoration_from_fy: int = 2016
    married_share: float = 0.80
    spouse_age_gap: int = 3
    retirement_growth: float = 0.0
    first_cohort_fy: int = 2002
    old_stock_age_fy2016: int = 75              # representative age of those retired before FY2002
    base_year: int = 2016
    include_lump_sums: bool = True
    medical: CohortAssumptions = field(default_factory=CohortAssumptions)   # medical-allowance rate (25%) lives here

    def __post_init__(self) -> None:
        if not 0 <= self.early_share <= 1 or not 0 <= self.married_share <= 1:
            raise ValueError("shares must be in [0, 1]")


@dataclass(frozen=True)
class Award:
    """Monthly amounts at retirement for one BPS-16-equivalent retiree of a given type and cohort."""
    gross: float
    net: float
    lump_sum: float
    restoration_years: int


def award(retirement_fy: int, kind: RetirementType, scheme: Scheme, scales: Sequence[PayScale],
          a: EngineAssumptions) -> Award:
    on = date(retirement_fy, 1, 1)
    scale = scale_in_force(on, REFERENCE_GRADE, scales)
    pay = min(scale.minimum + kind.service_years * scale.increment, scale.maximum)
    gross = db.gross_pension(pay, kind.service_years, on, scheme)
    if kind.voluntary:
        months = MONTHS * (SUPERANNUATION_AGE - kind.age)
        gross *= 1 - db.voluntary_retirement_reduction(months, on, scheme)
    factor = commutation_factor(kind.age_next_birthday)
    lump = gross * a.commuted_share * MONTHS * factor
    return Award(gross, gross * (1 - a.commuted_share), lump, round(factor))


def _alive(table: LifeTable, age: int, years: int) -> float:
    """Mid-year survival: average of survival to the start and the end of year `years` after retirement."""
    return (table.survival(age, years) + table.survival(age, years + 1)) / 2


def _widowed(member: LifeTable, spouse: LifeTable, age: int, gap: int, years: int) -> float:
    """Probability that the wife is alive and the member dead, mid-year (independent lives)."""
    def at(k: int) -> float:
        return spouse.survival(age - gap, k) * (1 - member.survival(age, k))
    return (at(years) + at(years + 1)) / 2


def cohort_flows(years: Iterable[int], index: Mapping[int, float], scheme: Scheme, increases,
                 retained: Sequence[RetainedIncrease], scales: Sequence[PayScale], member: LifeTable,
                 spouse: LifeTable, a: EngineAssumptions) -> dict[int, float]:
    """Annual cash (rupees) per retiree in the first cohort, summed over cohorts; linear in the cohort size."""
    years = list(years)
    out = {t: 0.0 for t in years}
    for tau in range(a.first_cohort_fy, max(years) + 1):
        entry = cohort_entry(tau, scheme, increases, retained, scales, a.medical)
        size = (1 + a.retirement_growth) ** (tau - a.first_cohort_fy)
        for kind, share in ((a.normal, 1 - a.early_share), (a.early, a.early_share)):
            if share == 0:
                continue
            aw = award(tau, kind, scheme, scales, a)
            for t in years:
                if t >= tau:
                    out[t] += size * share * _cash(t, tau, kind, aw, entry, index, scheme, member, spouse, a)
    return out


def _cash(t: int, tau: int, kind: RetirementType, aw: Award, entry: CohortEntry, index: Mapping[int, float],
          scheme: Scheme, member: LifeTable, spouse: LifeTable, a: EngineAssumptions) -> float:
    k = t - tau
    growth = index[t] / index[tau]
    restored = (aw.gross - aw.net) * growth if t >= max(tau + aw.restoration_years, a.restoration_from_fy) else 0.0
    monthly = aw.net * entry.retained_multiplier * growth + _medical(aw.net, entry, tau, t, index, scheme,
                                                                      a.medical) + restored
    family_rate = scheme.value("family_pension_rate", date(t, 1, 1))
    people = _alive(member, kind.age, k) + a.married_share * family_rate * _widowed(member, spouse, kind.age,
                                                                                   a.spouse_age_gap, k)
    weight = 0.5 if k == 0 else 1.0               # retirements are spread through the year
    lump = aw.lump_sum if k == 0 and a.include_lump_sums else 0.0
    return weight * MONTHS * monthly * people + lump


def old_stock(years: Iterable[int], index: Mapping[int, float], scheme: Scheme, member: LifeTable,
              spouse: LifeTable, a: EngineAssumptions) -> dict[int, float]:
    """Pensions of those retired before the first cohort: indexed and run off on the life tables (1.0 in base year)."""
    def people(t: int) -> float:
        k = t - a.base_year
        start = a.old_stock_age_fy2016
        alive = member.survival(start, k) if k >= 0 else 1.0
        widowed = spouse.survival(start - a.spouse_age_gap, max(k, 0)) * (1 - alive)
        return alive + a.married_share * scheme.value("family_pension_rate", date(t, 1, 1)) * widowed
    base = people(a.base_year)
    return {t: index[t] / index[a.base_year] * people(t) / base for t in years}


# Public names for the survival helpers, so other modules (options.py) need not import private functions.
alive_probability = _alive
widowed_probability = _widowed

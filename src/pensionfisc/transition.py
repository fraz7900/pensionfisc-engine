"""Transition cost of closing the federal DB scheme to new entrants: the employer's DC contribution.

Stationary careers in each grade: entry at the grade minimum, one increment a year up to the maximum, retirement after
`career_years`, other exits at a constant rate, and every exit replaced in the same grade. Members appointed on or
after the start date are in the DC scheme; everyone else stays in DB, so for a full career both bills run together.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Iterable, Mapping, Sequence

from pensionfisc.datasets import DataError, _rows
from pensionfisc.retirees import PayScale, scale_in_force

DC_START_FY = 2025          # S.R.O. 1728(I)/2025: civil servants appointed on or after 01.07.2024
MONTHS = 12
NEW_HIRE_EXPOSURE = 0.5     # the year's appointments are spread across it


@dataclass(frozen=True)
class TransitionAssumptions:
    employer_rate: float = 0.12          # S.R.O. 1728(I)/2025, civilians
    career_years: int = 33
    other_exit_rate: float = 0.01
    first_fy: int = DC_START_FY
    headcount_share: float = 1.0         # share of the bulletin workforce covered (e.g. excluding Railways and Post)


@dataclass(frozen=True)
class TransitionYear:
    fiscal_year: int
    member_years: float                  # DC members, counting the year's new hires as half a year
    member_pay_bill_pkr_mn: float        # annual basic pay of DC members
    pay_bill_pkr_mn: float               # annual basic pay of the whole workforce
    employer_contribution_pkr_mn: float

    @property
    def dc_share_of_pay_bill(self) -> float:
        return self.member_pay_bill_pkr_mn / self.pay_bill_pkr_mn

    @property
    def average_member_monthly_pay(self) -> float:
        return 1e6 * self.member_pay_bill_pkr_mn / self.member_years / MONTHS if self.member_years else 0.0


def load_workforce() -> dict[int, int]:
    """Actual strength by BPS on 01.07.2019 (Statistical Bulletin of Federal Government Employees 2019-20)."""
    workforce = {int(r["bps"]): int(r["actual_strength"])
                 for r in _rows("pakistan", "federal_employees_by_bps_2019_20.csv")}
    if sorted(workforce) != list(range(1, 23)) or any(v < 0 for v in workforce.values()):
        raise DataError("workforce must give a non-negative count for each of BPS 1-22")
    return workforce


def tenure_weights(a: TransitionAssumptions) -> tuple[float, ...]:
    """Stationary share of a grade's staff at each completed year of service; the first is the intake rate."""
    if a.career_years < 1 or not 0 <= a.other_exit_rate < 1:
        raise ValueError("career must be at least one year and the exit rate in [0, 1)")
    survival = [(1 - a.other_exit_rate) ** k for k in range(a.career_years)]
    total = sum(survival)
    return tuple(s / total for s in survival)


def basic_pay(scale: PayScale, years_of_service: int) -> int:
    return min(scale.minimum + years_of_service * scale.increment, scale.maximum)


def project(fiscal_years: Iterable[int], workforce: Mapping[int, int], scales: Sequence[PayScale],
            a: TransitionAssumptions = TransitionAssumptions()) -> tuple[TransitionYear, ...]:
    """Employer DC contributions by fiscal year, at the pay scale in force on 1 July of each year."""
    weights = tenure_weights(a)
    return tuple(_year(fy, workforce, scales, weights, a) for fy in fiscal_years)


def _year(fy: int, workforce: Mapping[int, int], scales: Sequence[PayScale], weights: Sequence[float],
          a: TransitionAssumptions) -> TransitionYear:
    years_open = fy - a.first_fy + 1
    members = member_pay = pay_bill = 0.0
    for bps, count in workforce.items():
        scale = scale_in_force(date(fy - 1, 7, 1), bps, scales)
        for k, w in enumerate(weights):
            staff, annual = a.headcount_share * count * w, MONTHS * basic_pay(scale, k)
            pay_bill += staff * annual
            if k < years_open:
                exposure = NEW_HIRE_EXPOSURE if k == 0 else 1.0
                members += staff * exposure
                member_pay += staff * exposure * annual
    return TransitionYear(fy, members, member_pay / 1e6, pay_bill / 1e6, a.employer_rate * member_pay / 1e6)

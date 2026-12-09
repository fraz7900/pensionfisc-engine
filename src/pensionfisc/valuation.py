"""Actuarial values: annuities, reversions, pensioner liabilities and entry-age normal cost (deterministic)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from pensionfisc.demography import MAX_AGE, LifeTable


def _mid(table: LifeTable, age: int, k: int) -> float:
    """Probability of surviving from `age` to the middle of year k (average of start and end of year)."""
    return 0.5 * (table.survival(age, k) + table.survival(age, k + 1))


def annuity(table: LifeTable, age: int, discount: float, increase: float) -> float:
    """Value of 1 a year paid mid-year while alive, growing at `increase` each year (first year at 1)."""
    return sum(_mid(table, age, k) * (1 + increase) ** k / (1 + discount) ** (k + 0.5)
               for k in range(MAX_AGE - age + 1))


def reversionary_annuity(member: LifeTable, member_age: int, spouse: LifeTable, spouse_age: int,
                         discount: float, increase: float) -> float:
    """Value of 1 a year (growing) paid to the spouse after the member's death, while the spouse is alive."""
    def widowed(k: int) -> float:  # spouse alive and member dead at the start of year k
        return spouse.survival(spouse_age, k) * (1 - member.survival(member_age, k))

    # average the joint probability over the year (averaging each life separately invents overlap)
    return sum(0.5 * (widowed(k) + widowed(k + 1)) * (1 + increase) ** k / (1 + discount) ** (k + 0.5)
               for k in range(MAX_AGE - min(member_age, spouse_age) + 1))


@dataclass(frozen=True)
class AgeGroup:
    age: int          # representative (mid-point) age
    weight: float     # share of the group in the population


def restoration_value(member: LifeTable, age: int, discount: float, increase: float, commuted_share: float,
                      restoration_years: int, years_since_retirement: int) -> float:
    """Value, per 1 a year of pension in payment, of restoring the commuted portion after `restoration_years`."""
    wait = restoration_years - years_since_retirement
    if commuted_share <= 0 or wait <= 0:
        return 0.0
    restored = commuted_share / (1 - commuted_share) * (1 + increase) ** wait / (1 + discount) ** wait
    return restored * member.survival(age, wait) * annuity(member, age + wait, discount, increase)


def pensioner_liability(annual_pension: float, groups: Sequence[AgeGroup], member: LifeTable, discount: float,
                        increase: float, spouse: LifeTable | None = None, married_share: float = 0.0,
                        reversion: float = 0.0, spouse_age_gap: int = 3, commuted_share: float = 0.0,
                        restoration_years: int = 12, retirement_age: int = 60,
                        years_retired_if_younger: int = 3) -> float:
    """Liability for a block of pensioners paid `annual_pension` in total, spread over age groups by weight.

    With `commuted_share` > 0, pensioners within `restoration_years` of retirement (retired at `retirement_age`, or
    `years_retired_if_younger` years ago if younger) also get their commuted portion restored.
    """
    total_weight = sum(g.weight for g in groups)
    if total_weight <= 0:
        raise ValueError("age-group weights must sum to a positive number")
    value = 0.0
    for g in groups:
        factor = annuity(member, g.age, discount, increase)
        if spouse is not None and married_share > 0:
            factor += married_share * reversion * reversionary_annuity(
                member, g.age, spouse, g.age - spouse_age_gap, discount, increase)
        retired_for = g.age - retirement_age if g.age >= retirement_age else years_retired_if_younger
        factor += restoration_value(member, g.age, discount, increase, commuted_share, restoration_years, retired_for)
        value += g.weight / total_weight * factor
    return annual_pension * value


@dataclass(frozen=True)
class NewEntrantBasis:
    entry_age: int = 25
    retirement_age: int = 60
    discount: float = 0.10
    pay_growth: float = 0.09
    pension_increase: float = 0.08
    medical_increase: float = 0.05
    accrual_cap: float = 0.70          # 7/300 a year to 30 years
    full_service: int = 30
    commuted_share: float = 0.35
    commutation_factor: float = 12.37
    retained_uplift: float = 0.852     # increases granted at retirement, on the net pension
    medical_share: float = 0.3125      # of net pension at retirement (25% x 1.25 for BPS 1-15)
    restoration_years: int = 12
    married_share: float = 0.80
    reversion: float = 0.75
    spouse_age_gap: int = 3


@dataclass(frozen=True)
class NormalCost:
    pv_benefits: float
    pv_salaries: float
    components: dict

    @property
    def rate(self) -> float:
        return self.pv_benefits / self.pv_salaries


def retirement_benefits(member: LifeTable, spouse: LifeTable, basis: NewEntrantBasis, retirement_age: int,
                        service_years: float, commutation_factor: float | None = None) -> dict[str, float]:
    """Value at the retirement date of each benefit, per 1 of final annual pensionable pay."""
    b = basis
    factor = b.commutation_factor if commutation_factor is None else commutation_factor
    restoration_years = b.restoration_years if commutation_factor is None else round(commutation_factor)
    v = 1 / (1 + b.discount)
    gross = b.accrual_cap * min(service_years, b.full_service) / b.full_service
    net = gross * (1 - b.commuted_share)
    in_payment = net * (1 + b.retained_uplift)
    r, spouse_age = retirement_age, retirement_age - b.spouse_age_gap
    restored_at = b.commuted_share * gross * (1 + b.retained_uplift) * (1 + b.pension_increase) ** restoration_years
    return {
        "commutation_lump_sum": b.commuted_share * gross * factor,
        "pension": in_payment * annuity(member, r, b.discount, b.pension_increase),
        "medical_allowance": b.medical_share * net * annuity(member, r, b.discount, b.medical_increase),
        "restoration": (restored_at * v ** restoration_years * member.survival(r, restoration_years)
                        * annuity(member, r + restoration_years, b.discount, b.pension_increase)),
        "family_pension": (b.married_share * b.reversion * in_payment
                           * reversionary_annuity(member, r, spouse, spouse_age, b.discount, b.pension_increase)),
    }


def entry_age_normal_cost(member: LifeTable, spouse: LifeTable, basis: NewEntrantBasis) -> NormalCost:
    """Level share of pay that funds one new entrant's benefits (entry-age normal; mortality-only decrements)."""
    b = basis
    years = b.retirement_age - b.entry_age
    if years <= 0:
        raise ValueError("retirement age must exceed entry age")
    v = 1 / (1 + b.discount)
    pv_salaries = sum((1 + b.pay_growth) ** k * v ** (k + 0.5) * _mid(member, b.entry_age, k) for k in range(years))
    final_pay = (1 + b.pay_growth) ** (years - 1)
    at_retirement = v ** years * member.survival(b.entry_age, years)
    components = retirement_benefits(member, spouse, b, b.retirement_age, years)
    pv = {k: c * final_pay * at_retirement for k, c in components.items()}
    return NormalCost(sum(pv.values()), pv_salaries, pv)

"""Defined-contribution accounts (archetype B): default allocations, accumulation and replacement rates, in real terms."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Mapping

SUB_FUNDS = ("equity_index", "equity_active", "debt", "money_market")
Allocation = Mapping[str, float]
MONEY_MARKET_ONLY: Allocation = {"equity_index": 0.0, "equity_active": 0.0, "debt": 0.0, "money_market": 1.0}
NO_EQUITY_YEARS = 3   # both schemes: 0% equity for 3 years from account opening, regardless of age


def federal_default(age: int, years_in_scheme: int) -> Allocation:
    """S.R.O. 1728(I)/2025, Third Schedule: 100% money market at every age."""
    return MONEY_MARKET_ONLY


# KP Contributory Provident Fund Rules 2022, Third Schedule (age bands read as "up to" the stated age)
_KP_BANDS = ((30, (0.30, 0.10, 0.30, 0.30)), (40, (0.20, 0.10, 0.30, 0.40)),
             (50, (0.15, 0.05, 0.20, 0.60)), (200, (0.10, 0.00, 0.10, 0.80)))


def kp_default(age: int, years_in_scheme: int) -> Allocation:
    """KP lifecycle default: money market for 3 years, then equity falling with age."""
    if years_in_scheme < NO_EQUITY_YEARS:
        return MONEY_MARKET_ONLY
    weights = next(w for limit, w in _KP_BANDS if age <= limit)
    return dict(zip(SUB_FUNDS, weights))


@dataclass(frozen=True)
class DcScheme:
    name: str
    contribution_rate: float          # employer + employee, share of pensionable pay
    max_lump_sum_share: float         # cash at retirement
    min_payout_years: int             # rest invested for at least this many years (or until death)
    default_allocation: Callable[[int, int], Allocation]


FEDERAL = DcScheme("federal (S.R.O. 1728(I)/2025)", 0.22, 0.25, 20, federal_default)
KP = DcScheme("KP (CPF Rules 2022)", 0.22, 0.20, 20, kp_default)


@dataclass(frozen=True)
class DcOutcome:
    balance_at_retirement: float     # multiples of final annual pensionable pay
    lump_sum: float
    annual_income: float             # level real income over the payout period, per unit of final pay

    @property
    def replacement_rate(self) -> float:
        return self.annual_income


def project(scheme: DcScheme, real_returns: Mapping[str, float], entry_age: int = 25, retirement_age: int = 60,
            real_pay_growth: float = 0.015, payout_return: float | None = None,
            allocation: Callable[[int, int], Allocation] | None = None) -> DcOutcome:
    """Real-terms accumulation of a career at the scheme's contribution rate, then lump sum and level income.

    Contributions are paid mid-year; returns are net of fund expenses. The remainder after the lump sum is paid as a
    level real income over `min_payout_years` at `payout_return` (default: the money-market return).
    """
    missing = set(SUB_FUNDS) - set(real_returns)
    if missing:
        raise ValueError(f"missing returns for {sorted(missing)}")
    if retirement_age <= entry_age:
        raise ValueError("retirement age must exceed entry age")
    choose = allocation or scheme.default_allocation
    years = retirement_age - entry_age
    pay, balance = 1.0, 0.0
    for k in range(years):
        weights = choose(entry_age + k, k)
        r = sum(weights[f] * real_returns[f] for f in SUB_FUNDS)
        balance = balance * (1 + r) + scheme.contribution_rate * pay * (1 + r) ** 0.5
        if k < years - 1:
            pay *= 1 + real_pay_growth
    balance /= pay                      # in multiples of final pay
    lump = scheme.max_lump_sum_share * balance
    i = real_returns["money_market"] if payout_return is None else payout_return
    n = scheme.min_payout_years
    annuity = n if abs(i) < 1e-12 else (1 - (1 + i) ** -n) / i
    return DcOutcome(balance, lump, (balance - lump) / annuity)

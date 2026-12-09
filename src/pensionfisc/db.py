"""Defined-benefit pension rules for a single member (archetype A), driven by a Scheme."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Sequence

from pensionfisc.scheme import Scheme

MONTHS_PER_YEAR = 12


@dataclass(frozen=True)
class PensionAward:
    pensionable_base: float
    gross_pension: float
    reduction_share: float
    commuted_share: float
    net_pension: float
    commuted_pension: float


def pensionable_base(monthly_emoluments: Sequence[float], retirement_date: date, scheme: Scheme) -> float:
    """Final pay, or the average of the last N months, per the rule in force at retirement.

    `monthly_emoluments` is ordered oldest to newest and ends with the last month before retirement.
    """
    months = int(scheme.value("averaging_months", retirement_date))
    if len(monthly_emoluments) < months:
        raise ValueError(f"need at least {months} months of emoluments, got {len(monthly_emoluments)}")
    if any(e < 0 for e in monthly_emoluments):
        raise ValueError("emoluments must be non-negative")
    window = monthly_emoluments[-months:]
    return sum(window) / months


def gross_pension(base: float, qualifying_service_years: float, retirement_date: date, scheme: Scheme) -> float:
    """Gross monthly pension: max_rate x base x min(service, full) / full; zero below minimum service."""
    if qualifying_service_years < scheme.value("min_qualifying_service_years", retirement_date):
        return 0.0
    full = scheme.value("full_service_years", retirement_date)
    rate = scheme.value("max_replacement_rate", retirement_date)
    return rate * base * min(qualifying_service_years, full) / full


def voluntary_retirement_reduction(months_before_superannuation: int, retirement_date: date,
                                   scheme: Scheme) -> float:
    """Share of gross pension removed for voluntary retirement, pro rata by completed months, capped."""
    if months_before_superannuation < 0:
        raise ValueError("months_before_superannuation must be non-negative")
    per_year = scheme.value("voluntary_retirement_reduction_per_year", retirement_date)
    cap = scheme.value("voluntary_retirement_reduction_cap", retirement_date)
    return min(per_year * months_before_superannuation / MONTHS_PER_YEAR, cap)


def award(monthly_emoluments: Sequence[float], qualifying_service_years: float, retirement_date: date,
          scheme: Scheme, commuted_share: float = 0.0, voluntary: bool = False,
          months_before_superannuation: int = 0) -> PensionAward:
    """Full award at retirement: base -> gross -> voluntary-retirement reduction -> commutation split."""
    max_share = scheme.value("max_commutation_share", retirement_date)
    if not 0.0 <= commuted_share <= max_share:
        raise ValueError(f"commuted_share must be between 0 and {max_share}")
    if voluntary and qualifying_service_years < scheme.value("voluntary_retirement_min_service_years",
                                                             retirement_date):
        raise ValueError("voluntary retirement requires the minimum qualifying service")
    base = pensionable_base(monthly_emoluments, retirement_date, scheme)
    reduction = (voluntary_retirement_reduction(months_before_superannuation, retirement_date, scheme)
                 if voluntary else 0.0)
    gross = gross_pension(base, qualifying_service_years, retirement_date, scheme) * (1 - reduction)
    return PensionAward(base, gross, reduction, commuted_share,
                        net_pension=gross * (1 - commuted_share), commuted_pension=gross * commuted_share)


def family_pension(member_pension: float, eligibility_date: date, scheme: Scheme) -> float:
    """Monthly family pension as a share of the member's gross or net pension (before any minimum)."""
    return scheme.value("family_pension_rate", eligibility_date) * member_pension


def apply_minimum(amount: float, minimum_rule: str, payment_date: date, scheme: Scheme) -> float:
    """Raise a positive monthly amount to the legal minimum in force on the payment date."""
    if amount <= 0:
        return 0.0
    return max(amount, float(scheme.value(minimum_rule, payment_date)))


def family_pension_years_after_spouse(eligibility_date: date, scheme: Scheme, child_age: float | None = None,
                                      disabled_child: bool = False) -> float | None:
    """Years the family pension runs after the spouse's death/ineligibility; None means for life.

    eligibility_date: the date the remaining family member becomes eligible.
    child_age: age of an entitled child at that date (children get 10 years or until 21, whichever later).
    """
    limit = scheme.value("family_pension_years_after_spouse", eligibility_date)
    if limit is None or disabled_child:
        return None
    if child_age is not None:
        return max(float(limit), 21.0 - child_age)
    return float(limit)

"""Khyber Pakhtunkhwa: public census and results of the 30.06.2020 actuarial valuation, and its basis."""
from __future__ import annotations

from pensionfisc.datasets import _rows
from pensionfisc.demography import LifeTable, calibrate_to_life_expectancy, load_life_table, scaled
from pensionfisc.valuation import AgeGroup

PENSION_AGE = 60


def summary() -> dict[str, float]:
    return {r["item"]: float(r["value"]) for r in _rows("pakistan", "kp2020_valuation_summary.csv")}


def pensioner_age_groups() -> tuple[AgeGroup, ...]:
    return tuple(AgeGroup(round((int(r["age_from"]) + int(r["age_to"])) / 2), float(r["count"]))
                 for r in _rows("pakistan", "kp2020_pensioners_by_age.csv"))


def valuation_tables(s: dict[str, float] | None = None) -> tuple[LifeTable, LifeTable]:
    """WPP 2020 Pakistan mortality from age 60 scaled to the valuation's stated life expectancy at 60."""
    s = summary() if s is None else s
    male, female = load_life_table("male"), load_life_table("female")
    male_factor = calibrate_to_life_expectancy(male, PENSION_AGE, s["e60_male_to_age"] - PENSION_AGE)
    female_factor = calibrate_to_life_expectancy(female, PENSION_AGE, s["e60_female_to_age"] - PENSION_AGE)
    return scaled(male, male_factor, PENSION_AGE), scaled(female, female_factor, PENSION_AGE)

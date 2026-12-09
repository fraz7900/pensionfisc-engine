"""Mortality: life tables, life expectancy, and scaling a population table to a stated pensioner life expectancy."""
from __future__ import annotations

from dataclasses import dataclass

from pensionfisc.datasets import _rows

MAX_AGE = 100


@dataclass(frozen=True)
class LifeTable:
    sex: str
    qx: tuple[float, ...]   # probability of dying between age x and x+1, ages 0..MAX_AGE (q at MAX_AGE = 1)

    def q(self, age: int) -> float:
        return 1.0 if age >= len(self.qx) - 1 else self.qx[age]

    def survival(self, from_age: int, years: int) -> float:
        p = 1.0
        for x in range(from_age, from_age + years):
            p *= 1 - self.q(x)
        return p

    def life_expectancy(self, age: int) -> float:
        """Complete expectation of life: curtate expectation plus half a year."""
        return sum(self.survival(age, k) for k in range(1, MAX_AGE - age + 2)) + 0.5


LIFE_TABLE_YEARS = (2020, 2024)
SEX_RATIO_AT_BIRTH = 1.05   # males per female, conventional value used to combine the two sexes at birth


def load_life_table(sex: str, year: int = 2020) -> LifeTable:
    """UN WPP 2024, Pakistan, population mortality for `year` (2020 estimate or 2024, the year of the latest official e0)."""
    if year not in LIFE_TABLE_YEARS:
        raise ValueError(f"life tables are bundled for {LIFE_TABLE_YEARS}")
    rows = sorted((r for r in _rows("pakistan", f"wpp2024_pakistan_{year}_life_table.csv") if r["sex"] == sex),
                  key=lambda r: int(r["age"]))
    if not rows:
        raise ValueError(f"no life table for sex '{sex}'")
    return LifeTable(sex, tuple(float(r["qx"]) for r in rows))


def scaled(table: LifeTable, factor: float, from_age: int = 0) -> LifeTable:
    """Multiply qx by `factor` from `from_age` (capped at 1; the last age stays 1)."""
    if factor <= 0:
        raise ValueError("factor must be positive")
    qx = tuple(q if x < from_age or x == len(table.qx) - 1 else min(1.0, q * factor)
               for x, q in enumerate(table.qx))
    return LifeTable(table.sex, qx)


def calibrate_to_life_expectancy(table: LifeTable, age: int, target: float, tolerance: float = 1e-6) -> float:
    """Factor on qx (from `age` up) that gives the target life expectancy at `age`, by bisection."""
    low, high = 1e-3, 10.0
    if not scaled(table, high, age).life_expectancy(age) < target < scaled(table, low, age).life_expectancy(age):
        raise ValueError(f"target life expectancy {target} at age {age} is out of reach")
    while high - low > tolerance:
        mid = (low + high) / 2
        if scaled(table, mid, age).life_expectancy(age) > target:
            low = mid
        else:
            high = mid
    return (low + high) / 2


def combined_life_expectancy_at_birth(male: LifeTable, female: LifeTable,
                                      sex_ratio: float = SEX_RATIO_AT_BIRTH) -> float:
    """Both-sexes life expectancy at birth, weighting each sex by its share of births."""
    w = sex_ratio / (1 + sex_ratio)
    return w * male.life_expectancy(0) + (1 - w) * female.life_expectancy(0)


def calibrate_both_sexes_at_birth(male: LifeTable, female: LifeTable, target: float,
                                  tolerance: float = 1e-6) -> float:
    """Common factor on qx at all ages, for both sexes, that gives the target both-sexes life expectancy at birth."""
    def e0(factor: float) -> float:
        return combined_life_expectancy_at_birth(scaled(male, factor), scaled(female, factor))

    low, high = 0.2, 5.0
    if not e0(high) < target < e0(low):
        raise ValueError(f"target life expectancy at birth {target} is out of reach")
    while high - low > tolerance:
        mid = (low + high) / 2
        low, high = (mid, high) if e0(mid) > target else (low, mid)
    return (low + high) / 2

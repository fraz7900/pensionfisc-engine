"""Active members (Phase 2): census reconstruction and projected-unit-credit liability for retirement benefits."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Callable, Mapping, Sequence

from pensionfisc.demography import LifeTable
from pensionfisc.retirees import commutation_factor
from pensionfisc.valuation import NewEntrantBasis, retirement_benefits

MIN_ENTRY_AGE = 18
VOLUNTARY_SERVICE = 25          # qualifying service for voluntary retirement
IPF_ITERATIONS = 500
IPF_TOLERANCE = 1e-9
MARGINAL_TOLERANCE = 1e-4      # published marginals may differ by rounding (KP: 504,780 vs 504,779)


@dataclass(frozen=True)
class Cell:
    age: int
    service: int
    count: float
    annual_pay: float


def ipf_joint(age_counts: Mapping[int, float], service_counts: Mapping[int, float],
              feasible: Callable[[int, int], bool]) -> dict[tuple[int, int], float]:
    """Joint age x service counts matching both marginals, seeded uniformly over feasible cells (max entropy)."""
    total, other = sum(age_counts.values()), sum(service_counts.values())
    if abs(total / other - 1) > MARGINAL_TOLERANCE:
        raise ValueError("age and service marginals must have the same total")
    service_counts = {k: v * total / other for k, v in service_counts.items()}   # absorb source rounding
    joint = {(a, s): 1.0 for a in age_counts for s in service_counts if feasible(a, s)}
    missing = [a for a in age_counts if not any(k[0] == a for k in joint)] + \
              [s for s in service_counts if not any(k[1] == s for k in joint)]
    if missing:
        raise ValueError(f"no feasible cell for marginal(s) {missing}")
    for _ in range(IPF_ITERATIONS):
        joint = _rake(joint, age_counts, 0)
        joint = _rake(joint, service_counts, 1)
        gap = max(abs(sum(v for k, v in joint.items() if k[0] == a) - n) for a, n in age_counts.items())
        if gap < IPF_TOLERANCE * sum(age_counts.values()):
            return joint
    raise ValueError("iterative proportional fitting did not converge")


def _rake(joint: dict, target: Mapping[int, float], axis: int) -> dict:
    totals: dict[int, float] = {}
    for k, v in joint.items():
        totals[k[axis]] = totals.get(k[axis], 0.0) + v
    return {k: v * target[k[axis]] / totals[k[axis]] for k, v in joint.items()}


def census_cells(joint: Mapping[tuple[int, int], float], average_annual_pay: float,
                 pay_per_service_year: float = 0.0) -> tuple[Cell, ...]:
    """Cells with pay rising `pay_per_service_year` a year of service, rescaled to the same total pay bill."""
    raw = {k: (1 + pay_per_service_year) ** k[1] for k in joint}
    total = sum(joint.values())
    scale = average_annual_pay * total / sum(joint[k] * raw[k] for k in joint)
    return tuple(Cell(a, s, n, scale * raw[(a, s)]) for (a, s), n in joint.items() if n > 0)


def accrued_fraction(service: float, total_service: float, b: NewEntrantBasis, attribution: str) -> float:
    """Share of the projected benefit earned to date: 'straight' = s/S; 'formula' = IPSAS-39 benefit formula."""
    if attribution == "straight":
        return service / total_service
    if attribution == "formula":       # 7/300 a year stops at full service, so later years earn nothing
        return min(service, b.full_service) / min(total_service, b.full_service)
    raise ValueError("attribution must be 'straight' or 'formula'")


@lru_cache(maxsize=None)
def _benefits_per_final_pay(member: LifeTable, spouse: LifeTable, b: NewEntrantBasis, retire_at: int,
                            total_service: int) -> float:
    """Pure function of hashable frozen inputs, cached: the census has few distinct (age, service) pairs."""
    return sum(retirement_benefits(member, spouse, b, retire_at, total_service,
                                   commutation_factor(retire_at)).values())


def _value(age: int, service: int, pay: float, retire_at: int, member: LifeTable, spouse: LifeTable,
           b: NewEntrantBasis, attribution: str) -> float:
    n = max(retire_at - age, 0)
    total_service = service + n
    if total_service <= 0:
        return 0.0
    final_pay = pay * (1 + b.pay_growth) ** max(n - 1, 0)
    benefits = _benefits_per_final_pay(member, spouse, b, retire_at, total_service)
    return (final_pay * benefits * accrued_fraction(service, total_service, b, attribution)
            * member.survival(age, n) / (1 + b.discount) ** n)


def accrued_liability(cell: Cell, member: LifeTable, spouse: LifeTable, b: NewEntrantBasis,
                      early_share: float = 0.0, attribution: str = "formula") -> float:
    """PUC liability for retirement benefits of one cell (per member x count), mixing retirement at 60 and early."""
    if not 0 <= early_share <= 1:
        raise ValueError("early_share must be in [0, 1]")
    at_60 = _value(cell.age, cell.service, cell.annual_pay, b.retirement_age, member, spouse, b, attribution)
    early_age = cell.age + VOLUNTARY_SERVICE - cell.service
    if cell.service >= VOLUNTARY_SERVICE or early_age >= b.retirement_age or early_share == 0:
        return cell.count * at_60
    early = _value(cell.age, cell.service, cell.annual_pay, early_age, member, spouse, b, attribution)
    return cell.count * ((1 - early_share) * at_60 + early_share * early)


def total_liability(cells: Sequence[Cell], member: LifeTable, spouse: LifeTable, b: NewEntrantBasis,
                    early_share: float = 0.0, attribution: str = "formula") -> float:
    return sum(accrued_liability(c, member, spouse, b, early_share, attribution) for c in cells)

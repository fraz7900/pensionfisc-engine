"""Pension indexation: the path of an existing pension under granted increases, and rule comparisons."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Iterable, Mapping, Sequence

from pensionfisc.datasets import PensionIncrease
from pensionfisc.scheme import Scheme

# An increase that cancels an earlier one: O.M. F.4(1)-Reg.6/2022-486 dated 01.07.2022 grants 15%
# in place of the 10% allowed from 01.04.2022 (O.M. dated 14.04.2022).
REPLACED_INCREASES: Mapping[date, date] = {date(2022, 7, 1): date(2022, 4, 1)}


@dataclass(frozen=True)
class RuleGap:
    fiscal_year: int
    granted_pct: float
    rule_pct: float

    @property
    def gap_pp(self) -> float:
        return self.granted_pct - self.rule_pct


def _months(start: date, end: date) -> list[tuple[int, int]]:
    out, (y, m) = [], (start.year, start.month)
    while (y, m) <= (end.year, end.month):
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def pension_path(increases: Sequence[PensionIncrease], scheme: Scheme, start: date, end: date,
                 indexable_share: float = 1.0) -> dict[tuple[int, int], float]:
    """Monthly level of one existing pension (1.0 in the start month) under the granted increases.

    indexable_share: share of the pension the increase is applied to. Increase O.M.s since 2013 exclude the
    medical allowance, so the share is below 1 for the pension bill as a whole (an assumption, not data).
    Before 2025 each increase compounds on the pension being drawn; from the baseline method's start, each
    increase is a share of the baseline pension (fixed at the first baseline-method increase) and is additive.
    """
    if not 0 < indexable_share <= 1:
        raise ValueError("indexable_share must be in (0, 1]")
    by_month = {(i.effective.year, i.effective.month): i for i in increases if start < i.effective <= end}
    for replacing, replaced in REPLACED_INCREASES.items():
        if start < replacing <= end and not start < replaced:
            raise ValueError(f"path starts after the {replaced} increase that {replacing} replaces; "
                             f"start before {replaced} so the starting level is known")
    granted: dict[date, float] = {}
    level, baseline, path = 1.0, None, {}
    for ym in _months(start, end):
        inc = by_month.get(ym)
        if inc is not None and inc.percent > 0:
            rate = inc.percent / 100 * indexable_share
            replaced = REPLACED_INCREASES.get(inc.effective)
            if replaced in granted:
                level -= granted.pop(replaced)
            if scheme.value("indexation_method", inc.effective) == "baseline":
                baseline = level if baseline is None else baseline
                step = rate * baseline
            else:
                step = rate * level
            granted[inc.effective] = step
            level += step
        path[ym] = level
    return path


def fiscal_year_average(path: Mapping[tuple[int, int], float]) -> dict[int, float]:
    """Average monthly level for each complete July-June fiscal year in the path."""
    by_fy: dict[int, list[float]] = {}
    for (y, m), v in path.items():
        by_fy.setdefault(y + 1 if m >= 7 else y, []).append(v)
    return {fy: sum(v) / 12 for fy, v in by_fy.items() if len(v) == 12}


def july_increase_by_fiscal_year(increases: Iterable[PensionIncrease]) -> dict[int, float]:
    """Headline increase granted from 1 July, keyed by the fiscal year it starts (0 when none was granted)."""
    return {i.effective.year + 1: i.percent for i in increases if (i.effective.month, i.effective.day) == (7, 1)}


def cpi_average_rule(inflation_by_fy: Mapping[int, float], fiscal_year: int, years: int, share: float = 1.0) -> float:
    """share x average CPI inflation of the `years` fiscal years before `fiscal_year`."""
    prior = [fiscal_year - k for k in range(1, years + 1)]
    missing = [fy for fy in prior if fy not in inflation_by_fy]
    if missing:
        raise KeyError(f"no CPI inflation for fiscal years {missing}")
    return share * sum(inflation_by_fy[fy] for fy in prior) / years


def rule_gaps(increases: Iterable[PensionIncrease], inflation_by_fy: Mapping[int, float], years: int,
              share: float = 1.0) -> tuple[RuleGap, ...]:
    """Granted July increase vs share x average inflation of the prior `years` fiscal years."""
    granted = july_increase_by_fiscal_year(increases)
    gaps = []
    for fy, pct in sorted(granted.items()):
        try:
            gaps.append(RuleGap(fy, pct, cpi_average_rule(inflation_by_fy, fy, years, share)))
        except KeyError:
            continue
    return tuple(gaps)

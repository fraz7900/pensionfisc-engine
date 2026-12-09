"""Aggregate back-cast (validation tier V2): pension bill = indexation effect x stock/composition growth.

Model: B_t = B_base x (I_t / I_base) x (1 + g)^(t - base), where I_t is the fiscal-year average level of an
existing pension under the increases actually granted, and g is one constant growth rate covering net
growth in the number of pensioners and the higher pensions of new retirees. g is fitted on a calibration
window only; the test window is never used for fitting.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Mapping, Sequence


@dataclass(frozen=True)
class BackcastYear:
    fiscal_year: int
    actual: float
    predicted: float

    @property
    def error_pct(self) -> float:
        return 100 * (self.predicted / self.actual - 1)


@dataclass(frozen=True)
class BackcastResult:
    base_year: int
    growth: float
    calibration: tuple[BackcastYear, ...]
    test: tuple[BackcastYear, ...]

    def max_abs_test_error_pct(self) -> float:
        return max(abs(y.error_pct) for y in self.test)

    def cumulative_test_error_pct(self) -> float:
        return 100 * (sum(y.predicted for y in self.test) / sum(y.actual for y in self.test) - 1)


def fit_growth(actual: Mapping[int, float], index: Mapping[int, float], base_year: int,
               years: Sequence[int]) -> float:
    """Least-squares g in log(B_t/I_t) - log(B_base/I_base) = (t - base) log(1+g), through the origin."""
    pts = [(t - base_year, math.log(actual[t] / index[t]) - math.log(actual[base_year] / index[base_year]))
           for t in years if t != base_year]
    if not pts:
        raise ValueError("calibration window needs at least one year besides the base year")
    slope = sum(x * y for x, y in pts) / sum(x * x for x, _ in pts)
    return math.exp(slope) - 1


def run_backcast(actual: Mapping[int, float], index: Mapping[int, float], base_year: int,
                 calibration_years: Sequence[int], test_years: Sequence[int]) -> BackcastResult:
    overlap = set(calibration_years) & set(test_years)
    if overlap:
        raise ValueError(f"calibration and test windows overlap: {sorted(overlap)}")
    needed = {base_year, *calibration_years, *test_years}
    missing = sorted(t for t in needed if t not in actual or t not in index)
    if missing:
        raise KeyError(f"missing actual or index for fiscal years {missing}")
    g = fit_growth(actual, index, base_year, calibration_years)

    def predict(t: int) -> BackcastYear:
        value = actual[base_year] * index[t] / index[base_year] * (1 + g) ** (t - base_year)
        return BackcastYear(t, actual[t], value)

    return BackcastResult(base_year, g, tuple(map(predict, calibration_years)), tuple(map(predict, test_years)))


@dataclass(frozen=True)
class ComponentBackcastResult:
    coefficients: tuple[float, ...]
    calibration: tuple[BackcastYear, ...]
    test: tuple[BackcastYear, ...]

    def max_abs_test_error_pct(self) -> float:
        return max(abs(y.error_pct) for y in self.test)

    def cumulative_test_error_pct(self) -> float:
        return 100 * (sum(y.predicted for y in self.test) / sum(y.actual for y in self.test) - 1)


def run_component_backcast(actual: Mapping[int, float], components: Sequence[Mapping[int, float]],
                           calibration_years: Sequence[int], test_years: Sequence[int]) -> ComponentBackcastResult:
    """Fit actual_t = sum_j b_j * component_j(t) by least squares on the calibration years only; predict the test."""
    overlap = set(calibration_years) & set(test_years)
    if overlap:
        raise ValueError(f"calibration and test windows overlap: {sorted(overlap)}")
    if len(calibration_years) < len(components):
        raise ValueError("need at least as many calibration years as components")
    rows = [[c[t] for c in components] for t in calibration_years]
    gram = [[sum(r[i] * r[j] for r in rows) for j in range(len(components))] for i in range(len(components))]
    rhs = [sum(r[i] * actual[t] for r, t in zip(rows, calibration_years)) for i in range(len(components))]
    coefficients = _solve(gram, rhs)

    def predict(t: int) -> BackcastYear:
        return BackcastYear(t, actual[t], sum(b * c[t] for b, c in zip(coefficients, components)))

    return ComponentBackcastResult(tuple(coefficients), tuple(map(predict, calibration_years)),
                                   tuple(map(predict, test_years)))


def _solve(matrix: list[list[float]], rhs: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting for the small normal-equation systems used here."""
    n = len(rhs)
    a = [row[:] + [b] for row, b in zip(matrix, rhs)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(a[r][col]))
        if abs(a[pivot][col]) < 1e-12:
            raise ValueError("components are collinear on the calibration years")
        a[col], a[pivot] = a[pivot], a[col]
        for r in range(col + 1, n):
            f = a[r][col] / a[col][col]
            a[r] = [x - f * y for x, y in zip(a[r], a[col])]
    x = [0.0] * n
    for r in reversed(range(n)):
        x[r] = (a[r][n] - sum(a[r][c] * x[c] for c in range(r + 1, n))) / a[r][r]
    return x

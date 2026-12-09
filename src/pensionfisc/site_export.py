"""Panels for the public website demo: plain, JSON-serialisable dictionaries from public data only.

Every number here is computed by the audited engine (AUDIT.md CP2, CP12); nothing is re-derived in the browser.
"""
from __future__ import annotations

from dataclasses import replace
from datetime import date
from typing import Any

from pensionfisc import datasets, indexation, options, projection, retirees, transition
from pensionfisc.scheme import load_scheme

SCENARIO_LABEL = "Scenario: 80% of the average CPI inflation of the prior three fiscal years (not a government rule)"
SCENARIO_SHARE = 0.8
REAL_VALUE_BASE = (2022, 6)                       # CP2 base month: after the April 2022 increase that July 2022 replaced
REAL_VALUE_PATH_START = date(2022, 3, 1)          # start before April 2022 so the starting level is known
REAL_VALUE_PATH_END = date(2026, 9, 1)            # last published CPI month
CIVIL_DB_BUDGET_FY27_PKR_MN = 272_500             # Budget in Brief 2026-27, civil defined-benefit pensions
RAILWAYS_AND_POST_2019 = 62_076 + 23_619          # Statistical Bulletin 2019-20, Table 1
TRANSITION_LAST_FY = 2057                         # first full career for the first DC cohort (33 years)
TRANSITION_SENSITIVITIES = {"career_years": (28, 38), "other_exit_rate": (0.0, 0.02)}
MONTHS_PER_YEAR = 12


def indexation_panel() -> dict[str, Any]:
    """Granted July increases against the IMF-style two-year CPI rule, a labelled scenario, and real pension value."""
    increases = datasets.load_pension_increases()
    inflation = datasets.cpi_fiscal_year_inflation()
    full = {g.fiscal_year: g for g in indexation.rule_gaps(increases, inflation, 2, 1.0)}
    three = {fy: indexation.cpi_average_rule(inflation, fy, 3) for fy in full if _has_prior(inflation, fy, 3)}
    granted = indexation.july_increase_by_fiscal_year(increases)
    years = [{
        "fiscal_year": fy,
        "granted_pct": gap.granted_pct,
        "rule_pct": gap.rule_pct,
        "gap_pp": gap.gap_pp,
        "three_year_average_cpi_pct": three.get(fy),
        "scenario_rule_pct": None if fy not in three else SCENARIO_SHARE * three[fy],
    } for fy, gap in sorted(full.items())]
    return {
        "scenario_rule_label": SCENARIO_LABEL,
        "scenario_share": SCENARIO_SHARE,
        "baseline_example": _baseline_example(granted),
        "years": years,
        "granted_history": [{"fiscal_year": fy, "granted_pct": pct} for fy, pct in sorted(granted.items())],
        "cpi_fiscal_year_pct": [{"fiscal_year": fy, "inflation_pct": v} for fy, v in sorted(inflation.items())],
        "real_value_path": _real_value_path(increases),
    }


def _baseline_example(granted: dict[int, float]) -> dict[str, float]:
    """A headline increase after the 2025 baseline date, as a share of the pension actually being drawn."""
    prior = granted[projection.BASELINE_INCREASE_FYS[0]]
    latest_fy = projection.BASELINE_INCREASE_FYS[-1]
    headline = granted[latest_fy]
    return {"fiscal_year": latest_fy, "headline_pct": headline, "share_of_pension_drawn_pct": 100 * headline / (100 + prior)}


def _has_prior(inflation: dict[int, float], fiscal_year: int, years: int) -> bool:
    return all(fiscal_year - k in inflation for k in range(1, years + 1))


def _real_value_path(increases) -> list[dict[str, float]]:
    scheme = load_scheme("pakistan", "federal_civil_db")
    nominal = indexation.pension_path(increases, scheme, REAL_VALUE_PATH_START, REAL_VALUE_PATH_END)
    cpi = {(m.year, m.month): m.index for m in datasets.load_cpi_monthly()}
    rows = []
    for ym in sorted(k for k in nominal if k >= REAL_VALUE_BASE and k in cpi):
        nominal_index = 100 * nominal[ym] / nominal[REAL_VALUE_BASE]
        cpi_index = 100 * cpi[ym] / cpi[REAL_VALUE_BASE]
        rows.append({"year": ym[0], "month": ym[1], "nominal_index": nominal_index, "cpi_index": cpi_index,
                     "real_index": 100 * nominal_index / cpi_index})
    return rows


def transition_panel() -> dict[str, Any]:
    """Employer DC contributions for civil servants appointed from 1 July 2024 (CP12), central case and sensitivities."""
    workforce, scales = transition.load_workforce(), retirees.load_pay_scales()
    central = transition.TransitionAssumptions()
    share_ex_rail_post = 1 - RAILWAYS_AND_POST_2019 / sum(workforce.values())
    cases = {"central": central}
    for field, values in TRANSITION_SENSITIVITIES.items():
        for value in values:
            cases[f"{field}={value}"] = replace(central, **{field: value})
    cases["excluding Railways and Post"] = replace(central, headcount_share=share_ex_rail_post)
    fiscal_years = range(central.first_fy, TRANSITION_LAST_FY + 1)
    return {
        "employer_rate": central.employer_rate,
        "civil_db_budget_fy27_pkr_bn": CIVIL_DB_BUDGET_FY27_PKR_MN / 1e3,
        "workforce_basis": "Annual Statistical Bulletin of Federal Government Employees 2019-20 (headcount held flat)",
        "scenarios": {label: [_transition_row(y) for y in transition.project(fiscal_years, workforce, scales, a)]
                      for label, a in cases.items()},
    }


def _transition_row(y: transition.TransitionYear) -> dict[str, float]:
    return {
        "fiscal_year": y.fiscal_year,
        "members": y.member_years,
        "employer_contribution_pkr_bn": y.employer_contribution_pkr_mn / 1e3,
        "contribution_share_of_pay_bill": y.employer_contribution_pkr_mn / y.pay_bill_pkr_mn,
        "pct_of_fy27_civil_db_budget": 100 * y.employer_contribution_pkr_mn / CIVIL_DB_BUDGET_FY27_PKR_MN,
    }


UNVERIFIED_ITEMS_NOTE = (
    "The 2022 and 2025 retained increases and the 1 July 2026 increase are included because the 2026 O.M. names them "
    "for retirements from 1 July 2026. The other retained increases and the medical allowance are not named, so keeping "
    "them for these retirees is unverified."
)
CALIBRATION_WINDOWS = ((2020, 2026), (2021, 2026), (2022, 2026), (2024, 2026))


def options_panel() -> dict[str, Any]:
    """One new retiree costed under each design option (options.py); the grid is precomputed, never recomputed."""
    default = options.RetireeOption()
    return {
        "retiree": {
            "description": "BPS-16 maximum, superannuating at 60 with 30 years' service",
            "retirement_date": options.RETIREMENT_DATE.isoformat(),
            "service_years": options.SERVICE_YEARS,
            "married_share": options.MARRIED_SHARE,
            "life_expectancy_at_birth": options.LATEST_E0,
            "replacement_rate": options.PAK.value("max_replacement_rate", options.RETIREMENT_DATE),
            "commutation_factor": retirees.commutation_factor(options.RETIREMENT_AGE),
            "restoration_years": round(retirees.commutation_factor(options.RETIREMENT_AGE)),
        },
        "defaults": {
            "commuted_share": default.commuted_share, "averaging_months": default.averaging_months,
            "indexation_rule": default.indexation_rule, "long_run_cpi_pct": default.long_run_cpi_pct,
            "increase_method": "baseline", "discount_rate": default.discount_rate,
        },
        "unverified_items_note": UNVERIFIED_ITEMS_NOTE,
        "grid": options.option_grid(),
    }


def financing_panel() -> dict[str, Any]:
    """The pension bill against net federal revenue and GDP, FY2027-FY2047, for each scenario combination."""
    default = projection.ProjectionScenario()
    return {
        "first_fy": projection.FIRST_FY,
        "last_fy": projection.LAST_FY,
        "jump_off": {
            "fiscal_year": projection.FIRST_FY,
            "pension_bill_pkr_bn": projection.BILL_FY27_PKR_BN,
            "net_revenue_pkr_bn": projection.NET_REVENUE_FY27_PKR_BN,
            "source": "Budget in Brief 2026-27, Table 1",
        },
        "baseline_level_fy27": projection.baseline_level_fy27(),
        "stock_growth_calibration": [
            {"start_fy": a, "end_fy": b, "stock_growth": projection.calibrate_stock_growth(a, b)}
            for a, b in CALIBRATION_WINDOWS
        ],
        "defaults": {
            "indexation_rule": default.indexation_rule, "long_run_cpi_pct": default.long_run_cpi_pct,
            "increase_method": "baseline", "stock_growth": default.stock_growth,
        },
        "grid": projection.projection_grid(),
    }

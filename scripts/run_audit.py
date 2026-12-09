"""Reproduce every checkpoint figure reported in AUDIT.md (public data only).

Usage: python scripts/run_audit.py
"""
from __future__ import annotations

import math
from datetime import date

from dataclasses import replace

from pensionfisc import (actives, backcast, cohort, cohort_engine, datasets, dc, demography, indexation, kp, retirees,
                         transition, valuation)
from pensionfisc.scheme import load_scheme

PAK = load_scheme("pakistan", "federal_civil_db")
BASE_YEAR = 2016                      # FY2015-16: first actual after the FY15 gap
CALIBRATION = (2017, 2018, 2019, 2020)
TEST = (2022, 2023, 2024, 2025, 2026)  # FY21 excluded: classification break flagged in the source data
INDEXABLE_SHARES = (1.0, 0.9, 0.8)    # assumption: share of the bill the increase applies to (medical allowance excluded)
PASS_YEAR_PCT, PASS_CUMULATIVE_PCT = 5.0, 2.0   # V2 criteria fixed in the plan before running


def checkpoint_inflation_rules() -> None:
    inflation = datasets.cpi_fiscal_year_inflation()
    print("CP2  CPI fiscal-year inflation (PBS, computed):",
          {fy: round(v, 2) for fy, v in sorted(inflation.items())})
    increases = datasets.load_pension_increases()
    for label, years, share in (("IMF 2-year average", 2, 1.0), ("80% of 3-year average", 3, 0.8)):
        gaps = indexation.rule_gaps(increases, inflation, years, share)
        print(f"CP2  granted minus {label}:",
              {g.fiscal_year: (g.granted_pct, round(g.rule_pct, 2), round(g.gap_pp, 2)) for g in gaps})
    # Start before April 2022 so the June 2022 level includes the 10% that July 2022's 15% replaced.
    path = indexation.pension_path(increases, PAK, date(2022, 3, 1), date(2026, 7, 1))
    cpi = {(m.year, m.month): m.index for m in datasets.load_cpi_monthly()}
    real = path[(2026, 7)] / path[(2022, 6)] / (cpi[(2026, 7)] / cpi[(2022, 6)]) - 1
    print(f"CP2  real value of an existing pension, Jun 2022 -> Jul 2026: {100 * real:+.1f}%")


def checkpoint_backcast() -> None:
    actual = datasets.actual_expenditure()
    increases = datasets.load_pension_increases()
    for share in INDEXABLE_SHARES:
        path = indexation.pension_path(increases, PAK, date(2013, 6, 1), date(2026, 6, 30), share)
        index = indexation.fiscal_year_average(path)
        result = backcast.run_backcast(actual, index, BASE_YEAR, CALIBRATION, TEST)
        worst, cumulative = result.max_abs_test_error_pct(), result.cumulative_test_error_pct()
        verdict = "PASS" if worst <= PASS_YEAR_PCT and abs(cumulative) <= PASS_CUMULATIVE_PCT else "FAIL"
        print(f"CP3  indexable share {share:.1f}: g = {100 * result.growth:.2f}%/yr; "
              f"calibration errors {[round(y.error_pct, 1) for y in result.calibration]}; "
              f"test errors {[(y.fiscal_year, round(y.error_pct, 1)) for y in result.test]}; "
              f"max {worst:.1f}%, cumulative {cumulative:+.1f}% -> {verdict}")


def checkpoint_decomposition() -> None:
    """Diagnostic (not a validation test): bill growth split into indexation and everything else."""
    actual = datasets.actual_expenditure()
    path = indexation.pension_path(datasets.load_pension_increases(), PAK, date(2013, 6, 1), date(2026, 6, 30))
    index = indexation.fiscal_year_average(path)
    years = sorted(actual)
    for prev, year in zip(years, years[1:]):
        n = year - prev
        bill = (actual[year] / actual[prev]) ** (1 / n) - 1
        idx = (index[year] / index[prev]) ** (1 / n) - 1
        print(f"CP3d FY{year}: bill {100 * bill:+5.1f}%  indexation {100 * idx:+5.1f}%  "
              f"residual {100 * ((1 + bill) / (1 + idx) - 1):+5.1f}%" + ("  (2-year average)" if n > 1 else ""))
    bill_ratio, index_ratio = actual[2026] / actual[2020], index[2026] / index[2020]
    share = math.log(index_ratio) / math.log(bill_ratio)
    print(f"CP3d FY20->FY26: bill x{bill_ratio:.2f}, indexation x{index_ratio:.2f} "
          f"-> indexation explains {100 * share:.0f}% of log growth")


FIRST_COHORT, LAST_FY = 2002, 2026
CALIBRATION_V2B = (2016, 2017, 2018, 2019, 2020)   # same window as CP3 (base year now fitted, not anchored)
SENSITIVITIES = {"exit_rate": (0.01, 0.03), "retirement_growth": (-0.01, 0.02), "restoration_from_fy": (2017,),
                 "medical_allowance_rate": (0.20,), "pay_point": ("minimum",)}


def cohort_backcast(assumptions: cohort.CohortAssumptions,
                    actual: dict[int, float] | None = None) -> backcast.ComponentBackcastResult:
    increases, retained = datasets.load_pension_increases(), retirees.load_retained_increases()
    scales = retirees.load_pay_scales()
    path = indexation.pension_path(increases, PAK, date(2001, 6, 1), date(LAST_FY, 6, 30))
    index = indexation.fiscal_year_average(path)
    years = range(2014, LAST_FY + 1)
    entries = {fy: cohort.cohort_entry(fy, PAK, increases, retained, scales, assumptions)
               for fy in range(FIRST_COHORT, LAST_FY + 1)}
    old = cohort.old_stock(years, index, BASE_YEAR, assumptions.exit_rate)
    cohorts = cohort.cohort_bill(years, index, entries, PAK, assumptions)
    actual = datasets.actual_expenditure() if actual is None else actual
    return backcast.run_component_backcast(actual, [old, cohorts], CALIBRATION_V2B, TEST)


def checkpoint_cohort_backcast() -> None:
    increases, retained = datasets.load_pension_increases(), retirees.load_retained_increases()
    central = cohort.CohortAssumptions()
    for fy in (2012, 2016, 2017, 2018, 2022, 2023, 2024, 2025, 2026):
        e = cohort.cohort_entry(fy, PAK, increases, retained, retirees.load_pay_scales(), central)
        print(f"CP5e FY{fy} entry: BPS-16 pay {e.pay:,.0f}; retained multiplier {e.retained_multiplier:.3f}; "
              f"medical share {e.medical_share:.3f}; pension per unit pay "
              f"{(1 - central.commuted_share) * (e.retained_multiplier + e.medical_share):.3f}")
    result = cohort_backcast(central)
    worst, cumulative = result.max_abs_test_error_pct(), result.cumulative_test_error_pct()
    verdict = "PASS" if worst <= PASS_YEAR_PCT and abs(cumulative) <= PASS_CUMULATIVE_PCT else "FAIL"
    print(f"CP5  central: coefficients {tuple(round(c, 4) for c in result.coefficients)}; calibration errors "
          f"{[(y.fiscal_year, round(y.error_pct, 1)) for y in result.calibration]}; test errors "
          f"{[(y.fiscal_year, round(y.error_pct, 1)) for y in result.test]}; max {worst:.1f}%, "
          f"cumulative {cumulative:+.1f}% -> {verdict}")
    for field, values in SENSITIVITIES.items():
        for value in values:
            r = cohort_backcast(replace(central, **{field: value}))
            print(f"CP5s {field}={value}: test errors {[round(y.error_pct, 1) for y in r.test]}; "
                  f"max {r.max_abs_test_error_pct():.1f}%, cumulative {r.cumulative_test_error_pct():+.1f}%")


KP_TOLERANCE = 0.15            # CP6 and CP7 pass bands, registered in AUDIT.md before the run
KP_MARRIED_SHARE = 0.80        # assumption (registered)


def checkpoint_kp_pensioner_liability() -> None:
    s = kp.summary()
    male, female = kp.valuation_tables(s)
    groups = kp.pensioner_age_groups()
    d, g = s["discount_rate"], s["pension_increase"]
    print(f"CP6m life expectancy at 60 after scaling: men {male.life_expectancy(60):.2f}, "
          f"women {female.life_expectancy(60):.2f} (population: "
          f"{demography.load_life_table('male').life_expectancy(60):.2f}, "
          f"{demography.load_life_table('female').life_expectancy(60):.2f})")
    cases = {
        "retirees": (12 * s["retirees_monthly_pension_pkr"] / 1e9,
                     dict(member=male, spouse=female, married_share=KP_MARRIED_SHARE, reversion=0.75),
                     s["liability_retirees_pkr_bn"]),
        "family": (12 * s["family_monthly_pension_pkr"] / 1e9, dict(member=female), s["liability_family_pensioners_pkr_bn"]),
    }
    for name, (annual, kwargs, published) in cases.items():
        value = valuation.pensioner_liability(annual, groups, discount=d, increase=g, **kwargs)
        diff = value / published - 1
        print(f"CP6  {name}: computed Rs{value:,.1f}bn vs published Rs{published:,.1f}bn -> {100 * diff:+.1f}% "
              f"-> {'PASS' if abs(diff) <= KP_TOLERANCE else 'FAIL'}")
    annual, kwargs, published = cases["retirees"]
    value = valuation.pensioner_liability(annual, groups, discount=d, increase=g, commuted_share=0.35, **kwargs)
    diff = value / published - 1
    print(f"CP6b retirees with restoration: Rs{value:,.1f}bn vs Rs{published:,.1f}bn -> {100 * diff:+.1f}% "
          f"-> {'PASS' if abs(diff) <= KP_TOLERANCE else 'FAIL'}")
    sens = {"population mortality (unscaled WPP)": dict(member=demography.load_life_table("male"),
                                                       spouse=demography.load_life_table("female")),
            "married share 60%": dict(married_share=0.60), "married share 100%": dict(married_share=1.0)}
    annual, kwargs, published = cases["retirees"]
    for label, override in sens.items():
        value = valuation.pensioner_liability(annual, groups, discount=d, increase=g, commuted_share=0.35,
                                              **{**kwargs, **override})
        print(f"CP6s retirees with restoration, {label}: Rs{value:,.1f}bn ({100 * (value / published - 1):+.1f}%)")


def checkpoint_normal_cost() -> None:
    s = kp.summary()
    male, female = kp.valuation_tables(s)
    central = valuation.entry_age_normal_cost(male, female, valuation.NewEntrantBasis())
    target = s["normal_cost_pct_pensionable_pay"] / 100
    diff = central.rate / target - 1
    print(f"CP7  normal cost, new entrant at 25 retiring at 60: {100 * central.rate:.1f}% of pensionable pay vs "
          f"KP actuary 62.4% -> {100 * diff:+.1f}% -> {'PASS' if abs(diff) <= KP_TOLERANCE else 'FAIL'}")
    print("CP7c components (% of pay): " + ", ".join(
        f"{k} {100 * v / central.pv_salaries:.1f}" for k, v in central.components.items()))
    variants = {"discount 11%": dict(discount=0.11), "discount 9%": dict(discount=0.09),
                "pension increase 7%": dict(pension_increase=0.07), "pension increase 9%": dict(pension_increase=0.09),
                "retire after 25 years (age 50)": dict(retirement_age=50), "entry at 30": dict(entry_age=30),
                "no retained uplift": dict(retained_uplift=0.0), "no medical allowance": dict(medical_share=0.0),
                "no restoration": dict(restoration_years=99), "no family pension": dict(married_share=0.0)}
    for label, change in variants.items():
        r = valuation.entry_age_normal_cost(male, female, replace(valuation.NewEntrantBasis(), **change))
        print(f"CP7s {label}: {100 * r.rate:.1f}%")
    pop = valuation.entry_age_normal_cost(demography.load_life_table("male"), demography.load_life_table("female"),
                                          valuation.NewEntrantBasis())
    print(f"CP7s population mortality (unscaled WPP): {100 * pop.rate:.1f}%")
    rules_2025 = replace(valuation.NewEntrantBasis(), retained_uplift=0.0, medical_share=0.0, restoration_years=99)
    print(f"CP7s formula pension only (no uplift, MA, restoration): "
          f"{100 * valuation.entry_age_normal_cost(male, female, rules_2025).rate:.1f}%")


# CP8: KP increases from 2021 (2021 notification; 2022-2025 budget reports) vs the valuation's 8% a year
KP_INCREASES = {2022: 0.10, 2023: 0.15, 2024: 0.175, 2025: 0.15, 2026: 0.07}
KP_OUTTURN = {2022: 94.6, 2025: 160.0, 2026: 190.0}   # Khalid et al. (2023); KP Fiscal Risk Statement FY26
CP8_TOLERANCE = 0.10
DC_RETURNS = {
    "cautious": {"equity_index": 0.045, "equity_active": 0.045, "debt": 0.015, "money_market": 0.005},
    "NBP 2013-26 record": {"equity_index": 0.108, "equity_active": 0.108, "debt": 0.014, "money_market": 0.001},
    "equity stagnation": {"equity_index": 0.01, "equity_active": 0.01, "debt": 0.015, "money_market": 0.005},
}


def checkpoint_kp_projection(increases: dict[int, float] = KP_INCREASES, label: str = "central") -> None:
    rows = _rows_cash()
    index, results = 1.0, []
    for k, fy in enumerate(sorted(rows)):
        index *= 1 + increases[fy]
        lump, pension = rows[fy]
        adjusted = lump + pension * index / (1 + kp.summary()["pension_increase"]) ** (k + 1)
        if fy in KP_OUTTURN:
            results.append((fy, adjusted, KP_OUTTURN[fy]))
    verdict = all(abs(a / o - 1) <= CP8_TOLERANCE for fy, a, o in results if fy >= 2025)
    print(f"CP8  {label}: " + "; ".join(f"FY{fy} {a:.1f} vs {o:.1f} ({100 * (a / o - 1):+.1f}%)" for fy, a, o in results)
          + f" -> {'PASS' if verdict else 'FAIL'}")


def _rows_cash() -> dict[int, tuple[float, float]]:
    from pensionfisc.datasets import _rows
    return {int(r["fiscal_year"]): (float(r["lump_sums_pkr_bn"]), float(r["pensions_pkr_bn"]))
            for r in _rows("pakistan", "kp2020_projected_cash_flow.csv") if int(r["fiscal_year"]) <= 2026}


def checkpoint_dc_comparison() -> None:
    for name, returns in DC_RETURNS.items():
        fed, kpo = dc.project(dc.FEDERAL, returns), dc.project(dc.KP, returns)
        fund = dc.project(dc.FEDERAL, returns, allocation=dc.kp_default).replacement_rate - fed.replacement_rate
        cash = dc.project(dc.KP, returns, allocation=dc.federal_default).replacement_rate - fed.replacement_rate
        print(f"CP9  {name}: federal {100 * fed.replacement_rate:.1f}% (balance {fed.balance_at_retirement:.2f}x), "
              f"KP {100 * kpo.replacement_rate:.1f}% ({kpo.balance_at_retirement:.2f}x); default fund "
              f"{100 * fund:+.1f} pts, cash rule {100 * cash:+.1f} pts")


TIMING_YEARS = (2016, 2017)                 # CP10: the two years whose fourth quarters look displaced
CP10_TOLERANCE_PCT = 3.0


def _median_q4_share(quarters: dict) -> float:
    others = sorted(q.q4_share for fy, q in quarters.items() if fy not in TIMING_YEARS)
    mid = len(others) // 2
    return (others[mid - 1] + others[mid]) / 2 if len(others) % 2 == 0 else others[mid]


def timing_normalised_actuals() -> dict[int, float]:
    """Actuals with FY16 and FY17 replaced by their CP10 timing-normalised values."""
    quarters = {q.fiscal_year: q for q in datasets.load_pension_quarterly()}
    s = _median_q4_share(quarters)
    return {**datasets.actual_expenditure(), **{fy: quarters[fy].timing_normalised(s) for fy in TIMING_YEARS}}


def checkpoint_fy17_timing() -> None:
    quarters = {q.fiscal_year: q for q in datasets.load_pension_quarterly()}
    s = _median_q4_share(quarters)
    print("CP10 Q4 share of the year: " + ", ".join(f"FY{fy} {100 * q.q4_share:.1f}%" for fy, q in sorted(quarters.items()))
          + f"; median of the other years {100 * s:.2f}%")
    actual = dict(datasets.actual_expenditure())
    for fy in TIMING_YEARS:
        normalised = quarters[fy].timing_normalised(s)
        print(f"CP10 FY{fy}: actual {actual[fy] / 1e3:.1f}bn, timing-normalised {normalised / 1e3:.1f}bn "
              f"({(normalised - actual[fy]) / 1e3:+.1f}bn)")
        actual[fy] = normalised
    base, adjusted = cohort_backcast(cohort.CohortAssumptions()), cohort_backcast(cohort.CohortAssumptions(), actual)
    errors = {y.fiscal_year: y.error_pct for y in adjusted.calibration}
    verdict = all(abs(errors[fy]) <= CP10_TOLERANCE_PCT for fy in TIMING_YEARS)
    print(f"CP10 calibration errors before {[(y.fiscal_year, round(y.error_pct, 1)) for y in base.calibration]}; "
          f"after {[(fy, round(e, 1)) for fy, e in errors.items()]} -> H {'SUPPORTED' if verdict else 'NOT SUPPORTED'}")
    print(f"CP10 test errors after refit (post hoc, CP5 verdict unchanged): "
          f"{[round(y.error_pct, 1) for y in adjusted.test]}; max {adjusted.max_abs_test_error_pct():.1f}%, "
          f"cumulative {adjusted.cumulative_test_error_pct():+.2f}%")


SIR_DBO_30JUN2021_PKR_BN = 2900.0           # SIR Consultants (2021), cited by Khawar (2024) p.5
CP11_TOLERANCE = 0.25
PENSION_IN_PAYMENT_SHARE = 0.80             # assumption: rest of the cash bill is commutation lump sums


def checkpoint_federal_dbo() -> None:
    s = kp.summary()
    civil = next(e.civil_pkr_mn for e in datasets.load_pension_expenditure()
                 if e.fiscal_year == 2021 and e.series == "revised_estimate") / 1e3
    total_ratio = s["liability_total_pkr_bn"] / s["benefits_paid_fy2020_pkr_bn"]
    pensioner_liability = s["liability_retirees_pkr_bn"] + s["liability_family_pensioners_pkr_bn"]
    pensioner_ratio = pensioner_liability / (MONTHS_PER_YEAR * (s["retirees_monthly_pension_pkr"]
                                                                + s["family_monthly_pension_pkr"]) / 1e9)
    estimate = civil * total_ratio
    diff = estimate / SIR_DBO_30JUN2021_PKR_BN - 1
    print(f"CP11 federal civil cash bill FY21 (revised) Rs{civil:.0f}bn x KP DBO/benefits {total_ratio:.2f} = "
          f"Rs{estimate:,.0f}bn vs SIR Rs{SIR_DBO_30JUN2021_PKR_BN:,.0f}bn ({100 * diff:+.1f}%) -> "
          f"{'PASS' if abs(diff) <= CP11_TOLERANCE else 'FAIL'}")
    pensioners = civil * PENSION_IN_PAYMENT_SHARE * pensioner_ratio
    kp_mix = (s["liability_total_pkr_bn"] - pensioner_liability) / pensioner_liability
    left = SIR_DBO_30JUN2021_PKR_BN - pensioners
    print(f"CP11 diagnostic: pensioners alone Rs{pensioners:,.0f}bn (KP ratio {pensioner_ratio:.2f} per rupee a year); "
          f"leaves Rs{left:,.0f}bn of the Rs2.9tn for actives, {left / pensioners:.2f}x the pensioner part "
          f"(KP: {kp_mix:.2f}x)")
    # post hoc triangulation: KP's active liability per rupee of monthly pay, on the federal pay bill in force in FY21
    fed_pay = transition.project([2021], transition.load_workforce(), retirees.load_pay_scales())[0].pay_bill_pkr_mn
    actives = (s["liability_total_pkr_bn"] - pensioner_liability) * fed_pay / 1e3 / MONTHS_PER_YEAR / (
        s["actives_monthly_pensionable_pay_pkr"] / 1e9)
    print(f"CP11 post hoc: actives on KP's liability per rupee of pay, federal basic pay bill Rs{fed_pay / 1e3:.0f}bn "
          f"(BPS-2017, 2019 headcount) -> Rs{actives:,.0f}bn; pensioners + actives Rs{pensioners + actives:,.0f}bn")


MONTHS_PER_YEAR = 12
KP_DC_MEMBERS_JUN2025, KP_DC_EMPLOYER_FY25_PKR_BN, KP_DC_START_YEARS = 59_433, 1.5, 3
CP12_TOLERANCE = 0.25
RAILWAYS_AND_POST_2019 = 62_076 + 23_619    # Statistical Bulletin 2019-20, Table 1
CIVIL_DB_BUDGET_FY27_PKR_MN = 272_500       # Budget in Brief 2026-27
TRANSITION_SENSITIVITIES = {"career_years": (28, 38), "other_exit_rate": (0.0, 0.02)}


def checkpoint_transition_cost() -> None:
    workforce, scales = transition.load_workforce(), retirees.load_pay_scales()
    central = transition.TransitionAssumptions()
    kp_pay = 1e9 * KP_DC_EMPLOYER_FY25_PKR_BN / (KP_DC_MEMBERS_JUN2025 * central.employer_rate * MONTHS_PER_YEAR)
    kp_intake = KP_DC_MEMBERS_JUN2025 / KP_DC_START_YEARS / kp.summary()["actives_count"]
    years = transition.project(range(2025, 2028), workforce, scales, central)
    fy25 = years[0]
    diff = fy25.average_member_monthly_pay / kp_pay - 1
    print(f"CP12 workforce {sum(workforce.values()):,}; intake {100 * transition.tenure_weights(central)[0]:.2f}% a year "
          f"(KP observed {100 * kp_intake:.1f}%); FY25 average member basic pay Rs{fy25.average_member_monthly_pay:,.0f} "
          f"a month vs KP implied Rs{kp_pay:,.0f} ({100 * diff:+.1f}%) -> {'PASS' if abs(diff) <= CP12_TOLERANCE else 'FAIL'}")
    for y in years:
        print(f"CP12 FY{y.fiscal_year}: members {y.member_years:,.0f}; employer contribution "
              f"Rs{y.employer_contribution_pkr_mn / 1e3:.2f}bn (DC members hold {100 * y.dc_share_of_pay_bill:.1f}% of the "
              f"basic pay bill of Rs{y.pay_bill_pkr_mn / 1e3:,.0f}bn; contribution = "
              f"{100 * y.employer_contribution_pkr_mn / CIVIL_DB_BUDGET_FY27_PKR_MN:.1f}% of the FY27 civil DB pension budget)")
    _transition_path("central", workforce, scales, central)
    for field, values in TRANSITION_SENSITIVITIES.items():
        for value in values:
            _transition_path(f"{field}={value}", workforce, scales, replace(central, **{field: value}))
    share = 1 - RAILWAYS_AND_POST_2019 / sum(workforce.values())
    _transition_path("excluding Railways and Post", workforce, scales, replace(central, headcount_share=share))


def _transition_path(label: str, workforce, scales, a: transition.TransitionAssumptions) -> None:
    marks = (2027, 2030, 2035, 2045, 2057)
    path = transition.project(marks, workforce, scales, a)
    fy27 = path[0]
    print(f"CP12 {label}: FY27 Rs{fy27.employer_contribution_pkr_mn / 1e3:.2f}bn; employer contribution as % of the "
          f"basic pay bill " + ", ".join(f"FY{y.fiscal_year} {100 * y.employer_contribution_pkr_mn / y.pay_bill_pkr_mn:.2f}%"
                                         for y in path))


LATEST_E0 = 67.8                 # Economic Survey of Pakistan 2025-26, Table 11.1: life expectancy at birth, 2024
LIFE_TABLE_YEAR = 2024
EARLY_SHARES = (0.10, 0.15, 0.20, 0.25)
PUNJAB_EARLY_SHARE = 0.60        # Punjab Jan 2019 (SBP 2020-21 Q1 special section): labelled extra sensitivity only
ENGINE_YEARS = range(2014, LAST_FY + 1)


def engine_tables() -> dict[str, tuple[demography.LifeTable, demography.LifeTable]]:
    male, female = demography.load_life_table("male", LIFE_TABLE_YEAR), demography.load_life_table("female", LIFE_TABLE_YEAR)
    factor = demography.calibrate_both_sexes_at_birth(male, female, LATEST_E0)
    return {"population e0 67.8": (demography.scaled(male, factor), demography.scaled(female, factor)),
            "KP pensioner basis": kp.valuation_tables()}


def engine_backcast(a: cohort_engine.EngineAssumptions, tables) -> backcast.ComponentBackcastResult:
    increases, retained, scales = datasets.load_pension_increases(), retirees.load_retained_increases(), \
        retirees.load_pay_scales()
    path = indexation.pension_path(increases, PAK, date(2001, 6, 1), date(LAST_FY, 6, 30))
    index = indexation.fiscal_year_average(path)
    member, spouse = tables
    old = cohort_engine.old_stock(ENGINE_YEARS, index, PAK, member, spouse, a)
    flows = cohort_engine.cohort_flows(ENGINE_YEARS, index, PAK, increases, retained, scales, member, spouse, a)
    return backcast.run_component_backcast(timing_normalised_actuals(), [old, flows], CALIBRATION_V2B, TEST)


def checkpoint_cohort_engine() -> None:
    m, f = engine_tables()["population e0 67.8"]
    print(f"CP13 mortality: e0 {m.life_expectancy(0):.2f} / {f.life_expectancy(0):.2f}, e60 "
          f"{m.life_expectancy(60):.2f} / {f.life_expectancy(60):.2f} (men / women), both sexes "
          f"{demography.combined_life_expectancy_at_birth(m, f):.2f}")
    for label, tables in engine_tables().items():
        for share in EARLY_SHARES + (PUNJAB_EARLY_SHARE,):
            r = engine_backcast(cohort_engine.EngineAssumptions(early_share=share), tables)
            worst, cumulative = r.max_abs_test_error_pct(), r.cumulative_test_error_pct()
            verdict = ("PASS" if worst <= PASS_YEAR_PCT and abs(cumulative) <= PASS_CUMULATIVE_PCT else "FAIL")
            tag = " (Punjab sensitivity, no verdict)" if share == PUNJAB_EARLY_SHARE else f" -> {verdict}"
            old_share = r.coefficients[0] / r.calibration[0].actual if r.calibration else float("nan")
            print(f"CP13 {label}, early {100 * share:.0f}%: retirements/yr {1e6 * r.coefficients[1]:,.0f}; "
                  f"old stock Rs{r.coefficients[0] / 1e3:.1f}bn in FY16 ({100 * old_share:.0f}% of the bill); calibration "
                  f"{[round(y.error_pct, 1) for y in r.calibration]}; test {[round(y.error_pct, 1) for y in r.test]}; "
                  f"max {worst:.1f}%, cumulative {cumulative:+.2f}%{tag}")


OLD_STOCK_FIXED_SHARES = (0.15, 0.25, 0.35)   # CP13d: post hoc, bracketing the KP 2020 age profile
RETIREMENT_GROWTHS = (0.02, 0.04, 0.06)


def _fit_cohorts_only(actual, old, flows, old_share: float):
    """k fitted on the calibration years with the old stock fixed at a share of the FY16 actual."""
    a = old_share * actual[CALIBRATION_V2B[0]]
    k = (sum(flows[t] * (actual[t] - a * old[t]) for t in CALIBRATION_V2B)
         / sum(flows[t] ** 2 for t in CALIBRATION_V2B))
    errors = [100 * ((a * old[t] + k * flows[t]) / actual[t] - 1) for t in TEST]
    cal = [100 * ((a * old[t] + k * flows[t]) / actual[t] - 1) for t in CALIBRATION_V2B]
    cumulative = 100 * (sum(a * old[t] + k * flows[t] for t in TEST) / sum(actual[t] for t in TEST) - 1)
    return k, cal, errors, cumulative


def checkpoint_cohort_engine_diagnostics() -> None:
    """CP13d (post hoc, no verdicts): why the free fit gives a negative old stock."""
    increases, retained, scales = datasets.load_pension_increases(), retirees.load_retained_increases(), \
        retirees.load_pay_scales()
    index = indexation.fiscal_year_average(indexation.pension_path(increases, PAK, date(2001, 6, 1),
                                                                   date(LAST_FY, 6, 30)))
    actual = timing_normalised_actuals()
    member, spouse = engine_tables()["population e0 67.8"]
    for lumps in (True, False):
        a = cohort_engine.EngineAssumptions(early_share=0.15, include_lump_sums=lumps)
        old = cohort_engine.old_stock(ENGINE_YEARS, index, PAK, member, spouse, a)
        flows = cohort_engine.cohort_flows(ENGINE_YEARS, index, PAK, increases, retained, scales, member, spouse, a)
        free = backcast.run_component_backcast(actual, [old, flows], CALIBRATION_V2B, TEST)
        print(f"CP13d lump sums {'in' if lumps else 'out'}: free fit old stock Rs{free.coefficients[0] / 1e3:.1f}bn; "
              f"test {[round(y.error_pct, 1) for y in free.test]}, cumulative {free.cumulative_test_error_pct():+.2f}%")
        growth = {t: flows[t] / flows[2016] for t in (2020, 2026)}
        print(f"CP13d   cohort component growth FY16->FY20 x{growth[2020]:.2f}, FY16->FY26 x{growth[2026]:.2f}; "
              f"bill x{actual[2020] / actual[2016]:.2f}, x{actual[2026] / actual[2016]:.2f}; "
              f"old stock x{old[2020]:.2f}, x{old[2026]:.2f}")
        for share in OLD_STOCK_FIXED_SHARES:
            k, cal, errors, cumulative = _fit_cohorts_only(actual, old, flows, share)
            print(f"CP13d   old stock fixed at {100 * share:.0f}% of FY16: retirements/yr {1e6 * k:,.0f}; calibration "
                  f"{[round(e, 1) for e in cal]}; test {[round(e, 1) for e in errors]}; max "
                  f"{max(map(abs, errors)):.1f}%, cumulative {cumulative:+.2f}%")
    for growth in RETIREMENT_GROWTHS:
        a = cohort_engine.EngineAssumptions(early_share=0.15, retirement_growth=growth)
        old = cohort_engine.old_stock(ENGINE_YEARS, index, PAK, member, spouse, a)
        flows = cohort_engine.cohort_flows(ENGINE_YEARS, index, PAK, increases, retained, scales, member, spouse, a)
        free = backcast.run_component_backcast(actual, [old, flows], CALIBRATION_V2B, TEST)
        k, cal, errors, cumulative = _fit_cohorts_only(actual, old, flows, 0.25)
        print(f"CP13d retirements growing {100 * growth:.0f}%/yr: free-fit old stock "
              f"{100 * free.coefficients[0] / actual[2016]:.0f}% of FY16, test cumulative "
              f"{free.cumulative_test_error_pct():+.2f}%; with old stock fixed at 25%: test "
              f"{[round(e, 1) for e in errors]}, cumulative {cumulative:+.2f}%")


BULLETIN_GROWTH = (565_082 / 449_964) ** (1 / 9) - 1      # actual strength 2010-11 to 2019-20 (Table 18)
CP13B_GROWTHS = (BULLETIN_GROWTH, 0.0, 0.05)
CP13B_OLD_STOCK_RANGE = (0.10, 0.40)


def _nonnegative_fit(actual, old, flows):
    """Least squares on the calibration years with both coefficients constrained to be non-negative."""
    free = backcast.run_component_backcast(actual, [old, flows], CALIBRATION_V2B, TEST)
    if min(free.coefficients) >= 0:
        return free.coefficients
    fits = []
    for keep, comp in ((0, old), (1, flows)):
        coef = max(0.0, sum(comp[t] * actual[t] for t in CALIBRATION_V2B) / sum(comp[t] ** 2 for t in CALIBRATION_V2B))
        sse = sum((actual[t] - coef * comp[t]) ** 2 for t in CALIBRATION_V2B)
        fits.append((sse, (coef, 0.0) if keep == 0 else (0.0, coef)))
    return min(fits)[1]


def checkpoint_cohort_engine_constrained() -> None:
    increases, retained, scales = datasets.load_pension_increases(), retirees.load_retained_increases(), \
        retirees.load_pay_scales()
    index = indexation.fiscal_year_average(indexation.pension_path(increases, PAK, date(2001, 6, 1),
                                                                   date(LAST_FY, 6, 30)))
    actual = timing_normalised_actuals()
    for label, (member, spouse) in engine_tables().items():
        for growth in CP13B_GROWTHS:
            for share in EARLY_SHARES:
                a = cohort_engine.EngineAssumptions(early_share=share, retirement_growth=growth)
                old = cohort_engine.old_stock(ENGINE_YEARS, index, PAK, member, spouse, a)
                flows = cohort_engine.cohort_flows(ENGINE_YEARS, index, PAK, increases, retained, scales, member,
                                                   spouse, a)
                b_old, b_flow = _nonnegative_fit(actual, old, flows)
                errors = [100 * ((b_old * old[t] + b_flow * flows[t]) / actual[t] - 1) for t in TEST]
                cumulative = 100 * (sum(b_old * old[t] + b_flow * flows[t] for t in TEST)
                                    / sum(actual[t] for t in TEST) - 1)
                old_share = b_old / actual[2016]
                lo, hi = CP13B_OLD_STOCK_RANGE
                ok = (max(map(abs, errors)) <= PASS_YEAR_PCT and abs(cumulative) <= PASS_CUMULATIVE_PCT
                      and lo <= old_share <= hi)
                print(f"CP13b {label}, growth {100 * growth:.2f}%, early {100 * share:.0f}%: old stock "
                      f"{100 * old_share:.0f}% of FY16; retirements FY02 {1e6 * b_flow:,.0f}; test "
                      f"{[round(e, 1) for e in errors]}; cumulative {cumulative:+.2f}% -> {'PASS' if ok else 'FAIL'}")


CP15_TARGET_PKR_BN = 1555.493                 # KP Table 2: actives, retirement benefits, 30.06.2020
CP15_TOLERANCE = 0.15
PHASE2_EARLY_SHARES = (0.0, 0.10, 0.15, 0.20, 0.25)
PAY_PER_SERVICE_YEAR = 0.025                  # B3 sensitivity


def kp_census_cells(pay_per_service_year: float = 0.0, joint_only: bool = False):
    from pensionfisc.datasets import _rows
    ages = _rows("pakistan", "kp2020_actives_by_age.csv")
    services = _rows("pakistan", "kp2020_actives_by_service.csv")
    mid = lambda r, lo, hi: round((int(r[lo]) + int(r[hi])) / 2)
    age_mid = {mid(r, "age_from", "age_to") if r["group"] != "60+" else 60: float(r["count"]) for r in ages}
    age_top = {(mid(r, "age_from", "age_to") if r["group"] != "60+" else 60): int(r["age_to"]) for r in ages}
    svc_mid = {mid(r, "service_from", "service_to"): float(r["count"]) for r in services}
    svc_low = {mid(r, "service_from", "service_to"): int(r["service_from"]) for r in services}
    feasible = lambda a, s: svc_low[s] <= age_top[a] - actives.MIN_ENTRY_AGE
    joint = actives.ipf_joint(age_mid, svc_mid, feasible)
    if joint_only:
        return joint
    s = kp.summary()
    pay = 12 * s["actives_monthly_pensionable_pay_pkr"] / s["actives_count"]
    return actives.census_cells(joint, pay, pay_per_service_year)


def checkpoint_active_liability_kp() -> None:
    male, female = kp.valuation_tables()
    basis = valuation.NewEntrantBasis()
    for growth in (0.0, PAY_PER_SERVICE_YEAR):
        cells = kp_census_cells(growth)
        members = sum(c.count for c in cells)
        print(f"CP15 census (pay/service {100 * growth:.1f}%): {members:,.0f} members, mean age "
              f"{sum(c.count * c.age for c in cells) / members:.1f}, mean service "
              f"{sum(c.count * c.service for c in cells) / members:.1f}")
        for attribution in ("straight", "formula"):
            label = "registered s/S" if attribution == "straight" else "IPSAS-39 formula (correction)"
            for share in PHASE2_EARLY_SHARES:
                value = actives.total_liability(cells, male, female, basis, share, attribution) / 1e9
                diff = value / CP15_TARGET_PKR_BN - 1
                print(f"CP15 {label}, pay/service {100 * growth:.1f}%, early {100 * share:.0f}%: Rs{value:,.1f}bn "
                      f"({100 * diff:+.1f}%) -> {'PASS' if abs(diff) <= CP15_TOLERANCE else 'FAIL'}")


FEDERAL_VALUATION_DATE = date(2021, 6, 30)


def federal_cells(pay_per_service_year: float, headcount_share: float = 1.0) -> list[actives.Cell]:
    """B9-B11: federal grades (2019-20 bulletin) x KP's joint age-service mix, pay at KP's position in each scale."""
    from pensionfisc.datasets import _rows
    joint = kp_census_cells(joint_only=True)
    kp_total = sum(joint.values())
    scales = retirees.load_pay_scales()
    kp_pay = {int(r["bps"]): float(r["average_monthly_pensionable_pay"])
              for r in _rows("pakistan", "kp2020_actives_by_bps.csv")}
    cells = []
    for bps, count in transition.load_workforce().items():
        kp_scale = retirees.scale_in_force(date(2020, 6, 30), bps, scales)
        position = (kp_pay[bps] - kp_scale.minimum) / (kp_scale.maximum - kp_scale.minimum)
        fed = retirees.scale_in_force(FEDERAL_VALUATION_DATE, bps, scales)
        pay = 12 * (fed.minimum + position * (fed.maximum - fed.minimum))
        grade_joint = {k: v * headcount_share * count / kp_total for k, v in joint.items()}
        cells.extend(actives.census_cells(grade_joint, pay, pay_per_service_year))
    return cells


def checkpoint_active_liability_federal() -> None:
    male, female = kp.valuation_tables()
    basis = valuation.NewEntrantBasis()
    no_rail_post = 1 - RAILWAYS_AND_POST_2019 / sum(transition.load_workforce().values())
    for growth in (0.0, PAY_PER_SERVICE_YEAR):
        cells = federal_cells(growth)
        bill = sum(c.count * c.annual_pay for c in cells) / 1e9
        print(f"CP16 pay/service {100 * growth:.1f}%: {sum(c.count for c in cells):,.0f} members, basic pay bill "
              f"Rs{bill:,.0f}bn a year (BPS-2017 at 30.06.2021)")
        for attribution in ("straight", "formula"):
            values = [actives.total_liability(cells, male, female, basis, share, attribution) / 1e9
                      for share in PHASE2_EARLY_SHARES]
            label = "registered s/S" if attribution == "straight" else "IPSAS-39 formula"
            print(f"CP16 {label}, pay/service {100 * growth:.1f}%: actives retirement liability, early "
                  + ", ".join(f"{100 * sh:.0f}% Rs{v:,.0f}bn" for sh, v in zip(PHASE2_EARLY_SHARES, values))
                  + f"; excluding Railways and Post x{no_rail_post:.3f}")


if __name__ == "__main__":
    print(PAK.disclaimer)
    checkpoint_inflation_rules()
    checkpoint_backcast()
    checkpoint_decomposition()
    checkpoint_cohort_backcast()
    checkpoint_kp_pensioner_liability()
    checkpoint_normal_cost()
    checkpoint_kp_projection()
    checkpoint_kp_projection({**KP_INCREASES, 2025: 0.175}, "2024 increase 17.5%")
    checkpoint_dc_comparison()
    checkpoint_fy17_timing()
    checkpoint_federal_dbo()
    checkpoint_transition_cost()
    checkpoint_cohort_engine()
    checkpoint_cohort_engine_diagnostics()
    checkpoint_cohort_engine_constrained()
    checkpoint_active_liability_kp()
    checkpoint_active_liability_federal()

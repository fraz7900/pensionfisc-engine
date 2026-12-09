"""V0-style identities for the cohort-lite aggregate and the component back-cast."""
from datetime import date

import pytest

from pensionfisc import cohort
from pensionfisc.backcast import run_component_backcast
from pensionfisc.datasets import load_pension_increases
from pensionfisc.retirees import load_pay_scales, load_retained_increases
from pensionfisc.scheme import load_scheme

PAK = load_scheme("pakistan", "federal_civil_db")
FLAT = {t: 1.0 for t in range(2000, 2031)}


def one_cohort(multiplier=1.5, medical=0.0, tau=2020):
    return {tau: cohort.CohortEntry(tau, 100.0, multiplier, medical)}


def test_single_cohort_enters_at_half_weight_then_runs_off():
    a = cohort.CohortAssumptions(exit_rate=0.1, commuted_share=0.0, restoration_years=99, first_cohort_fy=2020)
    bill = cohort.cohort_bill(range(2020, 2023), FLAT, one_cohort(), PAK, a)
    assert bill[2020] == pytest.approx(0.5 * 150)
    assert bill[2022] == pytest.approx(150 * 0.9 ** 2)


def test_commuted_share_is_restored_after_the_restoration_period():
    a = cohort.CohortAssumptions(exit_rate=0.0, commuted_share=0.35, restoration_years=12, restoration_from_fy=2016,
                                 first_cohort_fy=2004, medical_allowance_rate=0.0)
    bill = cohort.cohort_bill([2015, 2016], FLAT, one_cohort(1.0, tau=2004), PAK, a)
    assert bill[2015] == pytest.approx(65.0)          # net pension only
    assert bill[2016] == pytest.approx(100.0)         # commuted 35 restored from FY16


def test_pre_2010_cohort_gets_frozen_medical_allowance_from_fy2011():
    a = cohort.CohortAssumptions(exit_rate=0.0, commuted_share=0.0, restoration_years=99, first_cohort_fy=2004)
    bill = cohort.cohort_bill([2010, 2011], FLAT, one_cohort(1.0, tau=2004), PAK, a)
    assert bill[2010] == pytest.approx(100.0)
    assert bill[2011] == pytest.approx(125.0)         # 25% of pension drawn after the 2010 increase


def test_medical_allowance_is_frozen_while_pension_is_indexed():
    index = {t: 1.1 ** (t - 2015) for t in range(2015, 2020)}
    a = cohort.CohortAssumptions(exit_rate=0.0, commuted_share=0.0, restoration_years=99, first_cohort_fy=2015)
    bill = cohort.cohort_bill([2016, 2019], index, {2015: cohort.CohortEntry(2015, 100.0, 1.0, 0.25)}, PAK, a)
    medical = 100 * 0.25 * 1.25                       # 2015 uplift of the medical allowance
    assert bill[2019] - medical == pytest.approx(100 * 1.1 ** 4)
    assert bill[2016] - medical == pytest.approx(110.0)


def test_old_stock_is_one_in_base_year():
    assert cohort.old_stock([2016, 2017], FLAT, 2016, 0.02) == {2016: 1.0, 2017: pytest.approx(0.98)}


def test_cohort_entry_uses_the_scale_in_force_and_retained_increases():
    e = cohort.cohort_entry(2023, PAK, load_pension_increases(), load_retained_increases(), load_pay_scales(),
                            cohort.CohortAssumptions())
    assert e.pay == 95_870                            # BPS-16 maximum, BPS-2022
    assert e.retained_multiplier == pytest.approx(1.15 * 1.075 * 1.15)  # 2011, 2015, 2022 increases
    assert e.medical_share == pytest.approx(0.25)


def test_component_backcast_recovers_exact_coefficients():
    x = {t: 1.0 + 0.1 * t for t in range(10)}
    y = {t: float(t * t) for t in range(10)}
    actual = {t: 3 * x[t] + 2 * y[t] for t in range(10)}
    r = run_component_backcast(actual, [x, y], [0, 1, 2, 3], [7, 8, 9])
    assert r.coefficients == pytest.approx((3.0, 2.0))
    assert r.max_abs_test_error_pct() == pytest.approx(0.0, abs=1e-9)
    assert r.cumulative_test_error_pct() == pytest.approx(0.0, abs=1e-9)


def test_component_backcast_guards():
    x = {t: 1.0 for t in range(5)}
    with pytest.raises(ValueError):
        run_component_backcast(x, [x, x], [0, 1, 2], [4])         # collinear
    with pytest.raises(ValueError):
        run_component_backcast(x, [x, x], [0], [4])               # too few calibration years
    with pytest.raises(ValueError):
        run_component_backcast(x, [x], [0, 1], [1])               # overlap

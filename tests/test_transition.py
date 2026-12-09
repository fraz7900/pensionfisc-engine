"""Transition cost of the federal DC scheme: identities and data checks."""
from datetime import date

import pytest

from pensionfisc import datasets, transition
from pensionfisc.retirees import PayScale, load_pay_scales, scale_in_force

FLAT = (PayScale(0, date(2000, 7, 1), 1, 1000, 0, 1000),)      # one grade, pay never changes
ONE_GRADE = {1: 1000}


def test_bulletin_workforce_reproduces_published_totals():
    w = transition.load_workforce()
    assert sum(w.values()) == 565_082
    assert sum(v for k, v in w.items() if k >= 17) == 26_481


def test_tenure_weights_sum_to_one_and_give_the_intake_rate():
    a = transition.TransitionAssumptions(career_years=10, other_exit_rate=0.0)
    weights = transition.tenure_weights(a)
    assert sum(weights) == pytest.approx(1.0)
    assert weights[0] == pytest.approx(0.1)                       # no other exits: 1 / career
    with pytest.raises(ValueError):
        transition.tenure_weights(transition.TransitionAssumptions(career_years=0))


def test_flat_pay_contribution_share_rises_linearly_to_the_full_rate():
    a = transition.TransitionAssumptions(career_years=10, other_exit_rate=0.0, first_fy=2025)
    years = transition.project(range(2024, 2036), ONE_GRADE, FLAT, a)
    by_fy = {y.fiscal_year: y for y in years}
    assert by_fy[2024].employer_contribution_pkr_mn == 0.0
    assert by_fy[2025].dc_share_of_pay_bill == pytest.approx(0.05)    # the first intake, half a year
    assert by_fy[2027].dc_share_of_pay_bill == pytest.approx(0.25)
    full = by_fy[2035]
    assert full.dc_share_of_pay_bill == pytest.approx(0.95)
    assert full.employer_contribution_pkr_mn == pytest.approx(0.12 * full.member_pay_bill_pkr_mn)
    assert full.average_member_monthly_pay == pytest.approx(1000)


def test_pay_follows_increments_to_the_maximum():
    s = scale_in_force(date(2026, 7, 1), 17, load_pay_scales())
    assert (s.minimum, s.maximum) == (54_140, 136_340)
    assert transition.basic_pay(s, 0) == s.minimum
    assert transition.basic_pay(s, 3) == s.minimum + 3 * s.increment
    assert transition.basic_pay(s, 40) == s.maximum


def test_quarterly_totals_match_annual_actuals_and_normalise():
    actual = datasets.actual_expenditure()
    quarters = datasets.load_pension_quarterly()
    for q in quarters:
        assert q.cumulative_pkr_mn[3] == actual[q.fiscal_year]
    fy17 = next(q for q in quarters if q.fiscal_year == 2017)
    assert fy17.timing_normalised(fy17.q4_share) == pytest.approx(actual[2017])
    with pytest.raises(ValueError):
        fy17.timing_normalised(1.0)

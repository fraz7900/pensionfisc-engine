import pytest

from pensionfisc import dc

ZERO = {f: 0.0 for f in dc.SUB_FUNDS}


def test_zero_returns_and_flat_pay_give_the_sum_of_contributions():
    out = dc.project(dc.FEDERAL, ZERO, entry_age=25, retirement_age=60, real_pay_growth=0.0)
    assert out.balance_at_retirement == pytest.approx(0.22 * 35)
    assert out.lump_sum == pytest.approx(0.25 * 0.22 * 35)
    assert out.annual_income == pytest.approx(0.75 * 0.22 * 35 / 20)


def test_default_allocations_follow_the_schedules():
    assert dc.federal_default(35, 10) == dc.MONEY_MARKET_ONLY
    assert dc.kp_default(35, 1) == dc.MONEY_MARKET_ONLY               # first 3 years
    assert dc.kp_default(30, 5)["equity_index"] == 0.30
    assert dc.kp_default(45, 10)["money_market"] == 0.60
    assert dc.kp_default(59, 30)["money_market"] == 0.80
    for age in (25, 35, 45, 55):
        assert sum(dc.kp_default(age, 10).values()) == pytest.approx(1.0)


def test_kp_default_stays_within_kp_equity_caps():
    caps = {30: 0.50, 40: 0.40, 50: 0.30, 60: 0.20}      # Second Schedule (total high-risk)
    for age, cap in caps.items():
        w = dc.kp_default(age, 10)
        assert w["equity_index"] + w["equity_active"] <= cap


def test_higher_equity_return_helps_only_the_scheme_that_holds_equity():
    returns = {"equity_index": 0.05, "equity_active": 0.05, "debt": 0.015, "money_market": 0.005}
    fed, kp = dc.project(dc.FEDERAL, returns), dc.project(dc.KP, returns)
    assert kp.balance_at_retirement > fed.balance_at_retirement


def test_guards():
    with pytest.raises(ValueError):
        dc.project(dc.FEDERAL, {"money_market": 0.0})
    with pytest.raises(ValueError):
        dc.project(dc.FEDERAL, ZERO, entry_age=60, retirement_age=60)

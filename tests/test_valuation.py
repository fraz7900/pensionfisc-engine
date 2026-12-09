"""V0 identities for demography and valuation, and data checks for the KP 2020 case."""
import pytest

from pensionfisc import demography as dm
from pensionfisc import kp
from pensionfisc import valuation as v
from pensionfisc.datasets import _rows

IMMORTAL = dm.LifeTable("x", tuple([0.0] * dm.MAX_AGE + [1.0]))
DEAD = dm.LifeTable("x", tuple([1.0] * (dm.MAX_AGE + 1)))


def test_life_expectancy_identity_and_wpp_reproduction():
    assert IMMORTAL.life_expectancy(60) == pytest.approx(40.5)
    assert dm.load_life_table("male").life_expectancy(60) == pytest.approx(14.6594, abs=0.01)    # WPP's own e60
    assert dm.load_life_table("female").life_expectancy(60) == pytest.approx(17.5419, abs=0.01)


def test_scaling_and_calibration():
    male = dm.load_life_table("male")
    s = dm.scaled(male, 50.0, 60)
    assert s.qx[59] == male.qx[59] and s.qx[70] == 1.0 and s.qx[-1] == 1.0
    factor = dm.calibrate_to_life_expectancy(male, 60, 23.0)
    assert dm.scaled(male, factor, 60).life_expectancy(60) == pytest.approx(23.0, abs=1e-3)
    with pytest.raises(ValueError):
        dm.calibrate_to_life_expectancy(male, 60, 80.0)
    with pytest.raises(ValueError):
        dm.scaled(male, 0.0)
    with pytest.raises(ValueError):
        dm.load_life_table("other")


def test_annuity_identities():
    # no mortality before 100 and discount = increase: each payment is worth (1+i)^-0.5
    assert v.annuity(IMMORTAL, 90, 0.05, 0.05) == pytest.approx(10.5 / 1.05 ** 0.5)
    assert v.annuity(DEAD, 60, 0.10, 0.08) == pytest.approx(0.5 / 1.10 ** 0.5)   # half of the first year
    # same-age couple dying together at 100: the spouse never outlives the member
    assert v.reversionary_annuity(IMMORTAL, 60, IMMORTAL, 60, 0.1, 0.08) == pytest.approx(0.0)
    # a younger spouse outlives the member by 3 years
    assert v.reversionary_annuity(IMMORTAL, 60, IMMORTAL, 57, 0.1, 0.08) > 0.0


def test_restoration_only_within_the_restoration_period():
    male = dm.load_life_table("male")
    assert v.restoration_value(male, 75, 0.1, 0.08, 0.35, 12, 15) == 0.0
    assert v.restoration_value(male, 62, 0.1, 0.08, 0.35, 12, 2) > 0.0
    assert v.restoration_value(male, 62, 0.1, 0.08, 0.0, 12, 2) == 0.0


def test_pensioner_liability_scales_with_pension_and_rejects_empty_weights():
    groups = [v.AgeGroup(70, 1.0)]
    one = v.pensioner_liability(1.0, groups, IMMORTAL, 0.05, 0.05)
    assert v.pensioner_liability(2.0, groups, IMMORTAL, 0.05, 0.05) == pytest.approx(2 * one)
    with pytest.raises(ValueError):
        v.pensioner_liability(1.0, [v.AgeGroup(70, 0.0)], IMMORTAL, 0.05, 0.05)


def test_normal_cost_components_and_monotonicity():
    male, female = dm.load_life_table("male"), dm.load_life_table("female")
    base = v.entry_age_normal_cost(male, female, v.NewEntrantBasis())
    assert sum(base.components.values()) == pytest.approx(base.pv_benefits)
    richer = v.entry_age_normal_cost(male, female, v.NewEntrantBasis(retained_uplift=1.0))
    assert richer.rate > base.rate
    with pytest.raises(ValueError):
        v.entry_age_normal_cost(male, female, v.NewEntrantBasis(entry_age=60, retirement_age=60))


def test_kp_census_reproduces_published_totals():
    rows = _rows("pakistan", "kp2020_actives_by_bps.csv")
    bill = sum(int(r["count"]) * int(r["average_monthly_pensionable_pay"]) for r in rows)
    assert bill / 1e9 == pytest.approx(11.831, abs=0.0005)
    s = kp.summary()
    assert s["liability_retirees_pkr_bn"] + s["liability_family_pensioners_pkr_bn"] + s[
        "liability_actives_retirement_pkr_bn"] + s["liability_actives_family_pkr_bn"] + s[
        "liability_actives_invalid_pkr_bn"] == pytest.approx(s["liability_total_pkr_bn"], abs=0.002)  # source rounding: 3,023.469 vs 3,023.468
    male, female = kp.valuation_tables(s)
    assert (male.life_expectancy(60), female.life_expectancy(60)) == (pytest.approx(23.0, abs=1e-3),
                                                                      pytest.approx(26.0, abs=1e-3))
    assert len(kp.pensioner_age_groups()) == 11

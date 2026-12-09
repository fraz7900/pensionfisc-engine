"""Active members (Phase 2): census reconstruction and PUC liability identities."""
import pytest

from pensionfisc import actives, demography as dm, kp, valuation as v

IMMORTAL = dm.LifeTable("x", tuple([0.0] * dm.MAX_AGE + [1.0]))
B = v.NewEntrantBasis()


def test_ipf_reproduces_both_marginals_and_respects_feasibility():
    ages, services = {20: 30.0, 40: 70.0}, {2: 50.0, 20: 50.0}
    joint = actives.ipf_joint(ages, services, lambda a, s: s <= a - actives.MIN_ENTRY_AGE)
    assert (20, 20) not in joint                                   # 20 years' service at age 20 is infeasible
    for a, n in ages.items():
        assert sum(x for k, x in joint.items() if k[0] == a) == pytest.approx(n)
    for s, n in services.items():
        assert sum(x for k, x in joint.items() if k[1] == s) == pytest.approx(n)
    with pytest.raises(ValueError):
        actives.ipf_joint({20: 10.0}, {2: 20.0}, lambda a, s: True)
    with pytest.raises(ValueError):
        actives.ipf_joint({20: 10.0}, {30: 10.0}, lambda a, s: s <= a - 18)


def test_census_cells_keep_the_pay_bill():
    joint = {(30, 5): 10.0, (50, 25): 30.0}
    for growth in (0.0, 0.025):
        cells = actives.census_cells(joint, 1000.0, growth)
        assert sum(c.count * c.annual_pay for c in cells) == pytest.approx(40_000.0)
    rising = actives.census_cells(joint, 1000.0, 0.025)
    assert rising[1].annual_pay > rising[0].annual_pay


def test_accrued_fraction_follows_the_benefit_formula():
    assert actives.accrued_fraction(10, 40, B, "straight") == pytest.approx(0.25)
    assert actives.accrued_fraction(10, 40, B, "formula") == pytest.approx(10 / 30)
    assert actives.accrued_fraction(35, 40, B, "formula") == pytest.approx(1.0)   # full benefit already earned
    assert actives.accrued_fraction(10, 20, B, "formula") == actives.accrued_fraction(10, 20, B, "straight")
    with pytest.raises(ValueError):
        actives.accrued_fraction(10, 20, B, "other")


def test_member_at_retirement_is_valued_at_the_full_benefit():
    cell = actives.Cell(age=60, service=30, count=1.0, annual_pay=1.0)
    expected = sum(v.retirement_benefits(IMMORTAL, IMMORTAL, B, 60, 30, 12.3719).values())
    assert actives.accrued_liability(cell, IMMORTAL, IMMORTAL, B) == pytest.approx(expected)
    assert actives.accrued_liability(actives.Cell(30, 0, 1.0, 1.0), IMMORTAL, IMMORTAL, B) == 0.0


def test_early_retirement_without_reduction_raises_the_liability():
    male, female = kp.valuation_tables()
    cell = actives.Cell(age=40, service=15, count=1.0, annual_pay=1.0)
    base = actives.accrued_liability(cell, male, female, B, 0.0)
    assert actives.accrued_liability(cell, male, female, B, 0.25) > base
    stayer = actives.Cell(age=50, service=26, count=1.0, annual_pay=1.0)          # past 25 years: retires at 60
    assert actives.accrued_liability(stayer, male, female, B, 0.25) == actives.accrued_liability(stayer, male,
                                                                                                  female, B, 0.0)
    with pytest.raises(ValueError):
        actives.accrued_liability(cell, male, female, B, 1.5)


def test_refactored_benefit_value_drives_the_normal_cost():
    male, female = kp.valuation_tables()
    nc = v.entry_age_normal_cost(male, female, B)
    per_final_pay = v.retirement_benefits(male, female, B, 60, 35)
    final_pay, years = (1 + B.pay_growth) ** 34, 35
    discount = (1 + B.discount) ** -years * male.survival(25, years)
    assert nc.pv_benefits == pytest.approx(sum(per_final_pay.values()) * final_pay * discount)

"""Cohort engine (Phase 1): awards, survival identities and run-off."""
from datetime import date

import pytest

from pensionfisc import cohort_engine as ce
from pensionfisc import datasets, demography as dm, indexation, retirees
from pensionfisc.scheme import load_scheme

PAK = load_scheme("pakistan", "federal_civil_db")
SCALES = retirees.load_pay_scales()
IMMORTAL = dm.LifeTable("x", tuple([0.0] * dm.MAX_AGE + [1.0]))
DEAD = dm.LifeTable("x", tuple([1.0] * (dm.MAX_AGE + 1)))
A = ce.EngineAssumptions()


def test_superannuation_award_is_70_percent_of_the_bps16_maximum():
    aw = ce.award(2016, ce.SUPERANNUATION, PAK, SCALES, A)
    bps16 = retirees.scale_in_force(date(2016, 1, 1), 16, SCALES)
    assert aw.gross == pytest.approx(0.70 * bps16.maximum)
    assert aw.net == pytest.approx(0.65 * aw.gross)
    assert aw.lump_sum == pytest.approx(aw.gross * 0.35 * 12 * retirees.commutation_factor(60))
    assert aw.restoration_years == 12


def test_voluntary_reduction_applies_only_from_september_2024():
    before, after = (ce.award(fy, ce.VOLUNTARY_25, PAK, SCALES, A) for fy in (2024, 2025))
    normal = ce.award(2025, ce.SUPERANNUATION, PAK, SCALES, A)
    bps16 = retirees.scale_in_force(date(2025, 1, 1), 16, SCALES)
    unreduced = 0.70 * 25 / 30 * (bps16.minimum + 25 * bps16.increment)
    assert before.gross == pytest.approx(unreduced)
    assert after.gross == pytest.approx(0.85 * unreduced)          # 3% x 5 years
    assert after.gross < normal.gross
    assert after.restoration_years == round(retirees.commutation_factor(56)) == 15


def test_survival_identities():
    assert ce._alive(IMMORTAL, 60, 5) == 1.0
    assert ce._widowed(IMMORTAL, IMMORTAL, 60, 3, 5) == 0.0
    assert ce._widowed(DEAD, IMMORTAL, 60, 3, 0) == pytest.approx(0.5)   # mid-year: member dead by year end
    assert ce._widowed(DEAD, IMMORTAL, 60, 3, 4) == pytest.approx(1.0)


def _inputs():
    increases, retained = datasets.load_pension_increases(), retirees.load_retained_increases()
    index = indexation.fiscal_year_average(indexation.pension_path(increases, PAK, date(2001, 6, 1),
                                                                   date(2026, 6, 30)))
    return increases, retained, index


def test_flows_respond_to_assumptions_in_the_expected_direction():
    increases, retained, index = _inputs()
    male, female = dm.load_life_table("male", 2024), dm.load_life_table("female", 2024)
    years = range(2016, 2027)

    def flows(**kw):
        return ce.cohort_flows(years, index, PAK, increases, retained, SCALES, male, female,
                               ce.EngineAssumptions(**kw))

    base = flows()
    assert all(v > 0 for v in base.values())
    assert flows(married_share=0.0)[2026] < base[2026]                      # no widows, less cash
    assert flows(include_lump_sums=False)[2026] < base[2026]
    assert flows(retirement_growth=0.02)[2026] > base[2026]
    with pytest.raises(ValueError):
        ce.EngineAssumptions(early_share=1.5)


def test_old_stock_is_one_in_the_base_year_and_runs_off_in_real_terms():
    _, _, index = _inputs()
    male, female = dm.load_life_table("male", 2024), dm.load_life_table("female", 2024)
    old = ce.old_stock(range(2016, 2027), index, PAK, male, female, A)
    assert old[2016] == pytest.approx(1.0)
    assert old[2026] / (index[2026] / index[2016]) < 1.0


def test_both_sexes_calibration_hits_the_target():
    male, female = dm.load_life_table("male", 2024), dm.load_life_table("female", 2024)
    factor = dm.calibrate_both_sexes_at_birth(male, female, 67.8)
    e0 = dm.combined_life_expectancy_at_birth(dm.scaled(male, factor), dm.scaled(female, factor))
    assert e0 == pytest.approx(67.8, abs=1e-3)
    assert 1.0 < factor < 1.05                              # 67.8 is close to WPP's own 2024 value
    with pytest.raises(ValueError):
        dm.load_life_table("male", 2019)
    with pytest.raises(ValueError):
        dm.calibrate_both_sexes_at_birth(male, female, 95.0)

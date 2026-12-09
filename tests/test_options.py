"""Retiree design-option costing (options.py): checked against db.py rules and basic monotonicity."""
from dataclasses import replace
from datetime import date

import pytest

from pensionfisc import db, options
from pensionfisc.retirees import commutation_factor
from pensionfisc.scheme import load_scheme

PAK = load_scheme("pakistan", "federal_civil_db")
BASE = options.RetireeOption()
PINNED_REVIEW_COST = 15.51e6        # reviewer's independent script, restoration on its own baseline, reviews counted from FY2025
PINNED_REVIEW_CHANGE = 0.1835


def test_averaging_follows_the_step_path_of_pay_scales():
    final = options.pay_before_retirement(options.RETIREMENT_DATE, 1)[-1]
    f24 = options.average_pay(options.RETIREMENT_DATE, 24) / final
    f36 = options.average_pay(options.RETIREMENT_DATE, 36) / final
    assert f24 == pytest.approx(0.8735, abs=0.002)    # the July 2026 scale revision sits inside the window
    assert f36 == pytest.approx(0.8594, abs=0.002)
    assert f36 < f24 < 1.0


def test_24_month_average_matches_the_rule_in_db():
    monthly = options.pay_before_retirement(options.RETIREMENT_DATE, 36)
    assert options.average_pay(options.RETIREMENT_DATE, 24) == pytest.approx(
        db.pensionable_base(monthly, options.RETIREMENT_DATE, PAK))


def test_award_follows_the_pension_formula_and_commutation_table():
    cost = options.evaluate(BASE)
    assert cost.gross_pension == pytest.approx(0.70 * cost.pensionable_pay)          # 30 years' service: 70%
    assert cost.net_pension == pytest.approx(cost.gross_pension * 0.65)
    assert cost.lump_sum == pytest.approx(cost.gross_pension * 0.35 * 12 * commutation_factor(60))


def test_pv_components_add_up():
    cost = options.evaluate(BASE)
    assert cost.pv_total == pytest.approx(cost.pv_lump_sum + cost.pv_pension + cost.pv_restoration)
    assert min(cost.pv_lump_sum, cost.pv_pension, cost.pv_restoration) > 0


def test_on_verified_rules_a_lower_commuted_share_costs_less():
    # The commuted portion is restored after 12 years; its present value is below the lump sum paid up front.
    low = options.evaluate(replace(BASE, commuted_share=0.25)).pv_total
    high = options.evaluate(BASE).pv_total
    assert 0.005 < 1 - low / high < 0.05


def test_the_commutation_result_depends_on_the_unverified_items():
    # Characterisation: retained increases and the medical allowance (rules for FY27+ retirees unverified)
    # are paid on the NET pension, so a lower commuted share raises the cost. The page must show both bases.
    with_items = replace(BASE, include_unverified_items=True)
    low = options.evaluate(replace(with_items, commuted_share=0.25)).pv_total
    high = options.evaluate(with_items).pv_total
    assert low > high


def test_unverified_items_add_cost():
    assert options.evaluate(replace(BASE, include_unverified_items=True)).pv_total > options.evaluate(BASE).pv_total


def test_longer_averaging_window_lowers_the_pension():
    assert options.evaluate(replace(BASE, averaging_months=36)).pv_total < options.evaluate(BASE).pv_total


def test_scenario_rule_is_cheaper_than_the_two_year_rule_when_cpi_is_flat():
    scenario = replace(BASE, indexation_rule="scenario_80pct_three_year")
    assert options.evaluate(scenario).pv_total < options.evaluate(BASE).pv_total


def test_compounding_costs_more_than_the_baseline_method():
    assert options.evaluate(replace(BASE, compounding=True)).pv_total > options.evaluate(BASE).pv_total


def test_discounting_and_inflation_directions():
    assert options.evaluate(replace(BASE, discount_rate=0.12)).pv_total < options.evaluate(BASE).pv_total
    assert options.evaluate(replace(BASE, long_run_cpi_pct=9.0)).pv_total > options.evaluate(BASE).pv_total


def test_pv_is_in_a_plausible_range_for_one_retiree():
    assert 5e6 < options.evaluate(BASE).pv_total < 30e6     # rupees, one BPS-16-maximum retiree


def test_inputs_are_validated():
    with pytest.raises(ValueError):
        options.evaluate(replace(BASE, commuted_share=0.6))
    with pytest.raises(ValueError):
        options.evaluate(replace(BASE, averaging_months=0))
    with pytest.raises(ValueError):
        options.evaluate(replace(BASE, indexation_rule="nonsense"))


def test_grid_covers_every_combination_once():
    grid = options.option_grid()
    keys = {(r["commuted_share"], r["averaging_months"], r["indexation_rule"], r["long_run_cpi_pct"],
             r["increase_method"], r["discount_rate"]) for r in grid}
    assert len(keys) == len(grid) == 2 * 2 * 2 * 3 * 3 * 3
    assert {r["increase_method"] for r in grid} == {"baseline", "baseline_review", "compounding"}
    assert all(set(r) >= {"pv_total", "pv_total_with_unverified_items", "gross_pension", "lump_sum"} for r in grid)


def test_the_retained_increases_named_by_the_2026_om_are_in_the_headline_cost(monkeypatch):
    with_named = options.evaluate(BASE)
    monkeypatch.setattr(options, "VERIFIED_RETAINED_EFFECTIVE", ())
    without = options.evaluate(BASE)
    assert with_named.pv_total / without.pv_total - 1 == pytest.approx(0.1146, abs=0.005)   # 2022, 2025 and 2026 increases
    assert without.pv_unverified_extra > with_named.pv_unverified_extra
    assert with_named.pv_total + with_named.pv_unverified_extra == pytest.approx(
        without.pv_total + without.pv_unverified_extra)          # moving an item between buckets leaves the sum unchanged


def test_the_july_2026_increase_is_verified_for_retirees_from_that_date(monkeypatch):
    assert date(2026, 7, 1) in options.VERIFIED_RETAINED_EFFECTIVE   # O.M. 4(1)/REG.6/2026 para 2
    now = options.evaluate(BASE).pv_total
    monkeypatch.setattr(options, "VERIFIED_RETAINED_EFFECTIVE", (date(2022, 7, 1), date(2025, 7, 1)))
    assert now / options.evaluate(BASE).pv_total - 1 == pytest.approx(0.025, abs=0.003)   # the 2026 7% adds about 2.5%


def test_default_option_headline_values_are_pinned():
    # Independently re-derived from the CSV inputs (outside options.py) in the 8 Dec 2026 audit; see AUDIT.md.
    cost = options.evaluate(BASE)
    assert cost.pv_lump_sum == pytest.approx(3.664e6, rel=2e-3)
    assert cost.pv_total == pytest.approx(13.10e6, rel=3e-3)
    assert cost.pv_unverified_extra == pytest.approx(3.72e6, rel=5e-3)


def test_july_increases_are_averaged_into_a_calendar_year_of_pension():
    assert options._year_levels([1.0, 1.1, 1.3] + [1.3] * (options.HORIZON_YEARS - 2))[:2] == pytest.approx([1.05, 1.2])


def test_rates_cover_the_blend_horizon():
    assert len(options._increase_rates(BASE)) == options.HORIZON_YEARS


def test_a_three_yearly_baseline_review_sits_between_the_baseline_method_and_compounding():
    review = options.evaluate(replace(BASE, review_years=3)).pv_total
    assert options.evaluate(BASE).pv_total < review < options.evaluate(replace(BASE, compounding=True)).pv_total


def test_review_reset_is_hand_computed_and_first_follows_the_fy2028_increase():
    # Reviews count from the baseline date (FY2025): for 3 years the first reset follows the FY2028 increase (k = 1 for a
    # FY2027 retiree), the next the FY2031 increase (k = 4). Rate 10% a year, no carried amounts:
    # k=1: 1.1 (reset baseline 1.1); k=2: 1.1 + 0.11 = 1.21; k=3: 1.32; k=4: 1.43 (reset); k=5: 1.43 + 0.143 = 1.573
    assert options._index_levels([0.1] * 5, False, 3) == pytest.approx([1.0, 1.1, 1.21, 1.32, 1.43, 1.573])
    # carried retained amounts join the baseline at a reset: baseline = 1.1 + 0.29 = 1.39, so k=2 adds 0.139
    assert options._index_levels([0.1] * 3, False, 3, 0.29) == pytest.approx([1.0, 1.1, 1.239, 1.378])
    assert options._index_levels([0.1] * 3, False, None) == pytest.approx([1.0, 1.1, 1.2, 1.3])


def test_default_option_with_a_three_yearly_review_is_pinned():
    # Independently derived (8 Dec 2026 review): Rs15.51m, +18.35% on the baseline-method headline.
    cost = options.evaluate(replace(BASE, review_years=3)).pv_total
    assert cost == pytest.approx(PINNED_REVIEW_COST, rel=2e-3)
    assert cost / options.evaluate(BASE).pv_total - 1 == pytest.approx(PINNED_REVIEW_CHANGE, abs=0.003)


def test_review_cannot_be_combined_with_compounding_or_be_zero():
    with pytest.raises(ValueError):
        options.evaluate(replace(BASE, review_years=3, compounding=True))
    with pytest.raises(ValueError):
        options.evaluate(replace(BASE, review_years=0))


def test_under_a_review_the_unverified_amounts_are_folded_in_and_the_total_with_all_items_is_consistent():
    review = options.evaluate(replace(BASE, review_years=3))
    assert review.pv_unverified_extra == pytest.approx(5.32e6, rel=3e-3)      # was 3.72m before folding into the baseline
    assert review.pv_unverified_extra > options.evaluate(BASE).pv_unverified_extra
    assert review.pv_total + review.pv_unverified_extra == pytest.approx(20.83e6, rel=3e-3)


def test_restoration_keeps_its_own_baseline_and_gets_no_retained_amounts():
    # The restored portion never carried the retained increases, so a review must not raise it on that account.
    review = options.evaluate(replace(BASE, review_years=3)).pv_restoration
    assert review == pytest.approx(1.566e6, rel=3e-3)
    assert review < 1.12 * options.evaluate(replace(BASE, compounding=True)).pv_restoration

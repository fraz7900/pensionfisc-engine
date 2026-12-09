"""Financing projection (projection.py): aggregate pension bill vs net federal revenue and GDP, public data only."""
from dataclasses import replace

import pytest

from pensionfisc import projection

BASE = projection.ProjectionScenario()


def _row(rows, fy):
    return next(r for r in rows if r.fiscal_year == fy)


def test_stock_growth_calibration_matches_the_audit_decomposition():
    # AUDIT CP3: the bill grew x2.24 over FY20-FY26 while indexation explains x1.83 of it.
    assert projection.calibrate_stock_growth(2020, 2026) == pytest.approx(0.0343, abs=0.001)
    assert projection.calibrate_stock_growth(2021, 2026) == pytest.approx(0.0447, abs=0.002)


def test_jump_off_is_the_fy27_budget_in_brief():
    rows = projection.project(BASE)
    first = rows[0]
    assert first.fiscal_year == 2027
    assert first.db_bill_pkr_bn == 1169.0
    assert 100 * first.db_bill_pkr_bn / projection.NET_REVENUE_FY27_PKR_BN == pytest.approx(9.95, abs=0.01)
    assert first.pct_of_net_revenue == pytest.approx(100 * first.total_pkr_bn / 11751.0)
    assert rows[-1].fiscal_year == projection.LAST_FY


def test_baseline_method_increase_is_a_share_of_the_fixed_baseline():
    # Headline increases of 7% in FY26 and FY27 leave the pension drawn at 1.14 x the baseline.
    assert projection.baseline_level_fy27() == pytest.approx(1.14)
    rate = projection.effective_rates(BASE)[2028]
    compounding = projection.effective_rates(replace(BASE, compounding=True))[2028]
    assert rate == pytest.approx(compounding / 1.14)


def test_revenue_and_gdp_grow_with_nominal_gdp_and_ratio_is_constant():
    rows = projection.project(BASE)
    ratio = [r.net_revenue_pkr_bn / r.gdp_pkr_bn for r in rows]
    assert max(ratio) - min(ratio) < 1e-9
    assert rows[1].gdp_pkr_bn / rows[0].gdp_pkr_bn == pytest.approx(1.043 * 1.07)   # WEO real growth FY28 x scenario CPI


def test_directions():
    end = lambda s: projection.project(s)[-1].pct_of_net_revenue   # noqa: E731
    assert end(replace(BASE, stock_growth=0.05)) > end(BASE) > end(replace(BASE, stock_growth=0.02))
    assert end(replace(BASE, compounding=True)) > end(BASE)
    assert projection.project(replace(BASE, long_run_cpi_pct=9.0))[-1].total_pkr_bn > projection.project(BASE)[-1].total_pkr_bn


def test_default_scenario_headline_values_are_pinned():
    # Independently re-derived from the CSV inputs in the 8 Dec 2026 audit; these are the figures the page quotes.
    rows = projection.project(BASE)
    assert [round(_row(rows, fy).pct_of_net_revenue, 2) for fy in (2027, 2037, 2047)] == pytest.approx([9.96, 7.49, 4.81], abs=0.02)
    assert _row(rows, 2027).total_pkr_bn == pytest.approx(1170.7, abs=0.1)         # 1,169 budget + 1.7 employer DC contribution
    assert projection.real_value_index(BASE)[2047] == pytest.approx(0.5758, abs=0.002)


def test_a_higher_stock_growth_than_real_gdp_growth_does_not_by_itself_raise_the_share():
    # With non-compounding increases pensions lose real value, so the share can fall even at 5% stock growth.
    rows = projection.project(replace(BASE, stock_growth=0.05))
    assert rows[-1].pct_of_net_revenue < rows[0].pct_of_net_revenue


def test_dc_contributions_are_uprated_with_cpi_and_added_to_the_total():
    rows = projection.project(BASE)
    r27, r28 = _row(rows, 2027), _row(rows, 2028)
    assert r27.dc_pkr_bn == pytest.approx(1.698, abs=0.01)                      # CP12 central, at today's pay scales
    assert r28.dc_pkr_bn > r27.dc_pkr_bn * 1.07 * 0.99                            # more members and CPI uprating
    assert r28.total_pkr_bn == pytest.approx(r28.db_bill_pkr_bn + r28.dc_pkr_bn)


def test_real_value_of_an_existing_pension_erodes_without_compounding():
    baseline = projection.real_value_index(BASE)
    compounding = projection.real_value_index(replace(BASE, compounding=True))
    assert baseline[2027] == compounding[2027] == 1.0
    assert compounding[projection.LAST_FY] == pytest.approx(1.0, abs=0.03)    # the rule tracks CPI
    assert baseline[projection.LAST_FY] < 0.7
    assert all(baseline[fy + 1] < baseline[fy] for fy in range(2028, projection.LAST_FY))


def test_inputs_are_validated():
    with pytest.raises(ValueError):
        projection.project(replace(BASE, stock_growth=-0.5))
    with pytest.raises(ValueError):
        projection.project(replace(BASE, indexation_rule="nonsense"))


def test_grid_has_every_combination():
    grid = projection.projection_grid()
    keys = {(s["indexation_rule"], s["long_run_cpi_pct"], s["increase_method"], s["stock_growth"]) for s in grid}
    assert len(keys) == len(grid) == 2 * 3 * 3 * 3
    assert all(len(s["series"]) == projection.LAST_FY - projection.FIRST_FY + 1 for s in grid)
    assert all("real_value_index" in s["series"][0] for s in grid)


def test_a_three_yearly_baseline_review_raises_the_end_share_and_the_real_value():
    # Independently derived (8 Dec 2026 review): reviews counted from FY2025, so the first reset follows the FY2028 increase;
    # FY47 7.65% (vs 4.81%), real-value index 0.921 (vs 0.576).
    review = replace(BASE, review_years=3)
    rows, plain = projection.project(review), projection.project(BASE)
    assert _row(rows, 2047).pct_of_net_revenue == pytest.approx(7.65, abs=0.02)
    assert projection.real_value_index(review)[2047] == pytest.approx(0.921, abs=0.003)
    assert projection.real_value_index(review)[2047] > projection.real_value_index(BASE)[2047]
    # the paths agree until the first reset takes effect: FY27 and FY28 are identical, FY29 is the first that differs
    assert [_row(rows, fy).pct_of_net_revenue for fy in (2027, 2028)] == pytest.approx(
        [_row(plain, fy).pct_of_net_revenue for fy in (2027, 2028)], rel=1e-12)
    assert _row(rows, 2029).pct_of_net_revenue > _row(plain, 2029).pct_of_net_revenue


def test_the_first_review_year_is_the_same_in_both_models():
    from pensionfisc import increase_method as im, options
    assert [fy for fy in range(2026, 2050) if im.review_follows(fy, 3)] == [2028, 2031, 2034, 2037, 2040, 2043, 2046, 2049]
    # options.py counts increase k as FY2027 + k, projection.py by fiscal year: both ask the same question
    first_k = next(k for k in range(1, 20) if im.review_follows(options.RETIREMENT_FY + k, 3))
    assert options.RETIREMENT_FY + first_k == 2028
    # effective rate in FY29 under review = headline x (baseline reset to the level after FY28) / level
    rates, headline = projection.effective_rates(replace(BASE, review_years=3)), projection.increase_rates(BASE)
    level = projection.baseline_level_fy27() + headline[2028]
    assert rates[2029] == pytest.approx(headline[2029] * level / level)       # baseline equals the level at the reset
    assert rates[2028] == pytest.approx(headline[2028] / projection.baseline_level_fy27())


def test_review_validation():
    with pytest.raises(ValueError):
        projection.project(replace(BASE, review_years=3, compounding=True))
    with pytest.raises(ValueError):
        projection.real_value_index(replace(BASE, review_years=0))

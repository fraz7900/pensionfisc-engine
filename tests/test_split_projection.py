"""Split military / civil financing view (split_projection.py), public data only."""
from dataclasses import replace

import pytest

from pensionfisc import projection, split_projection as sp

BASE = projection.ProjectionScenario()


def test_equal_growth_reproduces_the_single_path_in_every_year():
    single = projection.project(BASE)
    split = sp.with_common_growth(BASE.stock_growth)
    for a, b in zip(single, split):
        assert b.fiscal_year == a.fiscal_year
        assert b.total_pkr_bn == pytest.approx(a.total_pkr_bn, rel=1e-12)
        assert b.pct_of_net_revenue == pytest.approx(a.pct_of_net_revenue, rel=1e-12)


def test_jump_off_splits_the_budget_line_by_the_published_military_and_civil_lines():
    military, civil = sp.jump_off_split_pkr_bn()
    assert military + civil == pytest.approx(1169.0)
    assert military / (military + civil) == pytest.approx(822.0 / (822.0 + 272.5))   # Budget in Brief 2026-27


def test_share_uses_the_revised_estimate_when_there_is_one():
    assert sp.military_share_of_db(2024) == pytest.approx(583.0 / (583.0 + 228.0))   # revised, not the 563/228 budget


def test_missing_year_is_an_error_not_a_guess():
    with pytest.raises(ValueError):
        sp.military_share_of_db(2018)


def test_calibrated_growth_matches_a_hand_computation_from_the_csv_values():
    # Actual outturn (fiscal_operations): FY20 447,314; FY26 provisional 1,001,603 (Rs mn).
    # Budget in Brief shares: FY20 revised military 354,939 / civil 108,480; FY26 military 742,000 / civil 243,000.
    index_ratio = sp._component_index(2026)[2026] / sp._component_index(2026)[2020]
    mil = ((1001603 * 742 / 985) / (447314 * 354939 / 463419) / index_ratio) ** (1 / 6) - 1
    civ = ((1001603 * 243 / 985) / (447314 * 108480 / 463419) / index_ratio) ** (1 / 6) - 1
    assert sp.calibrate_growth() == pytest.approx((mil, civ), abs=1e-12)
    assert (mil, civ) == pytest.approx((0.0314, 0.0434), abs=0.0005)         # the values the notes quote
    assert projection.calibrate_stock_growth(2020, 2026) == pytest.approx(0.0343, abs=0.0005)


def test_a_slower_military_stock_lowers_the_end_share_and_a_faster_one_raises_it():
    end = lambda m: sp.project_split(sp.SplitScenario(BASE, military_growth=m, civil_growth=0.035))[-1].pct_of_net_revenue  # noqa: E731
    assert end(0.0) < end(0.035) < end(0.05)


def test_military_share_of_db_moves_with_relative_growth():
    rows = sp.project_split(sp.SplitScenario(BASE, military_growth=0.02, civil_growth=0.05))
    assert rows[-1].military_share_of_db < rows[0].military_share_of_db


def test_dc_contributions_are_added_once_and_only_to_civil():
    rows = sp.project_split()
    assert rows[0].dc_pkr_bn == pytest.approx(projection.project(BASE)[0].dc_pkr_bn)
    assert rows[0].total_pkr_bn == pytest.approx(1169.0 + rows[0].dc_pkr_bn)


@pytest.mark.parametrize("field", ["military_growth", "civil_growth"])
def test_component_growth_is_validated(field):
    with pytest.raises(ValueError):
        sp.project_split(sp.SplitScenario(BASE, **{field: 0.9}))
    with pytest.raises(ValueError):
        sp.project_split(sp.SplitScenario(BASE, **{field: -0.9}))


def test_the_base_stock_growth_field_does_not_change_the_split_path():
    a = sp.project_split(sp.SplitScenario(BASE, 0.03, 0.04))
    b = sp.project_split(sp.SplitScenario(replace(BASE, stock_growth=0.05), 0.03, 0.04))
    assert [r.total_pkr_bn for r in a] == [r.total_pkr_bn for r in b]


def test_indexation_choices_still_apply_to_both_parts():
    a = sp.project_split(sp.SplitScenario(replace(BASE, long_run_cpi_pct=9.0), 0.03, 0.04))
    b = sp.project_split(sp.SplitScenario(BASE, 0.03, 0.04))
    assert a[-1].military_pkr_bn > b[-1].military_pkr_bn and a[-1].civil_db_pkr_bn > b[-1].civil_db_pkr_bn

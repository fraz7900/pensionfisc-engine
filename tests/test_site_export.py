"""Site-export panels: values must reproduce the audited checkpoints (AUDIT.md CP2 and CP12)."""
import json

import pytest

from pensionfisc import site_export


def test_indexation_panel_reproduces_cp2_gaps():
    panel = site_export.indexation_panel()
    by_fy = {row["fiscal_year"]: row for row in panel["years"]}
    expected_gap = {2023: 4.48, 2024: -3.17, 2025: -11.30, 2026: -6.95, 2027: 1.23}
    for fy, gap in expected_gap.items():
        assert by_fy[fy]["gap_pp"] == pytest.approx(gap, abs=0.01)
    assert by_fy[2023]["granted_pct"] == 15.0   # O.M. dated 01.07.2022
    assert by_fy[2024]["granted_pct"] == 17.5
    assert by_fy[2024]["rule_pct"] == pytest.approx(by_fy[2024]["granted_pct"] - by_fy[2024]["gap_pp"])


def test_indexation_panel_scenario_rule_is_labelled_and_needs_three_prior_years():
    panel = site_export.indexation_panel()
    assert "scenario" in panel["scenario_rule_label"].lower()
    rows = [r for r in panel["years"] if r["scenario_rule_pct"] is not None]
    assert [r["fiscal_year"] for r in rows] == [2024, 2025, 2026, 2027]   # needs three prior CPI years
    for row in rows:
        assert row["scenario_rule_pct"] == pytest.approx(
            panel["scenario_share"] * row["three_year_average_cpi_pct"], abs=1e-9)


def test_real_value_path_is_rebased_and_matches_cp2():
    panel = site_export.indexation_panel()
    path = {(r["year"], r["month"]): r["real_index"] for r in panel["real_value_path"]}
    assert path[(2022, 6)] == pytest.approx(100.0)
    assert path[(2026, 7)] / 100 - 1 == pytest.approx(-0.047, abs=0.001)   # CP2: -4.7%
    assert max(path) >= (2026, 9)                                          # CPI published to Sep 2026


def test_transition_panel_reproduces_cp12_central_case():
    panel = site_export.transition_panel()
    central = {row["fiscal_year"]: row for row in panel["scenarios"]["central"]}
    assert central[2027]["employer_contribution_pkr_bn"] == pytest.approx(1.70, abs=0.02)
    assert 100 * central[2057]["contribution_share_of_pay_bill"] == pytest.approx(11.88, abs=0.05)
    assert central[2027]["pct_of_fy27_civil_db_budget"] == pytest.approx(0.6, abs=0.05)
    assert set(panel["scenarios"]) >= {"central", "career_years=28", "career_years=38"}


def test_panels_serialise_to_json():
    json.dumps(site_export.indexation_panel())
    json.dumps(site_export.transition_panel())


def test_options_panel_describes_the_retiree_and_contains_the_default_option():
    panel = site_export.options_panel()
    assert len(panel["grid"]) == 216
    d = panel["defaults"]
    match = [r for r in panel["grid"] if all(r[k] == v for k, v in d.items())]
    assert len(match) == 1
    assert panel["retiree"]["retirement_date"] == "2027-01-01"
    assert panel["retiree"]["service_years"] == 30
    assert "unverified" in panel["unverified_items_note"]


def test_financing_panel_carries_calibration_and_jump_off():
    panel = site_export.financing_panel()
    cal = {(c["start_fy"], c["end_fy"]): c["stock_growth"] for c in panel["stock_growth_calibration"]}
    assert cal[(2020, 2026)] == pytest.approx(0.0343, abs=0.001)
    assert panel["jump_off"]["fiscal_year"] == 2027
    assert panel["jump_off"]["pension_bill_pkr_bn"] == 1169.0
    assert panel["jump_off"]["net_revenue_pkr_bn"] == 11751.0
    assert len(panel["grid"]) == 54
    d = panel["defaults"]
    assert len([s for s in panel["grid"] if all(s[k] == v for k, v in d.items())]) == 1


def test_baseline_example_is_the_fy27_increase_as_a_share_of_the_pension_drawn():
    example = site_export.indexation_panel()["baseline_example"]
    assert example["fiscal_year"] == 2027
    assert example["headline_pct"] == 7.0
    assert example["share_of_pension_drawn_pct"] == pytest.approx(6.54, abs=0.01)    # AUDIT CP1: "6.5% of the pension"


def test_options_retiree_carries_the_rules_the_page_quotes():
    retiree = site_export.options_panel()["retiree"]
    assert retiree["replacement_rate"] == pytest.approx(0.70)
    assert retiree["commutation_factor"] == pytest.approx(12.3719)
    assert retiree["restoration_years"] == 12


def test_unused_columns_are_not_exported():
    assert "pay_bill_pkr_bn" not in site_export.transition_panel()["scenarios"]["central"][0]
    assert "db_bill_pkr_bn" not in site_export.financing_panel()["grid"][0]["series"][0]

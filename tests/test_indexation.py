from datetime import date

import pytest

from pensionfisc import indexation as ix
from pensionfisc.datasets import PensionIncrease, cpi_fiscal_year_inflation, load_pension_increases
from pensionfisc.scheme import load_scheme

PAK = load_scheme("pakistan", "federal_civil_db")


def inc(d, pct):
    return PensionIncrease(d, pct, "", "", "")


def level_after(increases, end, share=1.0, start=date(2020, 6, 1)):
    path = ix.pension_path(increases, PAK, start, end, share)
    return path[(end.year, end.month)]


def test_compound_increases_multiply():
    assert level_after([inc(date(2021, 7, 1), 10), inc(date(2022, 7, 1), 10)], date(2023, 1, 1)) == \
        pytest.approx(1.21)


def test_july_2022_increase_replaces_april_2022():  # O.M. F.4(1)-Reg.6/2022-486
    path = ix.pension_path([inc(date(2022, 4, 1), 10), inc(date(2022, 7, 1), 15)], PAK,
                           date(2022, 1, 1), date(2022, 12, 1))
    assert path[(2022, 5)] == pytest.approx(1.10)
    assert path[(2022, 8)] == pytest.approx(1.15)


def test_baseline_method_is_additive_from_2025():  # O.M. 9(3)R-6/2024-403; O.M. 4(1)REG.6/2025
    assert level_after([inc(date(2025, 7, 1), 7), inc(date(2026, 7, 1), 7)], date(2026, 8, 1)) == \
        pytest.approx(1.14)


def test_indexable_share_scales_each_increase():
    assert level_after([inc(date(2021, 7, 1), 10)], date(2021, 8, 1), share=0.8) == pytest.approx(1.08)
    with pytest.raises(ValueError):
        ix.pension_path([], PAK, date(2021, 1, 1), date(2021, 2, 1), indexable_share=0)


def test_fiscal_year_average_needs_twelve_months():
    path = {(2023, m): 1.0 for m in range(7, 13)} | {(2024, m): 2.0 for m in range(1, 7)} | {(2024, 7): 9.0}
    assert ix.fiscal_year_average(path) == {2024: 1.5}


def test_imf_two_year_rule_gaps_match_audit_r4():
    gaps = {g.fiscal_year: g.gap_pp for g in ix.rule_gaps(load_pension_increases(), cpi_fiscal_year_inflation(), 2)}
    expected = {2023: 4.47, 2024: -3.17, 2025: -11.30, 2026: -6.95, 2027: 1.23}
    for fy, gap in expected.items():
        assert gaps[fy] == pytest.approx(gap, abs=0.02)


def test_rule_needs_complete_cpi_history():
    with pytest.raises(KeyError):
        ix.cpi_average_rule({2024: 5.0}, 2025, 2)


def test_path_starting_between_replaced_and_replacing_increase_is_refused():
    # Regression: a June 2022 start silently dropped the April 2022 10% (audit CP2, 25 Oct 2026).
    with pytest.raises(ValueError):
        ix.pension_path(load_pension_increases(), PAK, date(2022, 6, 1), date(2023, 1, 1))

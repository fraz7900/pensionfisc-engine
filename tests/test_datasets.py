import pytest

from pensionfisc import datasets

# PBS Monthly Review Table 1.1, average July-June National CPI % change (June 2023, 2024 and 2026 reviews)
PBS_PUBLISHED = {2021: 8.90, 2022: 12.15, 2023: 29.18, 2024: 23.41, 2025: 4.49, 2026: 7.05}


def test_cpi_fiscal_year_inflation_reproduces_pbs_exactly():
    computed = datasets.cpi_fiscal_year_inflation()
    for fy, pbs in PBS_PUBLISHED.items():
        assert computed[fy] == pytest.approx(pbs, abs=0.005)


def test_cpi_months_are_complete_from_july_2019():
    months = datasets.load_cpi_monthly()
    assert (months[0].year, months[0].month) == (2019, 7)
    assert len(months) == (2026 - 2019) * 12 + 3  # to September 2026


def test_increases_include_the_year_without_one():
    by_date = {i.effective.isoformat(): i.percent for i in datasets.load_pension_increases()}
    assert by_date["2020-07-01"] == 0
    assert by_date["2023-07-01"] == 17.5


def test_actual_expenditure_uses_fiscal_operations():
    actual = datasets.actual_expenditure()
    assert actual[2024] == 807_841
    assert actual[2026] == 1_001_603
    assert 2015 not in actual  # FY2014-15 not acquired


def test_fiscal_year_naming():
    assert datasets.fiscal_year_of(2025, 7) == 2026
    assert datasets.fiscal_year_of(2026, 6) == 2026

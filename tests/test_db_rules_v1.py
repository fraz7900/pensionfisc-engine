"""V1 rule replication: hand-worked examples, each tied to the O.M. or source in the scheme file."""
from datetime import date

import pytest

from pensionfisc import db
from pensionfisc.scheme import load_scheme

PAK = load_scheme("pakistan", "federal_civil_db")
PRE_2025 = date(2024, 6, 30)
POST_2025 = date(2025, 6, 30)


def test_final_pay_base_before_2025():
    assert db.pensionable_base([90_000] * 11 + [100_000], PRE_2025, PAK) == 100_000


def test_24_month_average_from_2025():  # O.M. 9(3)R-6/2024-401
    assert db.pensionable_base([90_000] * 12 + [100_000] * 12, POST_2025, PAK) == 95_000


def test_too_short_or_negative_pay_history_rejected():
    with pytest.raises(ValueError):
        db.pensionable_base([100_000] * 23, POST_2025, PAK)
    with pytest.raises(ValueError):
        db.pensionable_base([-1.0], PRE_2025, PAK)


@pytest.mark.parametrize("service, expected", [(30, 70_000), (35, 70_000), (20, 70_000 * 20 / 30), (9.99, 0.0)])
def test_gross_pension_70pct_over_30_years(service, expected):
    assert db.gross_pension(100_000, service, PRE_2025, PAK) == pytest.approx(expected)


@pytest.mark.parametrize("months, expected", [(18, 0.045), (60, 0.15), (100, 0.20)])
def test_voluntary_reduction_3pct_per_year_capped_20pct(months, expected):  # O.M. 9(3)R-6/2024-264
    assert db.voluntary_retirement_reduction(months, date(2024, 9, 10), PAK) == pytest.approx(expected)


def test_no_voluntary_reduction_before_10_september_2024():
    assert db.voluntary_retirement_reduction(60, date(2024, 9, 9), PAK) == 0.0


def test_negative_months_rejected():
    with pytest.raises(ValueError):
        db.voluntary_retirement_reduction(-1, POST_2025, PAK)


def test_award_chains_base_reduction_and_commutation():
    a = db.award([100_000] * 24, 26, POST_2025, PAK, commuted_share=0.35, voluntary=True,
                 months_before_superannuation=60)
    gross = 0.70 * 100_000 * 26 / 30 * (1 - 0.15)
    assert a.gross_pension == pytest.approx(gross)
    assert a.net_pension == pytest.approx(gross * 0.65)
    assert a.commuted_pension == pytest.approx(gross * 0.35)


def test_award_rejects_excess_commutation_and_short_voluntary_service():
    with pytest.raises(ValueError):
        db.award([100_000] * 24, 30, POST_2025, PAK, commuted_share=0.40)
    with pytest.raises(ValueError):
        db.award([100_000] * 24, 24, POST_2025, PAK, voluntary=True)


def test_family_pension_rate_50_then_75pct():  # O.M. F.2(3)-Reg.6/2010-786
    assert db.family_pension(40_000, date(2010, 6, 30), PAK) == 20_000
    assert db.family_pension(40_000, date(2010, 7, 1), PAK) == 30_000


@pytest.mark.parametrize("eligible, child_age, disabled, expected", [
    (date(2024, 9, 9), None, False, None),     # before the O.M.: for life
    (date(2024, 9, 10), None, False, 10.0),    # O.M. 9(3)R-6/2024-264; applicability O.M. 2024-300
    (date(2024, 9, 10), 5.0, False, 16.0),     # child: 10 years or to age 21, whichever later
    (date(2024, 9, 10), 15.0, False, 10.0),
    (date(2024, 9, 10), 5.0, True, None),      # disabled/special child: for life
])
def test_family_pension_duration_after_spouse(eligible, child_age, disabled, expected):
    assert db.family_pension_years_after_spouse(eligible, PAK, child_age, disabled) == expected


def test_minimum_pension_applies_only_to_positive_amounts():  # O.M. F.15(1)-Reg.6/2023
    on = date(2023, 7, 1)
    assert db.apply_minimum(8_000, "minimum_pension_pkr_month", on, PAK) == 12_000
    assert db.apply_minimum(8_000, "minimum_family_pension_pkr_month", on, PAK) == 9_000
    assert db.apply_minimum(0, "minimum_pension_pkr_month", on, PAK) == 0.0

from datetime import date

import pytest

from pensionfisc import retirees as rt
from pensionfisc.datasets import PensionIncrease, load_pension_increases
from pensionfisc.scheme import load_scheme

PAK = load_scheme("pakistan", "federal_civil_db")
RETAINED = rt.load_retained_increases()


def effective_dates(fy):
    return [r.effective.isoformat() for r in rt.retained_for(fy, RETAINED)]


def test_retained_increases_follow_the_om_s():
    assert effective_dates(2011) == ["2005-07-01", "2006-07-01", "2009-07-01", "2010-07-01"]  # 2010 O.M. para 3
    assert "2010-07-01" in effective_dates(2017)       # 2016 O.M. para 3 (Table A1 corrected)
    assert "2010-07-01" not in effective_dates(2018)   # 2017 O.M.
    assert effective_dates(2023) == ["2011-07-01", "2015-07-01", "2022-07-01"]  # 2022 O.M. para 2
    assert effective_dates(2026)[-1] == "2025-07-01"


def test_grade_split_rate_of_1999():
    r = next(r for r in RETAINED if r.effective == date(1999, 7, 1))
    assert (r.percent(16), r.percent(17)) == (25.0, 20.0)


def test_pay_scale_lookup_and_every_row_is_consistent():
    scales = rt.load_pay_scales()
    assert all(s.minimum + (30 if s.bps <= 16 else 20 if s.bps <= 19 else 14) * s.increment == s.maximum
               for s in scales)
    assert rt.scale_in_force(date(2020, 1, 1), 16, scales).maximum == 64_510
    assert rt.scale_in_force(date(2023, 1, 1), 16, scales).minimum == 28_070
    with pytest.raises(ValueError):
        rt.scale_in_force(date(2000, 1, 1), 16, scales)


def test_commutation_factor_bounds():
    assert rt.commutation_factor(60) == 12.3719
    with pytest.raises(ValueError):
        rt.commutation_factor(19)


def test_retirement_under_baseline_method_adds_retained_increases_on_net():
    inc = [PensionIncrease(date(2026, 7, 1), 7.0, "", "", "")]
    p = rt.pension_in_payment(1_000.0, date(2025, 10, 1), 16, date(2026, 8, 1), PAK, inc, RETAINED,
                              apply_minimum=False)
    retained_pct = sum(r.percent(16) for r in rt.retained_for(2026, RETAINED))
    assert p.retained_increases == pytest.approx(10 * retained_pct)   # additive on the baseline (net) pension
    assert p.later_increases == pytest.approx(70.0)                   # 7% of the same baseline


def test_as_of_before_retirement_is_rejected():
    with pytest.raises(ValueError):
        rt.pension_in_payment(1_000.0, date(2020, 1, 1), 16, date(2019, 1, 1), PAK, load_pension_increases(),
                              RETAINED)

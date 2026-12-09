"""V1 golden tests: SBP (2020) Special Section worked pensions, Tables S1.2 and S1.3.

SBP checked these against the KP government's pension calculator. Retirements on 1 Oct 2015 and 1 Oct 2020 must
match to the rupee. SBP's 1 Oct 2010 cases omit the 2005, 2006 and 2009 increases that O.M. F.4(1)-Reg.6/2010-721
para 3 grants to retirements from 01.07.2010, so the engine follows the O.M. and the gap is pinned exactly.
"""
from datetime import date

import pytest

from pensionfisc import retirees as rt
from pensionfisc.datasets import load_pension_increases
from pensionfisc.scheme import load_scheme

PAK = load_scheme("pakistan", "federal_civil_db")
INCREASES = load_pension_increases()
RETAINED = rt.load_retained_increases()
AS_OF = date(2020, 10, 1)
OMITTED_BY_SBP = (date(2005, 7, 1), date(2006, 7, 1), date(2009, 7, 1))


def gross(emoluments, service):
    return 0.70 * emoluments * min(service, 30) / 30


def total(bps, retired, emoluments, service, retained=RETAINED):
    return rt.pension_in_payment(gross(emoluments, service), retired, bps, AS_OF, PAK, INCREASES, retained).total


@pytest.mark.parametrize("bps, retired, emoluments, service, sbp", [
    (16, date(2020, 10, 1), 20_430, 35, 29_460),
    (16, date(2015, 10, 1), 13_945, 30, 27_392),
    (17, date(2020, 10, 1), 32_670, 35, 47_110),
    (17, date(2015, 10, 1), 22_235, 30, 43_676),
])
def test_table_s1_3_matches_to_the_rupee(bps, retired, emoluments, service, sbp):
    assert round(total(bps, retired, emoluments, service)) == sbp


@pytest.mark.parametrize("bps, emoluments, sbp", [(16, 6_060, 12_016), (17, 9_850, 19_018)])
def test_table_s1_3_2010_cases_differ_only_by_the_increases_sbp_omits(bps, emoluments, sbp):
    without = [r for r in RETAINED if r.effective not in OMITTED_BY_SBP]
    assert round(total(bps, date(2010, 10, 1), emoluments, 25, without)) == sbp
    assert total(bps, date(2010, 10, 1), emoluments, 25) > sbp + 4_000


def test_minimum_pension_top_up_in_2018_is_exercised():  # 9,713 raised to 10,000 before the 2019 increase
    p = rt.pension_in_payment(gross(6_060, 25), date(2010, 10, 1), 16, date(2019, 6, 30), PAK, INCREASES,
                              [r for r in RETAINED if r.effective not in OMITTED_BY_SBP])
    assert p.net_pension + p.retained_increases + p.later_increases == pytest.approx(10_000)


@pytest.mark.parametrize("gross_pension, sbp_lump_sum, tolerance", [
    (14_301, 743_108, 1),      # BPS-16
    (22_869, 1_188_296, 30),   # BPS-17: SBP rounds the commuted portion to 8,004 before multiplying
])
def test_table_s1_2_commutation_lump_sum(gross_pension, sbp_lump_sum, tolerance):
    assert rt.commuted_lump_sum(gross_pension, 0.35, 60) == pytest.approx(sbp_lump_sum, abs=tolerance)

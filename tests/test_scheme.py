from datetime import date

import pytest

from pensionfisc.scheme import SchemeError, load_scheme, parse_scheme


@pytest.fixture(scope="module")
def pak():
    return load_scheme("pakistan", "federal_civil_db")


def test_every_rule_version_carries_a_source(pak):
    for rule in pak.rules.values():
        for version in rule.versions:
            assert version.source.strip()
            assert version.source_type in {"primary", "secondary"}


def test_value_switches_on_effective_date(pak):
    assert pak.value("averaging_months", date(2024, 12, 31)) == 1
    assert pak.value("averaging_months", date(2025, 1, 1)) == 24


def test_unknown_rule_and_date_before_first_version_raise(pak):
    with pytest.raises(SchemeError):
        pak.value("no_such_rule", date(2025, 1, 1))
    with pytest.raises(SchemeError):
        pak.value("minimum_pension_pkr_month", date(2000, 1, 1))


def _doc(versions):
    return {"scheme": "s", "country": "X", "archetype": "A", "rules": {"r": {"test": "t", "versions": versions}}}


GOOD = {"effective_from": date(2000, 1, 1), "value": 1, "source": "s", "source_type": "primary"}


@pytest.mark.parametrize("versions", [
    [],
    [{k: v for k, v in GOOD.items() if k != "source"}],
    [{**GOOD, "source_type": "blog"}],
    [{**GOOD, "effective_from": "2000-01-01"}],
    [GOOD, {**GOOD, "effective_from": date(1999, 1, 1)}],
    [GOOD, GOOD],
])
def test_malformed_scheme_is_rejected(versions):
    with pytest.raises(SchemeError):
        parse_scheme(_doc(versions))


def test_missing_bundled_scheme_raises():
    with pytest.raises(SchemeError):
        load_scheme("atlantis", "none")

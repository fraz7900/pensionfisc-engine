import pytest

from pensionfisc.backcast import fit_growth, run_backcast


def synthetic(g=0.04):
    index = {t: 1.1 ** (t - 2016) for t in range(2016, 2027)}
    actual = {t: 100 * index[t] * (1 + g) ** (t - 2016) for t in index}
    return actual, index


def test_growth_is_recovered_exactly_on_synthetic_data():
    actual, index = synthetic()
    assert fit_growth(actual, index, 2016, [2017, 2018, 2019]) == pytest.approx(0.04)
    result = run_backcast(actual, index, 2016, [2017, 2018], [2024, 2025])
    assert result.max_abs_test_error_pct() == pytest.approx(0.0, abs=1e-9)
    assert result.cumulative_test_error_pct() == pytest.approx(0.0, abs=1e-9)


def test_windows_must_not_overlap_and_data_must_exist():
    actual, index = synthetic()
    with pytest.raises(ValueError):
        run_backcast(actual, index, 2016, [2017, 2018], [2018])
    with pytest.raises(KeyError):
        run_backcast(actual, index, 2016, [2017], [2030])
    with pytest.raises(ValueError):
        fit_growth(actual, index, 2016, [2016])

import pytest

from app.stats import summarize


def test_summary_of_known_values():
    result = summarize([2.0, 4.0, 4.0, 4.0, 5.0, 5.0, 7.0, 9.0])

    assert result.count == 8
    assert result.mean == 5.0
    assert result.median == 4.5
    assert result.minimum == 2.0
    assert result.maximum == 9.0
    # Sample standard deviation: sqrt(32 / 7).
    assert result.stdev == pytest.approx(2.13809, abs=1e-5)


def test_single_value_has_no_stdev():
    result = summarize([3.5])

    assert result.count == 1
    assert result.mean == result.median == result.minimum == result.maximum == 3.5
    assert result.stdev is None


def test_empty_input_is_rejected():
    with pytest.raises(ValueError):
        summarize([])

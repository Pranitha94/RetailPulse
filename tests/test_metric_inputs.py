import numpy as np
import pytest
from retailpulse.forecast import error_metrics


@pytest.mark.parametrize(('actual', 'predicted'), [
    ([1, 2], [[1], [2]]), ([[1, 2]], [[1, 2]]),
    ([np.nan], [1]), ([1], [np.inf]), (1, 1), ([], []), ([1], [1, 2])])
def test_metrics_reject_invalid_arrays(actual, predicted):
    with pytest.raises(ValueError):
        error_metrics(actual, predicted)


def test_metrics_large_finite_errors_do_not_overflow_rmse():
    scores = error_metrics([1e200, 1e200], [0, 0])
    assert scores == {'mae': 1e200, 'rmse': 1e200, 'wape': 1.0}


def test_metrics_reject_unrepresentable_error():
    with pytest.raises(ValueError):
        error_metrics([1e308], [-1e308])

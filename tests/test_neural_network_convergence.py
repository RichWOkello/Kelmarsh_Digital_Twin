"""Check convergence reporting with artificial measurements only."""

import numpy as np
import pandas as pd
import pytest
from sklearn.exceptions import ConvergenceWarning

from source.features import feature_matrix
from source.model_training import fit_candidate, fit_turbine, make_neural_network


def artificial_frame():
    """Create a small, deterministic fixture with separate calendar years."""
    generator = np.random.default_rng(42)
    training = pd.date_range(
        '2020-06-01', periods=100, freq='10min', tz='UTC'
    )
    validation = pd.date_range(
        '2021-06-01', periods=100, freq='10min', tz='UTC'
    )
    index = training.append(validation)
    wind = generator.uniform(4, 12, len(index))
    return pd.DataFrame(
        {
            'wind_speed': wind,
            'wind_direction': generator.uniform(0, 360, len(index)),
            'ambient_temperature': generator.uniform(10, 20, len(index)),
            'pitch_a': generator.uniform(0, 2, len(index)),
            'power': wind ** 3,
            'rotor_speed': wind,
            'fit_eligible': True,
        },
        index=index,
    )


def test_neural_network_stopping_policy():
    """Check the stopping settings without relying on a real training run."""
    network = make_neural_network().regressor.named_steps['mlpregressor']
    assert network.max_iter == 1000
    assert network.tol == 0.0001
    assert network.n_iter_no_change == 30
    assert network.random_state == 42
    assert network.early_stopping is False


def test_iteration_limit_is_reported():
    """Force an iteration limit and verify it is not reported as convergence."""
    frame = artificial_frame().iloc[:100]
    model = make_neural_network()
    model.set_params(regressor__mlpregressor__max_iter=1)
    with pytest.warns(ConvergenceWarning):
        result = fit_candidate(
            'neural network', model, feature_matrix(frame, True), frame.power
        )
    assert result['iterations_used'] == 1
    assert result['iteration_limit'] == 1
    assert result['converged'] is False
    assert result['convergence_warning']


def test_model_comparison_contains_stopping_outcomes():
    """Check that each fitted neural network has a comparison record."""
    frame = artificial_frame()
    _, records, _ = fit_turbine(frame, min_rows=20)
    neural_records = [
        record for record in records if record['model'] == 'neural network'
    ]
    assert len(neural_records) == 4
    for record in neural_records:
        assert 1 <= record['iterations_used'] <= record['iteration_limit']
        assert record['iteration_limit'] == 1000
        assert isinstance(record['converged'], bool)
        assert record['converged'] == (
            record['iterations_used'] < record['iteration_limit']
            and record['convergence_warning'] is None
        )
    for record in records:
        if record['model'] != 'neural network':
            assert record['iterations_used'] is None
            assert record['iteration_limit'] is None
            assert record['converged'] is None
            assert record['convergence_warning'] is None

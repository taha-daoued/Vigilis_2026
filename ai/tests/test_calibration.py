import numpy as np
import pytest

from vigilis_ai.calibration import apply_temperature, brier, ece, fit_temperature, logit, nll, reliability_bins


def _sigmoid(z):
    return 1.0 / (1.0 + np.exp(-z))


def test_temperature_one_changes_nothing_and_is_monotonic():
    p = np.array([0.01, 0.2, 0.5, 0.9, 0.99])
    assert np.allclose(apply_temperature(p, 1.0), p, atol=1e-6)
    for t in (0.5, 2.0, 5.0):
        q = apply_temperature(p, t)
        assert np.all(np.diff(q) > 0)  # le classement des clips ne change pas
        assert q[2] == pytest.approx(0.5)  # 0,5 reste 0,5


def test_higher_temperature_softens_and_lower_hardens():
    p = np.array([0.95, 0.05])
    soft, hard = apply_temperature(p, 3.0), apply_temperature(p, 0.5)
    assert soft[0] < 0.95 and soft[1] > 0.05
    assert hard[0] > 0.95 and hard[1] < 0.05


def test_rejects_non_positive_temperature():
    with pytest.raises(ValueError):
        apply_temperature([0.5], 0.0)


def test_extreme_rounded_probabilities_stay_finite():
    assert np.all(np.isfinite(logit([0.0, 1.0])))
    assert np.all(np.isfinite(apply_temperature([0.0, 1.0], 2.0)))


def test_fit_temperature_recovers_the_overconfidence_of_a_synthetic_model():
    rng = np.random.default_rng(0)
    true_z = rng.normal(0, 2.0, 4000)
    y = (rng.random(4000) < _sigmoid(true_z)).astype(int)  # étiquettes tirées selon la vraie probabilité
    overconfident = _sigmoid(true_z * 3.0)  # modèle 3 fois trop sûr de lui : la bonne température est 3
    t = fit_temperature(overconfident, y)
    assert 2.4 < t < 3.7
    assert nll(apply_temperature(overconfident, t), y) < nll(overconfident, y)
    assert ece(apply_temperature(overconfident, t), y) < ece(overconfident, y)


def test_a_well_calibrated_model_keeps_a_temperature_near_one():
    rng = np.random.default_rng(1)
    z = rng.normal(0, 2.0, 4000)
    y = (rng.random(4000) < _sigmoid(z)).astype(int)
    assert 0.8 < fit_temperature(_sigmoid(z), y) < 1.25


def test_ece_is_zero_when_confidence_equals_frequency_and_large_when_not():
    assert ece([0.5] * 10, [1, 0] * 5) == pytest.approx(0.0)
    assert ece([0.95] * 10, [0] * 10) == pytest.approx(0.95)


def test_brier_and_bins():
    assert brier([1.0, 0.0], [1, 0]) == 0.0
    assert brier([1.0, 0.0], [0, 1]) == 1.0
    rows = reliability_bins([0.05, 0.15, 0.95, 1.0], [0, 0, 1, 1], n_bins=10)
    assert sum(r["n"] for r in rows) == 4
    assert rows[9]["n"] == 2 and rows[9]["frequency"] == 1.0  # la probabilité 1,0 tombe dans le dernier intervalle

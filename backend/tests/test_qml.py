"""Tests for QML Agent and VQC circuit."""
import sys
import os
import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from quantum.vqc_circuit import (
    create_vqc, init_weights, predict, predict_batch,
    confidence_to_alert_level, cost_function
)
from core.config import N_QUBITS, N_LAYERS


def test_circuit_creation():
    """Test VQC circuit can be created."""
    circuit = create_vqc()
    assert circuit is not None


def test_init_weights():
    """Test weight initialization."""
    weights = init_weights()
    assert weights.shape == (N_LAYERS, N_QUBITS)
    assert weights.dtype == np.float64


def test_single_prediction():
    """Test single sample prediction."""
    circuit = create_vqc()
    weights = init_weights()
    features = np.random.uniform(0, np.pi, N_QUBITS)

    prediction, confidence = predict(circuit, weights, features)

    assert prediction in [0, 1]
    assert 0.0 <= confidence <= 1.0


def test_batch_prediction():
    """Test batch prediction."""
    circuit = create_vqc()
    weights = init_weights()
    X = np.random.uniform(0, np.pi, (5, N_QUBITS))

    predictions, confidences = predict_batch(circuit, weights, X)

    assert len(predictions) == 5
    assert len(confidences) == 5
    assert all(p in [0, 1] for p in predictions)
    assert all(0.0 <= c <= 1.0 for c in confidences)


def test_alert_level_mapping():
    """Test confidence to alert level mapping."""
    assert confidence_to_alert_level(0.1) == ("00", "SAFE")
    assert confidence_to_alert_level(0.4) == ("01", "LOW")
    assert confidence_to_alert_level(0.7) == ("10", "HIGH")
    assert confidence_to_alert_level(0.95) == ("11", "CRITICAL")


def test_cost_function():
    """Test cost function computation."""
    circuit = create_vqc()
    weights = init_weights()
    X = np.random.uniform(0, np.pi, (3, N_QUBITS))
    y = np.array([0, 1, 1])

    cost = cost_function(circuit, weights, X, y)

    assert isinstance(float(cost), float)
    assert cost >= 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

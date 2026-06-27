"""
QuantumShield-ML Variational Quantum Classifier Circuit
4-qubit VQC with angle encoding and variational layers using PennyLane.
"""
import numpy as np
import pennylane as qml
from pennylane import numpy as pnp
from typing import Any, Dict, List, Tuple, Optional

from core.config import N_QUBITS, N_LAYERS, ALERT_THRESHOLDS
from core.logger import get_logger

logger = get_logger("VQCCircuit")

# Create a PennyLane device
dev = qml.device("default.qubit", wires=N_QUBITS)


def get_vqc_circuit_blueprint() -> Dict[str, Any]:
    """
    Serializable description of the VQC topology for API / frontend visualization.
    Matches create_vqc(): angle encoding, variational RY blocks, ring CNOT, Pauli-Z readout.
    """
    columns: List[Dict[str, Any]] = [
        {
            "id": "encode",
            "title": "Angle encoding",
            "description": "RY(θᵢ) with preprocessed features xᵢ",
            "gates": [{"kind": "RY", "wire": i, "label": f"x{i}"} for i in range(N_QUBITS)],
        }
    ]
    for layer in range(N_LAYERS):
        columns.append({
            "id": f"train_ry_{layer}",
            "title": f"Trainable rotations (layer {layer + 1})",
            "description": "Variational RY with learnable weights",
            "gates": [{"kind": "RY", "wire": i, "label": f"w{layer},{i}"} for i in range(N_QUBITS)],
        })
        columns.append({
            "id": f"entangle_{layer}",
            "title": f"Entanglement (layer {layer + 1})",
            "description": "Ring CNOT pattern",
            "gates": [
                {"kind": "CNOT", "control": i, "target": (i + 1) % N_QUBITS}
                for i in range(N_QUBITS)
            ],
        })
    columns.append({
        "id": "readout",
        "title": "Measurement",
        "description": "Expectation ⟨Zᵢ⟩ per qubit; aggregated for binary score",
        "gates": [{"kind": "EXPVAL_Z", "wire": i, "label": "⟨Z⟩"} for i in range(N_QUBITS)],
    })
    return {
        "name": "Variational Quantum Classifier (VQC)",
        "framework": "PennyLane",
        "device": "default.qubit",
        "n_qubits": N_QUBITS,
        "n_variational_layers": N_LAYERS,
        "loss": "Binary cross-entropy on aggregated probability",
        "columns": columns,
    }


def create_vqc():
    """
    Build the Variational Quantum Classifier.
    
    Architecture:
    - Encoding layer: RY gates with input features (angle encoding)
    - Variational layers: RY rotations + circular CNOT entanglement
    - Measurement: Expectation values of PauliZ on all qubits
    """

    @qml.qnode(dev, interface="autograd")
    def circuit(inputs, weights):
        # Encoding layer: RY gates with input features
        for i in range(N_QUBITS):
            qml.RY(inputs[i], wires=i)

        # Variational layers
        for layer in range(N_LAYERS):
            # Rotation layer
            for i in range(N_QUBITS):
                qml.RY(weights[layer, i], wires=i)

            # Circular entanglement: CNOT chain
            for i in range(N_QUBITS):
                qml.CNOT(wires=[i, (i + 1) % N_QUBITS])

        # Measurement: expectation value on all qubits
        return [qml.expval(qml.PauliZ(i)) for i in range(N_QUBITS)]

    return circuit


def init_weights(seed: int = 42) -> np.ndarray:
    """Initialize random variational weights."""
    np.random.seed(seed)
    weights = np.random.uniform(0, 2 * np.pi, (N_LAYERS, N_QUBITS))
    return pnp.array(weights, requires_grad=True)


def predict(circuit, weights: np.ndarray,
            features: np.ndarray) -> Tuple[int, float]:
    """
    Run inference on a single sample.
    
    Returns:
        prediction: 0 (normal) or 1 (attack)
        confidence: probability between 0.0 and 1.0
    """
    # Circuit output values are in [-1, 1] for each qubit.
    raw_output = np.array(circuit(features, weights), dtype=np.float64)
    confidence = float(np.mean((1 - raw_output) / 2))

    # Binary prediction
    prediction = 1 if confidence > 0.5 else 0

    return prediction, confidence


def predict_batch(circuit, weights: np.ndarray,
                  X: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Run inference on a batch of samples."""
    predictions = []
    confidences = []

    for features in X:
        pred, conf = predict(circuit, weights, features)
        predictions.append(pred)
        confidences.append(conf)

    return np.array(predictions), np.array(confidences)


def confidence_to_alert_level(confidence: float) -> Tuple[str, str]:
    """
    Map confidence score to alert level.
    
    Returns:
        alert_bits: "00", "01", "10", or "11"
        alert_name: "SAFE", "LOW", "HIGH", or "CRITICAL"
    """
    for level_name, (low, high) in ALERT_THRESHOLDS.items():
        if low <= confidence < high:
            bits_map = {"SAFE": "00", "LOW": "01",
                        "HIGH": "10", "CRITICAL": "11"}
            return bits_map[level_name], level_name

    # Edge case: confidence == 1.0
    return "11", "CRITICAL"


def cost_function(circuit, weights: np.ndarray,
                  X: np.ndarray, y: np.ndarray) -> float:
    """
    Binary cross-entropy loss function.
    """
    total_loss = 0.0
    epsilon = 1e-8

    for features, label in zip(X, y):
        raw = qml.math.stack(circuit(features, weights))
        prob = qml.math.mean((1 - raw) / 2)  # Aggregate qubit probabilities
        prob = qml.math.clip(prob, epsilon, 1 - epsilon)

        # Binary cross-entropy
        loss = -(label * qml.math.log(prob) + (1 - label) * qml.math.log(1 - prob))
        total_loss += loss

    return total_loss / len(X)

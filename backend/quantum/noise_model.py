"""
QuantumShield-ML Noise Model
Depolarizing noise model for quantum channel simulation.
"""
from qiskit_aer.noise import NoiseModel, depolarizing_error, ReadoutError
import numpy as np

from core.config import (
    NOISE_SINGLE_QUBIT, NOISE_TWO_QUBIT, NOISE_MEASUREMENT
)
from core.logger import get_logger

logger = get_logger("NoiseModel")


def create_noise_model(
    single_qubit_error: float = NOISE_SINGLE_QUBIT,
    two_qubit_error: float = NOISE_TWO_QUBIT,
    measurement_error: float = NOISE_MEASUREMENT
) -> NoiseModel:
    """
    Create a depolarizing noise model for quantum channel simulation.
    
    Args:
        single_qubit_error: Error rate for single-qubit gates (default 1%)
        two_qubit_error: Error rate for two-qubit gates (default 2%)
        measurement_error: Measurement/readout error rate (default 1%)
    
    Returns:
        Qiskit NoiseModel
    """
    noise_model = NoiseModel()

    # Single-qubit depolarizing error
    single_error = depolarizing_error(single_qubit_error, 1)

    # Two-qubit depolarizing error  
    two_error = depolarizing_error(two_qubit_error, 2)

    # Readout error
    p_meas = measurement_error
    readout_err = ReadoutError(
        [[1 - p_meas, p_meas],
         [p_meas, 1 - p_meas]]
    )

    # Apply errors to gates
    single_qubit_gates = ['h', 'x', 'y', 'z', 'ry', 'rz', 'rx', 's', 't']
    for gate in single_qubit_gates:
        noise_model.add_all_qubit_quantum_error(single_error, gate)

    noise_model.add_all_qubit_quantum_error(two_error, 'cx')

    # Apply readout error to all qubits
    noise_model.add_all_qubit_readout_error(readout_err)

    logger.info(
        f"Noise model created | "
        f"1Q: {single_qubit_error:.1%} | "
        f"2Q: {two_qubit_error:.1%} | "
        f"Meas: {measurement_error:.1%}"
    )

    return noise_model


def evaluate_channel_quality(fidelity: float,
                             error_rate_threshold: float = 0.10) -> dict:
    """
    Evaluate quantum channel quality based on fidelity.
    
    Returns:
        Dict with quality assessment and recommendations
    """
    if fidelity >= 0.99:
        quality = "EXCELLENT"
        compromised = False
    elif fidelity >= 0.95:
        quality = "GOOD"
        compromised = False
    elif fidelity >= 0.90:
        quality = "ACCEPTABLE"
        compromised = False
    elif fidelity >= (1 - error_rate_threshold):
        quality = "DEGRADED"
        compromised = False
    else:
        quality = "COMPROMISED"
        compromised = True

    return {
        "fidelity": fidelity,
        "error_rate": 1 - fidelity,
        "quality": quality,
        "compromised": compromised,
        "recommendation": (
            "SWITCH TO CLASSICAL CHANNEL"
            if compromised
            else "Channel operational"
        )
    }

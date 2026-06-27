"""
Quantum kernel for hybrid QSVM: fidelity-style overlap via angle embedding.
Uses the same feature dimension as N_QUBITS (reduced quantum features).
"""
from __future__ import annotations

import numpy as np
import pennylane as qml

from core.config import N_QUBITS
from core.logger import get_logger

logger = get_logger("QSVMKernel")


def build_fidelity_kernel(n_qubits: int = N_QUBITS):
    """
    K(x, z) = P(all zeros) after U(x)^dagger U(z) on |0..0>, matching common
    quantum kernel constructions (overlap / fidelity proxy).
    """
    dev = qml.device("default.qubit", wires=n_qubits)

    @qml.qnode(dev)
    def circuit(x1, x2):
        qml.AngleEmbedding(x1, wires=range(n_qubits), rotation="Y")
        qml.adjoint(qml.AngleEmbedding)(x2, wires=range(n_qubits), rotation="Y")
        return qml.probs(wires=range(n_qubits))

    def kernel_entry(x1: np.ndarray, x2: np.ndarray) -> float:
        x1 = np.asarray(x1, dtype=np.float64).reshape(-1)[:n_qubits]
        x2 = np.asarray(x2, dtype=np.float64).reshape(-1)[:n_qubits]
        p = circuit(x1, x2)
        return float(p[0])

    return kernel_entry


def kernel_matrix_rows(X_ref: np.ndarray, X_rows: np.ndarray, kernel_entry) -> np.ndarray:
    """Gram block K[i,j] = K(X_rows[i], X_ref[j]). Shape (len(X_rows), len(X_ref))."""
    X_ref = np.asarray(X_ref, dtype=np.float64)
    X_rows = np.asarray(X_rows, dtype=np.float64)
    out = np.zeros((len(X_rows), len(X_ref)), dtype=np.float64)
    for i in range(len(X_rows)):
        for j in range(len(X_ref)):
            out[i, j] = kernel_entry(X_rows[i], X_ref[j])
    return out


def square_kernel_matrix(X: np.ndarray, kernel_entry) -> np.ndarray:
    """Full train Gram matrix (n, n)."""
    return kernel_matrix_rows(X, X, kernel_entry)

"""Quantum kernel basic sanity checks."""
import numpy as np

from quantum.qsvm_kernel import build_fidelity_kernel


def test_kernel_diagonal_near_one():
    k = build_fidelity_kernel()
    x = np.array([0.5, 0.6, 0.7, 0.8], dtype=np.float64)
    v = k(x, x)
    assert v > 0.99

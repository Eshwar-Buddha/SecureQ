"""
QuantumShield-ML Bell Pair Generator
Generates and manages Bell pairs using Qiskit for QSDC.
"""
from qiskit import QuantumCircuit
from qiskit_aer import AerSimulator
from typing import List, Tuple

from core.config import BELL_PAIR_POOL_SIZE
from core.logger import get_logger

logger = get_logger("BellPair")


class BellPairManager:
    """
    Manages a pool of pre-shared Bell pairs for superdense coding.
    Each Bell pair is |Φ+⟩ = (|00⟩ + |11⟩) / √2
    """

    def __init__(self, pool_size: int = BELL_PAIR_POOL_SIZE):
        self.pool_size = pool_size
        self.pairs_used = 0
        self.pairs_available = pool_size
        logger.info(f"BellPairManager initialized with pool size {pool_size}")

    def create_bell_pair_circuit(self) -> QuantumCircuit:
        """
        Create a quantum circuit that generates a Bell pair.
        |Φ+⟩ = (|00⟩ + |11⟩) / √2
        """
        qc = QuantumCircuit(2, 2)
        qc.h(0)          # Hadamard on qubit 0
        qc.cx(0, 1)      # CNOT: qubit 0 → qubit 1
        return qc

    def get_pair(self) -> QuantumCircuit:
        """Get a Bell pair from the pool."""
        if self.pairs_available <= 0:
            logger.warning("Bell pair pool exhausted, regenerating...")
            self.replenish()

        self.pairs_available -= 1
        self.pairs_used += 1
        return self.create_bell_pair_circuit()

    def replenish(self):
        """Replenish the Bell pair pool."""
        self.pairs_available = self.pool_size
        logger.info(f"Bell pair pool replenished: {self.pool_size} pairs")

    def get_stats(self) -> dict:
        """Get pool statistics."""
        return {
            "pool_size": self.pool_size,
            "pairs_used": self.pairs_used,
            "pairs_available": self.pairs_available,
        }

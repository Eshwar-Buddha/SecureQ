"""
QuantumShield-ML Superdense Coding
Encodes and decodes 2-bit messages using Bell pairs.
"""
import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit_aer import AerSimulator
from typing import Tuple, Dict, Any, List, Optional

from quantum.bell_pair import BellPairManager
from quantum.noise_model import create_noise_model
from core.config import QSDC_SHOTS, ALERT_LEVELS
from core.logger import get_logger

logger = get_logger("SuperdenseCoding")

# Encoding operations for 2-bit messages
ENCODING_GATES = {
    "00": "I",    # Identity
    "01": "X",    # Bit flip
    "10": "Z",    # Phase flip
    "11": "ZX",   # Both flips
}


def resolve_superdense_bits(last_pipeline: Optional[Dict]) -> str:
    """Bits string for QSDC blueprint (defaults to 00 when unknown)."""
    if not last_pipeline:
        return "00"
    t = last_pipeline.get("transmission") or {}
    sb = t.get("sent_bits")
    if isinstance(sb, str) and sb in ENCODING_GATES:
        return sb
    det = last_pipeline.get("detection") or {}
    ab = det.get("alert_bits")
    if isinstance(ab, str) and len(ab) == 2 and ab in ENCODING_GATES:
        return ab
    return "00"


def get_superdense_circuit_blueprint(bits: str = "00") -> Dict[str, Any]:
    """
    Serializable 2-qubit superdense topology for dashboard SVG (same column style as VQC).
    """
    if bits not in ENCODING_GATES:
        bits = "00"
    enc = ENCODING_GATES[bits]
    if enc == "I":
        enc_label = "I"
    elif enc == "ZX":
        enc_label = "ZX"
    else:
        enc_label = enc

    columns: List[Dict[str, Any]] = [
        {
            "id": "bell_h",
            "title": "Hadamard",
            "description": "Prepare |+⟩ on Alice’s wire",
            "gates": [{"kind": "H", "wire": 0}],
        },
        {
            "id": "bell_cx",
            "title": "Bell · CX",
            "description": "Entangle q0, q1",
            "gates": [{"kind": "CNOT", "control": 0, "target": 1}],
        },
        {
            "id": "alice",
            "title": f"Alice encode ({bits})",
            "description": "2 classical bits → one of I, X, Z, Z·X on q0",
            "gates": [{"kind": "GATE", "wire": 0, "label": enc_label}],
        },
        {
            "id": "bob_cx",
            "title": "Bob · CX",
            "description": "Disentangle",
            "gates": [{"kind": "CNOT", "control": 0, "target": 1}],
        },
        {
            "id": "bob_h",
            "title": "Bob · H",
            "description": "Hadamard on q0",
            "gates": [{"kind": "H", "wire": 0}],
        },
        {
            "id": "meas",
            "title": "Measure",
            "description": "Read both qubits → 2 bits",
            "gates": [
                {"kind": "M", "wire": 0},
                {"kind": "M", "wire": 1},
            ],
        },
    ]
    return {
        "name": "Superdense coding (2 qubits)",
        "framework": "Qiskit · Aer",
        "device": "2-qubit · Bell pair + encode/decode",
        "n_qubits": 2,
        "message_bits": bits,
        "columns": columns,
    }


class SuperdenseCoder:
    """
    Implements superdense coding protocol:
    1. Alice and Bob share a Bell pair
    2. Alice encodes 2 bits by applying gates to her qubit
    3. Alice sends her qubit to Bob
    4. Bob decodes by applying CNOT + H and measuring
    """

    def __init__(self, use_noise: bool = True):
        self.bell_manager = BellPairManager()
        self.use_noise = use_noise
        self.simulator = AerSimulator()
        self.noise_model = create_noise_model() if use_noise else None
        self.transmission_log = []
        logger.info(
            f"SuperdenseCoder initialized | Noise: {use_noise}"
        )

    def encode(self, bits: str) -> QuantumCircuit:
        """
        Create superdense coding circuit.
        Alice encodes 2 bits onto her half of a Bell pair.
        
        Args:
            bits: 2-bit string ("00", "01", "10", "11")
            
        Returns:
            Complete circuit ready for simulation
        """
        if bits not in ENCODING_GATES:
            raise ValueError(f"Invalid bits: {bits}. Must be 00/01/10/11")

        # Get a Bell pair circuit (H + CNOT on qubits 0,1)
        qc = self.bell_manager.get_pair()
        qc.barrier()

        # Alice's encoding on qubit 0
        gate = ENCODING_GATES[bits]
        if gate == "I":
            pass  # No operation
        elif gate == "X":
            qc.x(0)
        elif gate == "Z":
            qc.z(0)
        elif gate == "ZX":
            qc.z(0)
            qc.x(0)

        qc.barrier()

        # Bob's decoding: CNOT then H on qubit 0
        qc.cx(0, 1)
        qc.h(0)

        # Measurement
        qc.measure(0, 0)
        qc.measure(1, 1)

        return qc

    def circuit_diagram_text(self, bits: str, fold: int = 100) -> str:
        """
        Text representation of the superdense coding circuit for this message.
        Shown only after QSDC runs (threat-escalation path).
        """
        qc = self.encode(bits)
        try:
            try:
                drawing = qc.draw(output="text", fold=fold)
            except TypeError:
                drawing = qc.draw(fold=fold)
            if hasattr(drawing, "single_string"):
                return drawing.single_string()
            return str(drawing)
        except Exception as e:
            logger.warning("Circuit text draw failed: %s", e)
            return (
                f"Superdense coding circuit (bits={bits}): "
                "Bell prep (H, CX on q0,q1), Alice encode on q0, "
                "Bob decode (CX, H), measure q0,q1."
            )

    def circuit_qasm(self, bits: str) -> str:
        """OpenQASM 2 string for the same circuit (optional export)."""
        qc = self.encode(bits)
        try:
            return qc.qasm()
        except Exception:
            return ""

    def transmit(self, bits: str,
                 shots: int = QSDC_SHOTS) -> Dict:
        """
        Full superdense coding transmission.
        
        Args:
            bits: 2-bit message to transmit
            shots: Number of simulation shots
            
        Returns:
            Result dict with decoded message, counts, fidelity
        """
        qc = self.encode(bits)

        # Transpile and run
        transpiled = transpile(qc, self.simulator)

        if self.noise_model:
            job = self.simulator.run(
                transpiled, shots=shots,
                noise_model=self.noise_model
            )
        else:
            job = self.simulator.run(transpiled, shots=shots)

        result = job.result()
        counts = result.get_counts()

        # Find most common result (majority vote decoding)
        decoded_bits = max(counts, key=counts.get)
        # Qiskit returns bits in reverse order
        decoded_bits = decoded_bits[::-1]

        # Calculate fidelity
        correct_count = counts.get(bits[::-1], 0)
        fidelity = correct_count / shots

        # Check if transmission succeeded
        success = decoded_bits == bits
        error_rate = 1.0 - fidelity

        # Map to alert level
        alert_level = ALERT_LEVELS.get(decoded_bits, "UNKNOWN")

        result_data = {
            "sent_bits": bits,
            "decoded_bits": decoded_bits,
            "alert_level": alert_level,
            "success": success,
            "fidelity": fidelity,
            "error_rate": error_rate,
            "counts": dict(counts),
            "shots": shots,
        }

        self.transmission_log.append(result_data)

        log_msg = (
            f"TX: {bits} → RX: {decoded_bits} | "
            f"Alert: {alert_level} | "
            f"Fidelity: {fidelity:.3f} | "
            f"{'✓' if success else '✗ MISMATCH'}"
        )
        if success:
            logger.info(log_msg)
        else:
            logger.warning(log_msg)

        return result_data

    def transmit_all_messages(self, shots: int | None = None) -> list:
        """Test all 4 possible superdense coding messages (fewer shots = faster agent init)."""
        s = shots if shots is not None else min(32, max(8, QSDC_SHOTS))
        results = []
        for bits in ["00", "01", "10", "11"]:
            result = self.transmit(bits, shots=s)
            results.append(result)
        return results

    def get_stats(self) -> dict:
        """Get transmission statistics."""
        if not self.transmission_log:
            return {"total": 0}

        successes = sum(1 for r in self.transmission_log if r["success"])
        avg_fidelity = np.mean(
            [r["fidelity"] for r in self.transmission_log]
        ) if self.transmission_log else 0

        return {
            "total_transmissions": len(self.transmission_log),
            "successful": successes,
            "failed": len(self.transmission_log) - successes,
            "success_rate": successes / len(self.transmission_log),
            "average_fidelity": float(avg_fidelity),
            "bell_pair_stats": self.bell_manager.get_stats(),
        }


"""
SECUREQ: QSDC Agent
Quantum Secure Direct Communication via superdense coding.
"""
import time
import numpy as np
from typing import Dict

from core.logger import get_logger
from core.message_bus import MessageBus, Message
from core.state_manager import StateManager
from core.config import ERROR_RATE_THRESHOLD, ALERT_LEVELS
from quantum.superdense_coding import SuperdenseCoder
from quantum.noise_model import evaluate_channel_quality

logger = get_logger("QSDCAgent")


def _resolve_alert_bits(encrypted_package: Dict) -> str:
    """
    Stable 2-bit string for superdense coding. Handles missing/malformed original_alert
    (must not assume .get on non-dicts — that used to raise and drop qsdc_circuit_diagram).
    """
    oa = encrypted_package.get("original_alert")
    if not isinstance(oa, dict):
        oa = encrypted_package.get("metadata") or {}
    if not isinstance(oa, dict):
        oa = {}
    bits = oa.get("alert_bits")
    if isinstance(bits, str) and bits in ("00", "01", "10", "11"):
        return bits
    alert_name = (encrypted_package.get("metadata") or {}).get("alert_level", "SAFE")
    if not isinstance(alert_name, str):
        alert_name = str(alert_name)
    bits_map = {"SAFE": "00", "LOW": "01", "HIGH": "10", "CRITICAL": "11"}
    return bits_map.get(alert_name, "00")


class QSDCAgent:
    """
    Quantum Secure Direct Communication Agent.
    Transmits alert levels via superdense coding over simulated quantum channel.
    """

    def __init__(self, message_bus: MessageBus, state_manager: StateManager):
        self.name = "QSDCAgent"
        self.bus = message_bus
        self.state = state_manager
        self.coder = None
        self.metrics = {
            "transmissions": 0,
            "successful": 0,
            "avg_fidelity": 0.0,
            "avg_transmission_time": 0.0,
            "channel_quality": "UNKNOWN",
        }

    def initialize(self):
        """Initialize QSDC Agent: set up coder and Bell pair pool."""
        self.state.transition_agent(self.name, "INITIALIZING")
        logger.info("Initializing QSDC Agent...")

        try:
            self.coder = SuperdenseCoder(use_noise=True)

            # Test all 4 message types
            logger.info("Testing superdense coding protocol...")
            # Fast self-test at init (does not affect per-cycle shot count from config/API)
            test_results = self.coder.transmit_all_messages(shots=16)

            avg_fidelity = np.mean(
                [r["fidelity"] for r in test_results]
            )
            all_success = all(r["success"] for r in test_results)

            quality = evaluate_channel_quality(avg_fidelity)
            self.metrics["channel_quality"] = quality["quality"]

            logger.info(
                f"Protocol test complete | "
                f"Avg fidelity: {avg_fidelity:.3f} | "
                f"All correct: {all_success} | "
                f"Channel: {quality['quality']}"
            )

            self.state.transition_agent(self.name, "READY")
            logger.info("QSDC Agent ready")
            return True

        except Exception as e:
            logger.error(f"QSDC Agent init failed: {e}")
            self.state.record_error(self.name, str(e))
            self.state.transition_agent(self.name, "ERROR")
            return False

    def transmit_alert(
        self,
        encrypted_package: Dict,
        qsdc_shots: int | None = None,
        include_qasm: bool = True,
    ) -> Dict:
        """
        Transmit alert via superdense coding.
        
        Args:
            encrypted_package: Dict from PQC Agent
            
        Returns:
            Transmission result with decoded alert
        """
        self.state.transition_agent(self.name, "PROCESSING")
        start_time = time.time()

        try:
            alert_bits = _resolve_alert_bits(encrypted_package)
            # Diagrams for dashboard (fast; no heavy simulation)
            qsdc_diagram = self.coder.circuit_diagram_text(alert_bits)
            qsdc_qasm = self.coder.circuit_qasm(alert_bits) if include_qasm else ""
            if not (qsdc_diagram or "").strip():
                qsdc_diagram = (
                    f"Superdense coding circuit (bits={alert_bits}): "
                    "Bell prep, Alice encode on q0, Bob decode (CX, H), measure."
                )

            # Transmit via superdense coding
            result = self.coder.transmit(alert_bits, shots=qsdc_shots) if qsdc_shots else self.coder.transmit(alert_bits)

            # Evaluate channel quality
            quality = evaluate_channel_quality(result["fidelity"])

            transmission_time = time.time() - start_time

            # Update metrics
            self.metrics["transmissions"] += 1
            if result["success"]:
                self.metrics["successful"] += 1
            self.metrics["avg_fidelity"] = (
                (self.metrics["avg_fidelity"] *
                 (self.metrics["transmissions"] - 1) + result["fidelity"]) /
                self.metrics["transmissions"]
            )
            self.metrics["avg_transmission_time"] = (
                (self.metrics["avg_transmission_time"] *
                 (self.metrics["transmissions"] - 1) + transmission_time) /
                self.metrics["transmissions"]
            )
            self.metrics["channel_quality"] = quality["quality"]

            transmission_result = {
                "sent_bits": alert_bits,
                "decoded_bits": result["decoded_bits"],
                "decoded_alert": result["alert_level"],
                "success": result["success"],
                "fidelity": result["fidelity"],
                "error_rate": result["error_rate"],
                "channel_quality": quality,
                "transmission_time": transmission_time,
                "tampered": quality["compromised"],
                "encrypted_package": encrypted_package,
                "qsdc_circuit_diagram": qsdc_diagram,
                "qsdc_circuit_qasm": qsdc_qasm,
                "qsdc_diagram_kind": "quantum_circuit",
            }

            self.state.transition_agent(self.name, "COMPLETED")
            self.state.transition_agent(self.name, "READY")

            # Send result to Orchestrator
            msg_type = (
                "TRANSMISSION_COMPLETE"
                if not quality["compromised"]
                else "CHANNEL_COMPROMISED"
            )
            self.bus.publish(Message(
                sender=self.name,
                recipient="Orchestrator",
                message_type=msg_type,
                payload=transmission_result,
                priority=2 if quality["compromised"] else 1
            ))

            logger.info(
                f"Transmitted | {alert_bits} → {result['decoded_bits']} | "
                f"Fidelity: {result['fidelity']:.3f} | "
                f"Channel: {quality['quality']} | "
                f"Time: {transmission_time * 1000:.1f}ms"
            )
            return transmission_result

        except Exception as e:
            logger.error(f"Transmission failed: {e}")
            self.state.record_error(self.name, str(e))
            self.state.transition_agent(self.name, "ERROR")
            try:
                bits = _resolve_alert_bits(encrypted_package)
                fallback_diag = self.coder.circuit_diagram_text(bits)
                fallback_qasm = self.coder.circuit_qasm(bits) if include_qasm else ""
            except Exception:
                bits = "00"
                fallback_diag = "QSDC circuit unavailable (transmit error)."
                fallback_qasm = ""
            return {
                "success": False,
                "error": str(e),
                "tampered": False,
                "sent_bits": bits,
                "decoded_bits": "",
                "qsdc_circuit_diagram": fallback_diag or (
                    f"Superdense coding (bits={bits}): see logs for transmit error."
                ),
                "qsdc_circuit_qasm": fallback_qasm,
                "qsdc_diagram_kind": "quantum_circuit",
            }

    def get_metrics(self) -> dict:
        stats = self.coder.get_stats() if self.coder else {}
        return {**self.metrics, "coder_stats": stats}

    def handle_message(self, message: Message):
        """Handle orchestrator commands via message bus."""
        if message.message_type == "TRANSMIT_ALERT":
            payload = message.payload or {}
            self.transmit_alert(
                payload.get("encrypted_package", {}),
                qsdc_shots=payload.get("qsdc_shots"),
                include_qasm=bool(payload.get("include_qasm", True)),
            )
        elif message.message_type == "PING":
            self.bus.publish(Message(
                sender=self.name,
                recipient="Orchestrator",
                message_type="HEARTBEAT",
                payload={"agent": self.name, "status": "alive"},
                priority=1
            ))

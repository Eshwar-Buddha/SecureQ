"""
SECUREQ: Monitor Agent
Observability, metrics collection, and dashboard data preparation.
"""
import time
import csv
import os
from datetime import datetime, timezone
from typing import Dict, List, Optional
from collections import deque

from core.logger import get_logger
from core.message_bus import MessageBus, Message
from core.state_manager import StateManager
from core.config import LOGS_DIR, ALERT_COLORS
from core.evidence import build_evidence_from_history

logger = get_logger("MonitorAgent")


def _slim_pipeline_for_dashboard(full: Dict) -> Dict:
    """Omit bulk ciphertext; keep flow narrative and diagrams for UI."""
    det = full.get("detection") or {}
    e = full.get("encryption") or {}
    t = full.get("transmission") or {}
    return {
        "cycle": full.get("cycle"),
        "pipeline_flow": full.get("pipeline_flow"),
        "detection": {
            k: det.get(k)
            for k in (
                "alert_level", "confidence", "alert_bits",
                "inference_time", "prediction", "error",
            )
        },
        "encryption": {
            "skipped": e.get("skipped"),
            "reason": e.get("reason"),
            "pqc_flow_diagram": e.get("pqc_flow_diagram"),
            "pqc_diagram_kind": e.get("pqc_diagram_kind"),
            "metadata": e.get("metadata"),
            "error": e.get("error"),
            "fallback": e.get("fallback"),
            "mode": e.get("mode"),
        },
        "transmission": {
            "skipped": t.get("skipped"),
            "reason": t.get("reason"),
            "sent_bits": t.get("sent_bits"),
            "fidelity": t.get("fidelity"),
            "decoded_bits": t.get("decoded_bits"),
            "channel_quality": t.get("channel_quality"),
            "qsdc_circuit_diagram": t.get("qsdc_circuit_diagram"),
            "qsdc_circuit_qasm": t.get("qsdc_circuit_qasm"),
            "qsdc_diagram_kind": t.get("qsdc_diagram_kind"),
            "tampered": t.get("tampered"),
            "success": t.get("success"),
            "error": t.get("error"),
            "transmission_time": t.get("transmission_time"),
        },
        "verification": full.get("verification"),
    }


class MonitorAgent:
    """
    Monitor Agent: collects telemetry, maintains event timeline,
    and prepares dashboard data.
    """

    def __init__(self, message_bus: MessageBus, state_manager: StateManager):
        self.name = "MonitorAgent"
        self.bus = message_bus
        self.state = state_manager

        # Event timeline (max 1000 events)
        self.event_timeline: deque = deque(maxlen=1000)

        # Metric stores
        self.pipeline_metrics: List[Dict] = []
        self.alert_history: List[Dict] = []
        self.benchmark_data: Dict = {}

        # Current dashboard state
        self.current_alert = "SAFE"
        self.current_confidence = 0.0
        self.pipeline_status = "INIT"
        self.last_pipeline_result: Optional[Dict] = None

        # Compare cycles WITH PQC+QSDC (threat path) vs WITHOUT (SAFE-only monitor)
        self._path_with_crypto = {
            "cycles": 0,
            "latency_sum_s": 0.0,
            "fidelity_sum": 0.0,
            "verified_ok": 0,
            "tamper_or_mismatch": 0,
        }
        self._path_monitor_only = {
            "cycles": 0,
            "latency_sum_s": 0.0,
        }

        # Performance tracking
        self.total_latency_sum = 0.0
        self.total_cycles = 0

    def initialize(self):
        """Initialize Monitor Agent."""
        self.state.transition_agent(self.name, "INITIALIZING")
        logger.info("Initializing Monitor Agent...")

        try:
            self.bus.subscribe_all(self._on_bus_message)
            self.state.transition_agent(self.name, "READY")
            logger.info("Monitor Agent ready")
            return True
        except Exception as e:
            logger.error(f"Monitor Agent init failed: {e}")
            self.state.record_error(self.name, str(e))
            self.state.transition_agent(self.name, "ERROR")
            return False

    def record_event(self, event_type: str, source: str,
                     data: Dict = None):
        """Record an event in the timeline."""
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": event_type,
            "source": source,
            "data": data or {},
        }
        self.event_timeline.append(event)
        logger.debug(f"Event: {event_type} from {source}")

    def update_dashboard(self, pipeline_result: Dict):
        """
        Update dashboard data with latest pipeline cycle results.
        
        Args:
            pipeline_result: Complete pipeline cycle result
        """
        self.state.transition_agent(self.name, "PROCESSING")
        self.last_pipeline_result = _slim_pipeline_for_dashboard(pipeline_result)

        # Extract data
        detection = pipeline_result.get("detection", {})
        encryption = pipeline_result.get("encryption", {})
        transmission = pipeline_result.get("transmission", {})

        # Update current state
        self.current_alert = detection.get("alert_level", "SAFE")
        self.current_confidence = detection.get("confidence", 0.0)

        # Record alert
        alert_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "alert_level": self.current_alert,
            "confidence": self.current_confidence,
            "prediction": detection.get("prediction", -1),
            "true_label": detection.get("true_label", -1),
            "correct": detection.get("correct", False),
            "encrypted": not encryption.get("fallback", False),
            "transmitted": transmission.get("success", False),
            "fidelity": transmission.get("fidelity", 0.0),
            "channel_quality": transmission.get(
                "channel_quality", {}
            ).get("quality", "N/A"),
            "tampered": transmission.get("tampered", False),
        }
        self.alert_history.append(alert_entry)

        # Calculate pipeline latency
        total_time = (
            detection.get("inference_time", 0) +
            encryption.get("metadata", {}).get("encrypt_time", 0) +
            transmission.get("transmission_time", 0)
        )
        self.total_latency_sum += total_time
        self.total_cycles += 1

        # Record metrics
        metric_entry = {
            "cycle": self.total_cycles,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "alert": self.current_alert,
            "confidence": self.current_confidence,
            "fidelity": transmission.get("fidelity", 0.0),
            "latency_ms": total_time * 1000,
        }
        self.pipeline_metrics.append(metric_entry)

        pf = pipeline_result.get("pipeline_flow") or {}
        if pf.get("operational_state") == "MONITOR_ONLY":
            self._path_monitor_only["cycles"] += 1
            self._path_monitor_only["latency_sum_s"] += total_time
        else:
            self._path_with_crypto["cycles"] += 1
            self._path_with_crypto["latency_sum_s"] += total_time
            fid = float(transmission.get("fidelity") or 0.0)
            self._path_with_crypto["fidelity_sum"] += fid
            ver = pipeline_result.get("verification") or {}
            if ver.get("match") is True:
                self._path_with_crypto["verified_ok"] += 1
            elif ver.get("match") is False:
                self._path_with_crypto["tamper_or_mismatch"] += 1

        # Record event
        self.record_event("PIPELINE_CYCLE_COMPLETE", self.name, {
            "cycle": self.total_cycles,
            "alert": self.current_alert,
        })

        # Log alert
        if self.current_alert in ["HIGH", "CRITICAL"]:
            logger.warning(
                f"⚠️  ALERT: {self.current_alert} | "
                f"Confidence: {self.current_confidence:.3f} | "
                f"Transmitted: {alert_entry['transmitted']}"
            )
        else:
            logger.info(
                f"Status: {self.current_alert} | "
                f"Confidence: {self.current_confidence:.3f}"
            )

        self.state.transition_agent(self.name, "COMPLETED")
        self.state.transition_agent(self.name, "READY")

    def record_benchmark(self, benchmark_data: Dict):
        """Store benchmark comparison data."""
        self.benchmark_data = benchmark_data
        self.record_event("BENCHMARK_RECORDED", self.name, benchmark_data)
        logger.info("Benchmark data recorded")

    def get_dashboard_data(self) -> Dict:
        """Get current dashboard state for Streamlit."""
        agent_states = self.state.get_all_agent_states()

        return {
            "current_alert": self.current_alert,
            "alert_color": ALERT_COLORS.get(self.current_alert, "#95a5a6"),
            "current_confidence": self.current_confidence,
            "pipeline_status": self.state.get_pipeline_state(),
            "agent_states": agent_states,
            "total_cycles": self.total_cycles,
            "avg_latency_ms": (
                (self.total_latency_sum / self.total_cycles * 1000)
                if self.total_cycles > 0 else 0
            ),
            "alert_history": list(self.alert_history[-50:]),
            "pipeline_metrics": list(self.pipeline_metrics[-100:]),
            "event_timeline": list(self.event_timeline)[-20:],
            "benchmark": self.benchmark_data,
            "evidence": build_evidence_from_history(list(self.alert_history)),
            "last_pipeline_result": self.last_pipeline_result,
            "path_comparison": self.get_path_comparison(),
        }

    def get_path_comparison(self) -> Dict:
        """Aggregate stats: cycles without PQC+QSDC vs with both."""
        m = self._path_monitor_only
        c = self._path_with_crypto
        mn = max(1, m["cycles"])
        cn = max(1, c["cycles"])
        return {
            "without_pqc_qsdc": {
                "label": "Monitor-only (SAFE)",
                "cycles": m["cycles"],
                "avg_latency_ms": (m["latency_sum_s"] / mn) * 1000 if m["cycles"] else 0.0,
            },
            "with_pqc_qsdc": {
                "label": "Escalation (PQC + QSDC)",
                "cycles": c["cycles"],
                "avg_latency_ms": (c["latency_sum_s"] / cn) * 1000 if c["cycles"] else 0.0,
                "avg_fidelity": (
                    c["fidelity_sum"] / c["cycles"] if c["cycles"] else None
                ),
                "verification_match_count": c["verified_ok"],
                "verification_mismatch_count": c["tamper_or_mismatch"],
            },
        }

    def generate_report(self) -> str:
        """Generate a text summary report."""
        if not self.alert_history:
            return "No data to report."

        total = len(self.alert_history)
        correct = sum(1 for a in self.alert_history if a.get("correct"))
        alerts = {
            level: sum(1 for a in self.alert_history
                       if a["alert_level"] == level)
            for level in ["SAFE", "LOW", "HIGH", "CRITICAL"]
        }
        avg_fidelity = (
            sum(a.get("fidelity", 0) for a in self.alert_history) / total
        )
        tampered = sum(1 for a in self.alert_history if a.get("tampered"))

        pc = self.get_path_comparison()
        wo = pc["without_pqc_qsdc"]
        wi = pc["with_pqc_qsdc"]
        avg_fid_line = (
            f"{wi['avg_fidelity']:.4f}"
            if wi.get("avg_fidelity") is not None
            else "n/a"
        )
        report = f"""
╔══════════════════════════════════════════════╗
║       SECUREQ Session Report        ║
╠══════════════════════════════════════════════╣
║ Total Cycles:        {total:<24}║
║ Detection Accuracy:  {correct/total:.2%}{"":>19}║
║ Avg QSDC Fidelity:   {avg_fidelity:.4f}{"":>18}║
║ Tamper Detections:   {tampered:<24}║
╠══════════════════════════════════════════════╣
║ Alert Distribution:                          ║
║   SAFE:     {alerts.get("SAFE", 0):<33}║
║   LOW:      {alerts.get("LOW", 0):<33}║
║   HIGH:     {alerts.get("HIGH", 0):<33}║
║   CRITICAL: {alerts.get("CRITICAL", 0):<33}║
╠══════════════════════════════════════════════╣
║ WITHOUT PQC + QSDC (monitor-only path)       ║
║   Cycles: {wo["cycles"]:<34}║
║   Avg latency (ms): {wo["avg_latency_ms"]:<29.2f}║
╠══════════════════════════════════════════════╣
║ WITH PQC + QSDC (threat escalation path)     ║
║   Cycles: {wi["cycles"]:<34}║
║   Avg latency (ms): {wi["avg_latency_ms"]:<29.2f}║
║   Avg QSDC fidelity (esc. only): {avg_fid_line:<13}║
║   Verification matches: {wi["verification_match_count"]:<27}║
║   Verification mismatches: {wi["verification_mismatch_count"]:<22}║
╚══════════════════════════════════════════════╝
"""
        return report

    def export_metrics_csv(self, filepath: str = None):
        """Export pipeline metrics to CSV."""
        filepath = filepath or os.path.join(LOGS_DIR, "metrics.csv")
        if not self.pipeline_metrics:
            return

        keys = self.pipeline_metrics[0].keys()
        with open(filepath, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(self.pipeline_metrics)

        logger.info(f"Metrics exported to {filepath}")

    def get_metrics(self) -> dict:
        return {
            "total_cycles": self.total_cycles,
            "events_logged": len(self.event_timeline),
            "alerts_recorded": len(self.alert_history),
        }

    def handle_message(self, message: Message):
        """Handle orchestrator commands via message bus."""
        if message.message_type == "UPDATE_DASHBOARD":
            payload = message.payload or {}
            self.update_dashboard(payload.get("pipeline_result", {}))
            self.bus.publish(Message(
                sender=self.name,
                recipient="Orchestrator",
                message_type="DASHBOARD_UPDATED",
                payload={"status": "ok"},
                priority=0
            ))
        elif message.message_type == "PING":
            self.bus.publish(Message(
                sender=self.name,
                recipient="Orchestrator",
                message_type="HEARTBEAT",
                payload={"agent": self.name, "status": "alive"},
                priority=1
            ))

    def _on_bus_message(self, message: Message):
        """Passive observability hook for all bus traffic."""
        if message.message_type in {"PING", "HEARTBEAT"}:
            return
        self.record_event(
            message.message_type,
            message.sender,
            {"recipient": message.recipient, "payload": message.payload}
        )

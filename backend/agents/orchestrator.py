"""
SECUREQ: Orchestrator Agent
Master controller that initializes, coordinates, and monitors all agents.
"""
import uuid
import time
import threading
from collections import deque
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set

from core.logger import get_logger
from core.message_bus import MessageBus, Message
from core.state_manager import StateManager
from core.config import (
    HEARTBEAT_INTERVAL, HEARTBEAT_TIMEOUT,
    MAX_RETRY_ATTEMPTS, RETRY_BASE_DELAY,
    MONITORING_INTERVAL
)
from agents.qml_agent import QMLAgent
from agents.pqc_agent import PQCAgent
from agents.qsdc_agent import QSDCAgent
from agents.monitor_agent import MonitorAgent

logger = get_logger("Orchestrator")


class Orchestrator:
    """
    Central Orchestrator: initializes all agents, routes messages,
    handles failures, and runs the pipeline loop.
    """

    def __init__(self):
        self.name = "Orchestrator"
        self.session_id = str(uuid.uuid4())[:8]
        self.bus = MessageBus()
        self.state = StateManager()

        self.bus.register_agent(self.name)

        self.qml = QMLAgent(self.bus, self.state)
        self.pqc = PQCAgent(self.bus, self.state)
        self.qsdc = QSDCAgent(self.bus, self.state)
        self.monitor = MonitorAgent(self.bus, self.state)

        self.agents = {
            "QMLAgent": self.qml,
            "PQCAgent": self.pqc,
            "QSDCAgent": self.qsdc,
            "MonitorAgent": self.monitor,
        }
        self._critical_agents: Set[str] = {"QMLAgent"}
        self._running = False
        self._cycle_count = 0
        self._heartbeat_thread = None
        self._heartbeat_stop = threading.Event()
        self._last_heartbeat_seen: Dict[str, float] = {}
        self._agent_retry_counts: Dict[str, int] = {name: 0 for name in self.agents}
        self._pending_events = []
        self._pending_lock = threading.Lock()
        self._scenario_mode = "normal"
        self._strict_demo_mode = self.qml.get_metrics().get("strict_demo_mode", True)
        self._live_thread = None
        self._live_stop = threading.Event()
        self._cycle_traces: deque = deque(maxlen=500)
        logger.info(f"Orchestrator created | Session: {self.session_id}")

    def initialize_all(self) -> bool:
        """Phase 1: Initialize all agents."""
        logger.info("=" * 60)
        logger.info("  PHASE 1: System Initialization")
        logger.info("=" * 60)

        for name in self.agents:
            self.bus.register_agent(name)
            self.state.register_agent(name, {"version": "1.0"})
            self._last_heartbeat_seen[name] = time.time()
        self.state.register_agent(self.name, {"version": "1.0", "role": "orchestrator"})

        results = {}
        for name, agent in self.agents.items():
            logger.info(f"Initializing {name}...")
            try:
                success = agent.initialize()
                results[name] = success
                if success:
                    self.state.update_heartbeat(name)
                    self._last_heartbeat_seen[name] = time.time()
                    logger.info(f"  ✓ {name} ready")
                else:
                    logger.error(f"  ✗ {name} failed")
            except Exception as e:
                logger.error(f"  ✗ {name} crashed: {e}")
                results[name] = False

        if all(results.values()):
            self.state.transition_pipeline("READY")
            logger.info("All agents initialized successfully!")
        elif results.get("QMLAgent", False):
            self.state.transition_pipeline("READY")
            self.state.transition_pipeline("DEGRADED")
            logger.warning("Some agents failed - running in degraded mode")
        else:
            logger.error("Critical agent (QML) failed - cannot proceed")
            self.state.transition_pipeline("ERROR")
            return False

        return True

    def _dispatch_agent_messages(self, agent_name: str):
        """Deliver queued command messages to a recipient agent."""
        agent = self.agents.get(agent_name)
        if not agent:
            return
        while True:
            msg = self.bus.get_message(agent_name, timeout=0.0)
            if msg is None:
                break
            if hasattr(agent, "handle_message"):
                agent.handle_message(msg)

    def _wait_for_event(self, expected_types: set, timeout: float = 5.0) -> Optional[Message]:
        """Wait for an expected event on orchestrator queue."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            with self._pending_lock:
                for idx, pending in enumerate(self._pending_events):
                    if pending.message_type in expected_types:
                        return self._pending_events.pop(idx)
            msg = self.bus.get_message(self.name, timeout=0.05)
            if msg is None:
                continue
            if msg.message_type == "HEARTBEAT":
                agent_name = msg.payload.get("agent")
                if agent_name in self._last_heartbeat_seen:
                    self._last_heartbeat_seen[agent_name] = time.time()
                    self.state.update_heartbeat(agent_name)
                continue
            if msg.message_type in expected_types:
                return msg
            with self._pending_lock:
                self._pending_events.append(msg)
        return None

    def _send_command_and_wait(
        self,
        recipient: str,
        command_type: str,
        payload: Dict,
        expected_types: set,
        timeout: float = 5.0
    ) -> Dict:
        """Command via bus, dispatch recipient queue, wait for completion event."""
        self.bus.publish(Message(
            sender=self.name,
            recipient=recipient,
            message_type=command_type,
            payload=payload,
            priority=1
        ))
        self._dispatch_agent_messages(recipient)
        response = self._wait_for_event(expected_types=expected_types, timeout=timeout)
        if response is None:
            raise TimeoutError(f"{recipient} did not emit {expected_types} in time")
        return response.payload

    def _send_command_no_wait(
        self,
        recipient: str,
        command_type: str,
        payload: Dict,
    ) -> None:
        """Command via bus, dispatch recipient queue, do not wait for completion."""
        self.bus.publish(Message(
            sender=self.name,
            recipient=recipient,
            message_type=command_type,
            payload=payload,
            priority=1
        ))
        self._dispatch_agent_messages(recipient)

    def _start_heartbeat_monitor(self):
        if self._heartbeat_thread and self._heartbeat_thread.is_alive():
            return
        self._heartbeat_stop.clear()
        self._heartbeat_thread = threading.Thread(
            target=self._heartbeat_loop, daemon=True
        )
        self._heartbeat_thread.start()

    def _heartbeat_loop(self):
        while not self._heartbeat_stop.is_set():
            for agent_name in self.agents:
                self.bus.publish(Message(
                    sender=self.name,
                    recipient=agent_name,
                    message_type="PING",
                    payload={"ts": time.time()},
                    priority=0
                ))
                self._dispatch_agent_messages(agent_name)

            # Drain orchestrator queue for heartbeat responses.
            end = time.time() + HEARTBEAT_TIMEOUT
            while time.time() < end:
                msg = self.bus.get_message(self.name, timeout=0.05)
                if msg is None:
                    continue
                if msg.message_type == "HEARTBEAT":
                    agent_name = msg.payload.get("agent")
                    if agent_name in self._last_heartbeat_seen:
                        self._last_heartbeat_seen[agent_name] = time.time()
                        self.state.update_heartbeat(agent_name)
                else:
                    with self._pending_lock:
                        self._pending_events.append(msg)

            now = time.time()
            for agent_name in self.agents:
                age = now - self._last_heartbeat_seen.get(agent_name, 0)
                if age > HEARTBEAT_TIMEOUT:
                    self._handle_agent_timeout(agent_name)
            time.sleep(HEARTBEAT_INTERVAL)

    def _handle_agent_timeout(self, agent_name: str):
        logger.error(f"Heartbeat timeout for {agent_name}")
        self.state.record_error(agent_name, "Heartbeat timeout")
        attempts = self._agent_retry_counts.get(agent_name, 0)
        if attempts < MAX_RETRY_ATTEMPTS:
            self._agent_retry_counts[agent_name] = attempts + 1
            delay = RETRY_BASE_DELAY * (2 ** attempts)
            self.state.transition_agent(agent_name, "ERROR")
            self.state.transition_agent(agent_name, "RETRY")
            logger.warning(f"Restarting {agent_name} attempt {attempts + 1}/{MAX_RETRY_ATTEMPTS}")
            time.sleep(delay)
            try:
                self.state.transition_agent(agent_name, "ERROR")
                self.state.transition_agent(agent_name, "IDLE")
                if self.agents[agent_name].initialize():
                    self._agent_retry_counts[agent_name] = 0
                    self._last_heartbeat_seen[agent_name] = time.time()
                    return
            except Exception as e:
                logger.error(f"Restart failed for {agent_name}: {e}")
        self.state.transition_agent(agent_name, "DEGRADED")
        self.state.transition_pipeline("DEGRADED")
        if agent_name in self._critical_agents:
            self.state.transition_pipeline("ERROR")

    def _append_cycle_trace(self, result: Dict, latency_ms: float):
        """Auditable per-cycle stage log for judges / exports."""
        det = result.get("detection", {})
        enc = result.get("encryption", {})
        tx = result.get("transmission", {})
        ver = result.get("verification", {})
        alert = det.get("alert_level", "SAFE")
        stages = [
            {
                "stage": "detection",
                "agent": "QMLAgent",
                "status": "error" if det.get("error") else "completed",
                "decision": alert,
                "next_step": "encryption" if alert != "SAFE" else "monitor_only",
            },
        ]
        if enc.get("skipped"):
            stages.append({
                "stage": "encryption",
                "agent": "PQCAgent",
                "status": "skipped",
                "decision": "N/A",
                "reason": enc.get("reason", ""),
                "next_step": "none",
            })
        else:
            stages.append({
                "stage": "encryption",
                "agent": "PQCAgent",
                "status": "error" if enc.get("error") else "completed",
                "decision": "encrypted_payload",
                "next_step": "qsdc_transmit",
            })
        if tx.get("skipped"):
            stages.append({
                "stage": "transmission",
                "agent": "QSDCAgent",
                "status": "skipped",
                "decision": "N/A",
                "reason": tx.get("reason", ""),
                "next_step": "none",
            })
        else:
            stages.append({
                "stage": "transmission",
                "agent": "QSDCAgent",
                "status": "error" if tx.get("error") else ("compromised" if tx.get("tampered") else "completed"),
                "decision": str(tx.get("decoded_bits", "")),
                "next_step": "verify",
            })
        if ver:
            stages.append({
                "stage": "verification",
                "agent": "Orchestrator",
                "status": str(ver.get("status", "")).lower() or "n/a",
                "decision": "match" if ver.get("match") else "mismatch",
                "next_step": "dashboard_update",
            })
        self._cycle_traces.append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "cycle": result.get("cycle"),
            "latency_ms": round(latency_ms, 2),
            "scenario": self._scenario_mode,
            "stages": stages,
        })

    def get_cycle_traces(self) -> List[Dict]:
        return list(self._cycle_traces)

    def run_single_cycle(
        self,
        qsdc_shots: int | None = None,
        include_qsdc_qasm: bool = False,
        dashboard_wait_timeout: float | None = 5.0,
    ) -> Dict:
        """Run one complete pipeline cycle."""
        self._cycle_count += 1
        self.state.transition_pipeline("PROCESSING")
        cycle_start = time.time()

        logger.info(f"\n{'─' * 50}")
        logger.info(f"  Pipeline Cycle #{self._cycle_count}")
        logger.info(f"{'─' * 50}")

        result = {
            "cycle": self._cycle_count,
            "detection": {},
            "encryption": {},
            "transmission": {},
            "verification": {},
        }

        logger.info("► Step 1: QML Threat Detection")
        try:
            detection = self._send_command_and_wait(
                recipient="QMLAgent",
                command_type="DETECT_THREAT",
                payload={"sample_index": None},
                expected_types={"DETECTION_COMPLETE"},
                timeout=10.0
            )
            result["detection"] = detection
        except Exception as e:
            logger.error(f"Detection failed: {e}")
            result["detection"] = {"error": str(e), "alert_level": "SAFE", "confidence": 0.0, "alert_bits": "00"}

        alert_level = result["detection"].get("alert_level", "SAFE")
        if alert_level == "SAFE":
            logger.info("  → No threat detected, skipping encryption")
            result["encryption"] = {"skipped": True, "reason": "SAFE alert", "metadata": {"encrypt_time": 0.0}}
            result["transmission"] = {"skipped": True, "reason": "SAFE alert", "transmission_time": 0.0}
            result["pipeline_flow"] = {
                "operational_state": "MONITOR_ONLY",
                "threat_escalation_required": False,
                "headline": "SAFE",
                "message": (
                    "Threat score verified as SAFE. Post-quantum encryption (PQC) "
                    "and quantum secure direct communication (QSDC) were not applied."
                ),
                "detail": "Monitor-only path — no cryptographic escalation on this cycle.",
                "policy_summary": (
                    "Operational state is SAFE: no post-quantum wrap or quantum "
                    "channel transfer is required for this cycle."
                ),
                "channel_characterization": (
                    "Control plane treats the session as calm; PQC and QSDC are "
                    "intentionally skipped to avoid unnecessary crypto and "
                    "simulation cost."
                ),
                "pqc_applied": False,
                "qsdc_applied": False,
                "show_pqc_diagram": False,
                "show_qsdc_circuit": False,
            }
            self._send_command_and_wait(
                recipient="MonitorAgent",
                command_type="UPDATE_DASHBOARD",
                payload={"pipeline_result": result},
                expected_types={"DASHBOARD_UPDATED"},
                timeout=5.0
            )
            self.state.transition_pipeline("READY")
            self._append_cycle_trace(result, (time.time() - cycle_start) * 1000)
            return result

        logger.info(f"► Step 2: PQC Encryption (Alert: {alert_level})")
        try:
            encrypted = self._send_command_and_wait(
                recipient="PQCAgent",
                command_type="ENCRYPT_ALERT",
                payload={"detection_result": result["detection"]},
                expected_types={"ENCRYPTION_COMPLETE"},
                timeout=10.0
            )
            result["encryption"] = encrypted
        except Exception as e:
            logger.error(f"Encryption failed: {e}")
            result["encryption"] = {"error": str(e), "fallback": True, "metadata": {"encrypt_time": 0.0}}

        logger.info("► Step 3: QSDC Quantum Transmission")
        try:
            if self._scenario_mode == "failure":
                raise RuntimeError("Failure demo mode: simulated QSDC pipeline failure")
            transmitted = self._send_command_and_wait(
                recipient="QSDCAgent",
                command_type="TRANSMIT_ALERT",
                payload={
                    "encrypted_package": result["encryption"],
                    "qsdc_shots": qsdc_shots,
                    "include_qasm": include_qsdc_qasm,
                },
                expected_types={"TRANSMISSION_COMPLETE", "CHANNEL_COMPROMISED"},
                timeout=10.0
            )
            if self._scenario_mode == "tamper":
                # Demo scenario: force mismatch to show compromise/tamper handling.
                bits = transmitted.get("decoded_bits", "00")
                transmitted["decoded_bits"] = "11" if bits != "11" else "00"
                transmitted["tampered"] = True
            result["transmission"] = transmitted
        except Exception as e:
            logger.error(f"Transmission failed: {e}")
            result["transmission"] = {"error": str(e), "success": False, "decoded_bits": "", "transmission_time": 0.0}

        logger.info("► Step 4: Verification & Dashboard Update")
        original_alert = result["detection"].get("alert_bits", "")
        decoded_alert = result["transmission"].get("decoded_bits", "")
        if original_alert == decoded_alert:
            result["verification"] = {
                "match": True,
                "status": "VERIFIED",
                "message": f"Alert {alert_level} verified via quantum channel"
            }
            logger.info(f"  ✓ Alert verified: {alert_level}")
        else:
            result["verification"] = {
                "match": False,
                "status": "MISMATCH",
                "original": original_alert,
                "decoded": decoded_alert,
                "message": "QUANTUM CHANNEL MAY BE COMPROMISED"
            }
            logger.warning(f"  ✗ MISMATCH: sent {original_alert}, received {decoded_alert}")
            self.bus.publish(Message(
                sender=self.name,
                recipient="MonitorAgent",
                message_type="ALERT_TAMPERED",
                payload={"original": original_alert, "decoded": decoded_alert},
                priority=2
            ))

        # Must attach pipeline_flow BEFORE MonitorAgent update (dashboard uses flags + diagram text).
        cq = result["transmission"].get("channel_quality") or {}
        if isinstance(cq, dict):
            ch_qual = cq.get("quality", "UNKNOWN")
            ch_comp = bool(cq.get("compromised"))
        else:
            ch_qual, ch_comp = "UNKNOWN", False
        result["pipeline_flow"] = {
            "operational_state": "THREAT_ESCALATION",
            "threat_escalation_required": True,
            "headline": f"Non-SAFE — {alert_level}",
            "message": (
                "PQC and QSDC were applied: the alert was protected with "
                "post-quantum cryptography, then transmitted on the QSDC "
                "(superdense coding) quantum path."
            ),
            "detail": (
                f"Quantum channel quality: {ch_qual}. "
                + (
                    "Elevated error — treat channel as not safe; check verification."
                    if ch_comp
                    else "Within configured demo fidelity band."
                )
            ),
            "policy_summary": (
                f"Non-SAFE alert ({alert_level}): PQC wraps the payload; QSDC "
                "carries the alert symbol over the simulated entanglement-assisted channel."
            ),
            "channel_characterization": (
                f"Quantum channel quality after transmission: {ch_qual}. "
                + (
                    "Channel metrics indicate elevated error — treat as not safe "
                    "for trusted quantum transfer; verification compares sent vs "
                    "decoded bits."
                    if ch_comp
                    else "Channel within configured fidelity band for this demo."
                )
            ),
            "pqc_applied": not bool(result["encryption"].get("skipped")),
            "qsdc_applied": not bool(result["transmission"].get("skipped")),
            "show_pqc_diagram": True,
            "show_qsdc_circuit": True,
        }

        if dashboard_wait_timeout is None:
            dashboard_wait_timeout = 5.0

        if float(dashboard_wait_timeout) <= 0.0:
            self._send_command_no_wait(
                recipient="MonitorAgent",
                command_type="UPDATE_DASHBOARD",
                payload={"pipeline_result": result},
            )
        else:
            self._send_command_and_wait(
                recipient="MonitorAgent",
                command_type="UPDATE_DASHBOARD",
                payload={"pipeline_result": result},
                expected_types={"DASHBOARD_UPDATED"},
                timeout=float(dashboard_wait_timeout),
            )

        cycle_time = time.time() - cycle_start
        logger.info(f"  Cycle #{self._cycle_count} complete | Total: {cycle_time * 1000:.0f}ms")
        self.state.transition_pipeline("READY")
        self._append_cycle_trace(result, cycle_time * 1000)
        return result

    def run_batch_cycles(
        self,
        cycles: int,
        qsdc_shots: int | None = None,
        include_qsdc_qasm: bool = False,
    ) -> Dict:
        """
        Run multiple cycles back-to-back and return timing summary.
        Avoids per-request overhead from frontend loops.
        """
        n = int(cycles)
        if n < 1:
            return {"requested": 0, "completed": 0, "total_ms": 0.0, "avg_ms": 0.0}

        start = time.time()
        completed = 0
        for _ in range(n):
            self.run_single_cycle(
                qsdc_shots=qsdc_shots,
                include_qsdc_qasm=include_qsdc_qasm,
                dashboard_wait_timeout=0.0,
            )
            completed += 1
        total_ms = (time.time() - start) * 1000.0
        avg_ms = total_ms / completed if completed else 0.0
        return {
            "requested": n,
            "completed": completed,
            "total_ms": round(total_ms, 2),
            "avg_ms": round(avg_ms, 2),
        }

    def run_pipeline(self, n_cycles: int = 10, interval: float = None):
        """
        Run the continuous monitoring pipeline.
        
        Args:
            n_cycles: Number of cycles to run (0 = infinite)
            interval: Seconds between cycles
        """
        interval = interval or MONITORING_INTERVAL
        self._running = True
        self._start_heartbeat_monitor()

        logger.info("=" * 60)
        logger.info("  PHASE 2: Continuous Monitoring")
        logger.info(f"  Cycles: {n_cycles or '∞'} | Interval: {interval}s")
        logger.info("=" * 60)

        cycles_run = 0
        while self._running:
            if n_cycles > 0 and cycles_run >= n_cycles:
                break

            try:
                self.run_single_cycle()
                cycles_run += 1

                if n_cycles > 0 and cycles_run >= n_cycles:
                    break

                time.sleep(interval)

            except KeyboardInterrupt:
                logger.info("Pipeline interrupted by user")
                break
            except Exception as e:
                logger.error(f"Pipeline error: {e}")
                self.state.transition_pipeline("ERROR")
                # Retry after delay
                time.sleep(RETRY_BASE_DELAY)
                self.state.transition_pipeline("READY")

        self._running = False
        self.shutdown()

    def shutdown(self):
        """Gracefully shutdown all agents."""
        logger.info("=" * 60)
        logger.info("  SHUTTING DOWN")
        logger.info("=" * 60)

        self._running = False
        self._heartbeat_stop.set()
        if self._heartbeat_thread and self._heartbeat_thread.is_alive():
            self._heartbeat_thread.join(timeout=1.0)

        # Print report
        report = self.monitor.generate_report()
        print(report)

        # Export metrics
        self.monitor.export_metrics_csv()

        self.state.transition_pipeline("SHUTDOWN")
        logger.info("SECUREQ shutdown complete")

    def get_status(self) -> Dict:
        """Get full system status."""
        return {
            "session_id": self.session_id,
            "pipeline_state": self.state.get_pipeline_state(),
            "cycles_completed": self._cycle_count,
            "scenario_mode": self._scenario_mode,
            "strict_demo_mode": self._strict_demo_mode,
            "agents": {
                name: {
                    "state": self.state.get_agent_state(name),
                    "metrics": agent.get_metrics(),
                }
                for name, agent in self.agents.items()
            },
        }

    def set_demo_scenario(self, mode: str):
        """Set demo scenario mode: normal, tamper, failure."""
        allowed = {"normal", "tamper", "failure"}
        if mode not in allowed:
            raise ValueError(f"Invalid mode {mode}. Choose from {sorted(allowed)}")
        self._scenario_mode = mode
        logger.info(f"Demo scenario mode set to: {mode}")

    def set_strict_demo_mode(self, enabled: bool):
        """Enable/disable strict accuracy guard at orchestrator level."""
        self.qml.set_strict_demo_mode(enabled)
        self._strict_demo_mode = bool(enabled)
        logger.info(f"Orchestrator strict demo mode set to: {self._strict_demo_mode}")

    def start_live_loop(self, interval_seconds: float = 5.0):
        """Start autonomous cycle execution loop for dashboard live mode."""
        if self._live_thread and self._live_thread.is_alive():
            return
        self._live_stop.clear()
        self._start_heartbeat_monitor()

        def _loop():
            while not self._live_stop.is_set():
                try:
                    self.run_single_cycle()
                except Exception as e:
                    logger.error(f"Live loop cycle error: {e}")
                time.sleep(max(0.5, float(interval_seconds)))

        self._live_thread = threading.Thread(target=_loop, daemon=True)
        self._live_thread.start()

    def stop_live_loop(self):
        """Stop autonomous cycle execution loop."""
        self._live_stop.set()
        if self._live_thread and self._live_thread.is_alive():
            self._live_thread.join(timeout=1.0)

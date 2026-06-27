"""
SECUREQ State Manager
Agent and pipeline state machine management.
"""
import time
import threading
from typing import Dict, Optional
from dataclasses import dataclass, field

from core.config import AGENT_STATES, PIPELINE_STATES
from core.logger import get_logger

logger = get_logger("StateManager")


# Valid state transitions
AGENT_TRANSITIONS = {
    "IDLE":         ["INITIALIZING"],
    "INITIALIZING": ["READY", "ERROR"],
    "READY":        ["PROCESSING", "ERROR"],
    "PROCESSING":   ["COMPLETED", "ERROR"],
    "COMPLETED":    ["READY", "PROCESSING", "IDLE"],
    "ERROR":        ["RETRY", "DEGRADED", "IDLE"],
    "RETRY":        ["READY", "PROCESSING", "ERROR", "DEGRADED"],
    "DEGRADED":     ["RECOVERING", "ERROR", "IDLE"],
    "RECOVERING":   ["READY", "ERROR"],
}

PIPELINE_TRANSITIONS = {
    "INIT":       ["READY", "ERROR"],
    "READY":      ["PROCESSING", "DEGRADED", "ERROR", "SHUTDOWN"],
    "PROCESSING": ["READY", "DEGRADED", "ERROR", "SHUTDOWN"],
    "DEGRADED":   ["PROCESSING", "ERROR", "SHUTDOWN"],
    "ERROR":      ["INIT", "SHUTDOWN"],
    "SHUTDOWN":   [],
}


@dataclass
class AgentState:
    """Track individual agent state."""
    name: str
    state: str = "IDLE"
    last_heartbeat: float = field(default_factory=time.time)
    error_count: int = 0
    last_error: Optional[str] = None
    metadata: Dict = field(default_factory=dict)


class StateManager:
    """Manages state for all agents and the pipeline."""

    def __init__(self):
        self._agents: Dict[str, AgentState] = {}
        self._pipeline_state: str = "INIT"
        self._lock = threading.Lock()
        self._state_history = []
        logger.info("StateManager initialized")

    def register_agent(self, name: str, metadata: Dict = None):
        """Register an agent in the state manager."""
        with self._lock:
            self._agents[name] = AgentState(
                name=name,
                metadata=metadata or {}
            )
            logger.info(f"Agent state registered: {name}")

    def transition_agent(self, name: str, new_state: str) -> bool:
        """Transition an agent to a new state if valid."""
        with self._lock:
            if name not in self._agents:
                logger.error(f"Agent not found: {name}")
                return False

            agent = self._agents[name]
            current = agent.state

            if new_state not in AGENT_TRANSITIONS.get(current, []):
                logger.warning(
                    f"Invalid transition for {name}: "
                    f"{current} → {new_state}"
                )
                return False

            agent.state = new_state
            self._state_history.append({
                "type": "agent",
                "name": name,
                "from": current,
                "to": new_state,
                "time": time.time()
            })
            logger.info(f"Agent {name}: {current} → {new_state}")
            return True

    def transition_pipeline(self, new_state: str) -> bool:
        """Transition the pipeline to a new state if valid."""
        with self._lock:
            current = self._pipeline_state

            if new_state not in PIPELINE_TRANSITIONS.get(current, []):
                logger.warning(
                    f"Invalid pipeline transition: {current} → {new_state}"
                )
                return False

            self._pipeline_state = new_state
            self._state_history.append({
                "type": "pipeline",
                "from": current,
                "to": new_state,
                "time": time.time()
            })
            logger.info(f"Pipeline: {current} → {new_state}")
            return True

    def get_agent_state(self, name: str) -> Optional[str]:
        """Get current state of an agent."""
        if name in self._agents:
            return self._agents[name].state
        return None

    def get_pipeline_state(self) -> str:
        """Get current pipeline state."""
        return self._pipeline_state

    def update_heartbeat(self, name: str):
        """Update agent heartbeat timestamp."""
        with self._lock:
            if name in self._agents:
                self._agents[name].last_heartbeat = time.time()

    def record_error(self, name: str, error_msg: str):
        """Record an error for an agent."""
        with self._lock:
            if name in self._agents:
                self._agents[name].error_count += 1
                self._agents[name].last_error = error_msg

    def get_all_agent_states(self) -> Dict[str, dict]:
        """Get status of all agents for dashboard."""
        with self._lock:
            result = {}
            for name, agent in self._agents.items():
                result[name] = {
                    "state": agent.state,
                    "last_heartbeat": agent.last_heartbeat,
                    "error_count": agent.error_count,
                    "last_error": agent.last_error,
                }
            return result

    def get_state_history(self) -> list:
        """Get state transition history."""
        with self._lock:
            return list(self._state_history)

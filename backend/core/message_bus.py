"""
SECUREQ Message Bus
Publish-subscribe message routing between agents via the Orchestrator.
"""
import uuid
import time
import queue
import threading
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from core.logger import get_logger

logger = get_logger("MessageBus")


@dataclass
class Message:
    """Standard message format for inter-agent communication."""
    message_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    timestamp: float = field(default_factory=time.time)
    sender: str = ""
    recipient: str = ""
    message_type: str = ""      # e.g. DETECTION_COMPLETE, ENCRYPT_ALERT
    payload: Dict[str, Any] = field(default_factory=dict)
    priority: int = 0           # 0=normal, 1=high, 2=critical

    def to_dict(self) -> dict:
        return {
            "message_id": self.message_id,
            "timestamp": self.timestamp,
            "sender": self.sender,
            "recipient": self.recipient,
            "message_type": self.message_type,
            "payload": self.payload,
            "priority": self.priority,
        }


class MessageBus:
    """
    Central message bus for agent communication.
    Supports publish-subscribe pattern with message queues per agent.
    """

    def __init__(self):
        self._queues: Dict[str, queue.PriorityQueue] = {}
        self._subscribers: Dict[str, List[Callable]] = {}
        self._global_subscribers: List[Callable] = []
        self._message_log: List[Message] = []
        self._lock = threading.Lock()
        logger.info("MessageBus initialized")

    def register_agent(self, agent_name: str):
        """Register an agent with its own message queue."""
        with self._lock:
            if agent_name not in self._queues:
                self._queues[agent_name] = queue.PriorityQueue()
                self._subscribers[agent_name] = []
                logger.info(f"Agent registered: {agent_name}")

    def subscribe(self, agent_name: str, callback: Callable):
        """Subscribe an agent callback to receive messages."""
        with self._lock:
            if agent_name in self._subscribers:
                self._subscribers[agent_name].append(callback)

    def subscribe_all(self, callback: Callable):
        """Subscribe callback to all published messages."""
        with self._lock:
            self._global_subscribers.append(callback)

    def publish(self, message: Message):
        """Publish a message to a specific recipient or broadcast."""
        with self._lock:
            self._message_log.append(message)

        recipient = message.recipient

        if recipient and recipient in self._queues:
            # Direct message to specific agent
            priority_val = -message.priority  # Higher priority = lower number
            self._queues[recipient].put((priority_val, time.time(), message))
            logger.debug(
                f"Message {message.message_id}: "
                f"{message.sender} → {recipient} [{message.message_type}]"
            )
        elif not recipient:
            # Broadcast to all agents
            for name, q in self._queues.items():
                if name != message.sender:
                    priority_val = -message.priority
                    q.put((priority_val, time.time(), message))

        # Notify subscribers
        if recipient in self._subscribers:
            for callback in self._subscribers[recipient]:
                try:
                    callback(message)
                except Exception as e:
                    logger.error(f"Subscriber callback error: {e}")
        for callback in self._global_subscribers:
            try:
                callback(message)
            except Exception as e:
                logger.error(f"Global subscriber callback error: {e}")

    def get_message(self, agent_name: str,
                    timeout: float = 0.1) -> Optional[Message]:
        """Get next message from an agent's queue."""
        if agent_name not in self._queues:
            return None
        try:
            _, _, message = self._queues[agent_name].get(timeout=timeout)
            return message
        except queue.Empty:
            return None

    def get_message_log(self) -> List[dict]:
        """Get all messages as a list of dicts for dashboard."""
        with self._lock:
            return [m.to_dict() for m in self._message_log]

    def clear(self):
        """Clear all queues and message log."""
        with self._lock:
            for q in self._queues.values():
                while not q.empty():
                    try:
                        q.get_nowait()
                    except queue.Empty:
                        break
            self._message_log.clear()

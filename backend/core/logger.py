"""
SECUREQ Structured Logger
JSON-formatted logging with rotating file handler.
"""
import os
import json
import logging
import logging.handlers
from datetime import datetime, timezone

from core.config import LOGS_DIR


class JSONFormatter(logging.Formatter):
    """Format log records as JSON for structured logging."""

    def format(self, record):
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        if hasattr(record, 'agent'):
            log_entry['agent'] = record.agent
        if hasattr(record, 'session_id'):
            log_entry['session_id'] = record.session_id
        if hasattr(record, 'event_type'):
            log_entry['event_type'] = record.event_type
        if record.exc_info:
            log_entry['exception'] = self.formatException(record.exc_info)
        return json.dumps(log_entry)


def get_logger(name: str, level: int = logging.DEBUG) -> logging.Logger:
    """Create a logger with both console and rotating file handlers."""
    logger = logging.getLogger(name)

    if logger.handlers:
        return logger

    logger.setLevel(level)

    # Console handler with readable format
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_fmt = logging.Formatter(
        "%(asctime)s │ %(levelname)-8s │ %(name)-20s │ %(message)s",
        datefmt="%H:%M:%S"
    )
    console_handler.setFormatter(console_fmt)
    logger.addHandler(console_handler)

    # Rotating file handler with JSON format
    log_file = os.path.join(LOGS_DIR, "shield.log")
    file_handler = logging.handlers.RotatingFileHandler(
        log_file, maxBytes=10 * 1024 * 1024, backupCount=3  # 10 MB
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(JSONFormatter())
    logger.addHandler(file_handler)

    return logger


def log_event(logger: logging.Logger, event_type: str, message: str,
              agent: str = None, session_id: str = None, **kwargs):
    """Log a structured event with extra metadata."""
    extra = {'event_type': event_type}
    if agent:
        extra['agent'] = agent
    if session_id:
        extra['session_id'] = session_id
    logger.info(message, extra=extra)

import logging
import os
from typing import Any, Dict

import structlog

SENSITIVE_KEYS = {"email", "name", "phone", "ssn"}

def mask_value(key: str, value: Any) -> Any:
    if value is None:
        return value
    if key in SENSITIVE_KEYS:
        return "***masked***"
    if isinstance(value, dict):
        return {k: mask_value(k, v) for k, v in value.items()}
    return value


def masking_processor(logger, method_name, event_dict):
    return {k: mask_value(k, v) for k, v in event_dict.items()}


def configure_logging(log_path: str = None):
    if log_path is None:
        log_path = os.path.join(os.getcwd(), "logs", "log_post.txt")

    os.makedirs(os.path.dirname(log_path), exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s",
        handlers=[logging.FileHandler(log_path), logging.StreamHandler()],
    )

    structlog.configure(
        processors=[
            masking_processor,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            structlog.processors.EventRenamer("event"),
            structlog.processors.JSONRenderer(),
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str = __name__):
    return structlog.get_logger(name)

import logging
import json

class JsonFormatter(logging.Formatter):
    def format(self, record):
        payload = {
            "ts": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "msg": record.getMessage(),
        }
        # Merge extra fields if present
        if hasattr(record, 'extra'):
            payload.update(record.extra)

        return json.dumps(payload)

def setup_logging():
    logger = logging.getLogger('appointment_service')
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG)
    return logger

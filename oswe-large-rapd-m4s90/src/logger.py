import json
import time
from typing import Optional, Dict

LOG_FILE = None  # set by caller

def configure_log_file(path: str):
    global LOG_FILE
    LOG_FILE = path


def log(level: str, event: str, request_id: str, appointment_id: Optional[str] = None, idempotency_key: Optional[str] = None, msg: str = "", **fields):
    record = {
        "ts": time.time(),
        "level": level,
        "event": event,
        "request_id": request_id,
        "appointment_id": appointment_id,
        "idempotency_key": idempotency_key,
        "message": msg,
        **_mask_sensitive(fields),
    }
    line = json.dumps(record)
    if LOG_FILE:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    else:
        print(line)


def _mask_sensitive(fields: Dict):
    masked = {}
    for k, v in fields.items():
        if "token" in k or "secret" in k or "password" in k:
            masked[k] = "***"
        else:
            masked[k] = v
    return masked

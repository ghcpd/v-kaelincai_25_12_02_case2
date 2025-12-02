import json
from dataclasses import dataclass, asdict, field
from typing import Dict


@dataclass
class Metrics:
    success_count: int = 0
    failure_count: int = 0
    retries: int = 0
    idempotent_hits: int = 0

    def to_json(self):
        return json.dumps(asdict(self), indent=2)


class MetricsRecorder:
    def __init__(self):
        self.metrics = Metrics()

    def record_success(self):
        self.metrics.success_count += 1

    def record_failure(self):
        self.metrics.failure_count += 1

    def record_retry(self):
        self.metrics.retries += 1

    def record_idempotent_hit(self):
        self.metrics.idempotent_hits += 1

    def dump(self, path: str):
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.metrics.to_json())

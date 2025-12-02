import json
import os
import sys
from datetime import datetime
from pathlib import Path

import pytest


class Collector:
    def __init__(self):
        self.results = []

    def pytest_runtest_logreport(self, report):
        if report.when == "call":
            self.results.append({
                "nodeid": report.nodeid,
                "outcome": report.outcome,
                "duration": report.duration,
            })


def main():
    # assume issue_project directory relative to this script
    here = Path(__file__).resolve().parent
    legacy_root = here.parent.parent / "issue_project"
    os.chdir(legacy_root)
    collector = Collector()
    ret = pytest.main(["tests/test_regression.py", "-q"], plugins=[collector])
    total = len(collector.results)
    passed = sum(1 for r in collector.results if r["outcome"] == "passed")
    failed = sum(1 for r in collector.results if r["outcome"] == "failed")
    durations = [r["duration"] for r in collector.results]

    def percentile(data, p):
        if not data:
            return 0
        data_sorted = sorted(data)
        k = (len(data_sorted) - 1) * (p / 100.0)
        f = int(k)
        c = min(f + 1, len(data_sorted) - 1)
        if f == c:
            return data_sorted[int(k)]
        d0 = data_sorted[f] * (c - k)
        d1 = data_sorted[c] * (k - f)
        return d0 + d1

    aggregated = {
        "total": total,
        "passed": passed,
        "failed": failed,
        "exit_code": ret,
        "success_rate": passed / total if total else 0,
        "latency_ms_p50": percentile(durations, 50) * 1000,
        "latency_ms_p95": percentile(durations, 95) * 1000,
        "timestamp": datetime.utcnow().isoformat(),
    }

    results_path = here / "results" / "results_pre.json"
    results_path.parent.mkdir(parents=True, exist_ok=True)
    with results_path.open("w", encoding="utf-8") as f:
        json.dump({"results": collector.results, "aggregated": aggregated}, f, indent=2)

    print(json.dumps(aggregated, indent=2))


if __name__ == "__main__":
    main()

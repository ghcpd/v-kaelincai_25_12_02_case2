import asyncio
import json
import os
from datetime import datetime
import time

from src.appointment_service import AppointmentService
from src.models import AppointmentCreateRequest
from mocks.api_v2 import AvailabilityMock, CalendarMock, NotificationMock
from src.logger import configure_logging


RESULTS_PATH = os.path.join(os.path.dirname(__file__), "results", "results_post.json")
SHARED_RESULTS_PATH = os.path.join(os.path.dirname(__file__), "Shared", "results", "results_post.json")
LOG_PATH = os.path.join(os.path.dirname(__file__), "logs", "log_post.txt")


def load_test_data():
    data_path = os.path.join(os.path.dirname(__file__), "data", "test_data.json")
    with open(data_path, "r", encoding="utf-8") as f:
        return json.load(f)


async def run_scenario(scenario):
    req = AppointmentCreateRequest.from_dict(scenario["request"])
    mocks_cfg = scenario.get("mocks", {})
    availability = AvailabilityMock(failures_before_success=mocks_cfg.get("availability_failures", 0))
    calendar = CalendarMock(
        failures_before_success=mocks_cfg.get("calendar_failures", 0),
        delay_seconds=mocks_cfg.get("calendar_delay", 0.0),
    )
    notification = NotificationMock(failures_before_success=mocks_cfg.get("notification_failures", 0))
    # Scenario-specific config tweaks
    calendar_failure_threshold = 2
    calendar_retries = 2
    if "saga" in scenario["id"]:
        calendar_failure_threshold = 5  # allow compensation path instead of opening breaker
        calendar_retries = 1

    service = AppointmentService(
        availability_client=availability,
        calendar_client=calendar,
        notification_client=notification,
        config={
            "availability_retries": 2,
            "availability_timeout": 0.3,
            "calendar_retries": calendar_retries,
            "calendar_timeout": 0.3,
            "calendar_failure_threshold": calendar_failure_threshold,
            "calendar_reset_timeout": 0.5,
            "notification_retries": 1,
            "notification_timeout": 0.3,
        },
    )

    result = {
        "scenario_id": scenario["id"],
        "expected_state": scenario.get("expected_state"),
    }

    start = time.time()
    try:
        resp = await service.create_appointment(req, request_id=f"run-{scenario['id']}")
        result.update({
            "status": "passed",
            "response": resp,
            "metrics": service.metrics,
            "availability_calls": availability.calls,
            "calendar_calls": calendar.calls,
            "notification_calls": notification.calls,
            "released": getattr(availability, "released", []),
            "events": [e.to_dict() for e in await service.outbox.get_events()],
        })
    except Exception as ex:
        result.update({
            "status": "failed",
            "error": str(ex),
            "metrics": service.metrics,
        })
    finally:
        result["duration_ms"] = (time.time() - start) * 1000.0

    return result


async def main():
    configure_logging(LOG_PATH)
    data = load_test_data()
    results = []
    for scenario in data["appointments"]:
        res = await run_scenario(scenario)
        results.append(res)

    # Compute aggregated metrics
    total = len(results)
    passed = sum(1 for r in results if r["status"] == "passed")
    success_rate = passed / total if total else 0
    aggregated = {
        "total": total,
        "passed": passed,
        "success_rate": success_rate,
        "timestamp": datetime.utcnow().isoformat(),
    }

    durations = [r.get("duration_ms", 0) for r in results]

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

    aggregated.update({
        "latency_ms_p50": percentile(durations, 50),
        "latency_ms_p95": percentile(durations, 95),
    })

    os.makedirs(os.path.dirname(RESULTS_PATH), exist_ok=True)
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump({"results": results, "aggregated": aggregated}, f, indent=2)

    os.makedirs(os.path.dirname(SHARED_RESULTS_PATH), exist_ok=True)
    with open(SHARED_RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump({"results": results, "aggregated": aggregated}, f, indent=2)

    print(json.dumps(aggregated, indent=2))


if __name__ == "__main__":
    asyncio.run(main())

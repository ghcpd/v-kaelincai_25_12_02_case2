# Appointment Booking Greenfield (v2)

## Overview
A reference implementation demonstrating reliable appointment booking with idempotency, retries with backoff, circuit breaker, compensation (Saga/outbox), structured logging, and auditability.

## Structure
```
oswe-large-rapd-m4s90/
├── src/
│   ├── domain.py
│   ├── services.py
│   ├── idempotency.py
│   ├── outbox.py
│   ├── logger.py
│   └── metrics.py
├── mocks/
│   ├── availability.py
│   ├── notification.py
│   └── payment.py
├── data/
│   └── test_data.json
├── tests/
│   └── test_post_change.py
├── logs/
│   └── log_post.txt (generated)
├── results/
│   └── results_post.json (generated)
├── requirements.txt
├── setup.sh
├── run_tests.sh
└── Shared/
    ├── test_data.json
    ├── run_all.sh
    ├── compare_report.md
    └── results/
        ├── results_pre.json
        ├── results_post.json
        └── aggregated_metrics.json
```

## How to run
```bash
./setup.sh
./run_tests.sh
```

Artifacts:
- `logs/log_post.txt`: structured JSON lines
- `results/results_post.json`: aggregated metrics

## Rollout & Interpretation
- Use idempotency key per client request
- Circuit breaker guards availability service
- Outbox ensures downstream delivery of events
- Compensation releases slot on notification failure
- Tests cover happy path, idempotency, retries, timeouts/circuit-breaking, compensation

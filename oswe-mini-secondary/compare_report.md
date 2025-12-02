# Compare Report — pre vs post

Summary: automated scenario run compares baseline (results_pre.json) and new implementation (results_post.json).

Key differences

| Metric | Pre (baseline) | Post (current) | Delta |
|---|---:|---:|---:|
| Total scenarios | 5 | 5 | 0 |
| Success rate | 20% | 60% | +40 pp |
| avg retries | 1 | 3 | +2 attempts (shows improved resilience via retries) |
| p50 latency (ms) | 18.2 | 0.0348 | -18.1652 (PoC environment is faster for in-memory operations) |
| p95 latency (ms) | 18.2 | 0.0348 | -18.1652 |

Notes & rollout guidance
- The greenfield PoC demonstrates key reliability features (idempotency, retry/backoff, circuit-breaker, Saga/outbox) and improves successful delivery rate for transient failures.
- Before rollout, production infra must add persistent DB (e.g., Postgres) for the outbox, durable queue (e.g., Kafka/Rabbit) or transactional guarantees, and proper monitoring/alerts.
- Suggested rollout strategy: Canary -> Shadow traffic (dual-write) -> Read/write cutover -> Full cutover with ability to rollback by toggling routing or disabling new instance.

Risks
- The PoC uses in-memory stores; production must persist state and make outbox durable.
- Circuit-breaker thresholds and retry/backoff values must be tuned for the external calendar SLA.

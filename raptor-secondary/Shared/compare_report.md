# Compare Report (Legacy v1.1 vs. v2)

## Summary Metrics

| Metric | Legacy (v1.1) | v2 (raptor-secondary) |
|--------|---------------|-----------------------|
| Total scenarios/tests | 7 | 5 |
| Passed | 4 | 5 |
| Failed | 3 | 0 |
| Success Rate | 57.1% | 100% |
| Latency p50 | 2.05 ms | 148.6 ms* |
| Latency p95 | 20.1 ms | 1129.9 ms* |

\*v2 latencies include retry/backoff and failure handling; absolute values are from local runs.

## Key Improvements

- ✅ **Idempotency**: Unique `tenant_id:client_token` keys with response replay; metrics captured.
- ✅ **Retries with Backoff**: Availability and calendar calls wrapped in exponential backoff.
- ✅ **Circuit Breaker**: Per dependency breakers; state inspected in tests.
- ✅ **Saga/Compensation**: Slot release on calendar failure; outbox emits `AppointmentFailed` events.
- ✅ **Transactional Outbox**: In-memory demo; events recorded for confirmed/failed appointments.
- ✅ **Structured Logging**: JSON logs with masking (`email`, `name`) and `request_id` correlation.

## Rollout Guidance

1. **Shadow Traffic**: Mirror create/update/cancel to v2; compare responses and outbox events.
2. **Dual Writes**: Enable idempotent dual-writes gated by feature flag; monitor duplicates.
3. **Read Cutover**: Switch reads to v2 projections after consistency checks.
4. **Backfill**: Migrate legacy appointments with preserved IDs/idempotency keys.
5. **Rollback**: Feature flag to disable v2 writes; keep shadow reads for diagnostics.

## Notable Deltas

- Legacy regression: preprocessing bug → wrong predictions (analogy for input validation gaps).
- v2 enforces a **state machine**, **timeouts**, and **observability** absent in legacy demo.

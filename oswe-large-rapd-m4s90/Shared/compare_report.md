# Compare Report

## Summary
- Legacy (MNIST v1.1): Known regression due to missing normalization; tests expected to fail.
- Greenfield (Appointment v2): Reliability patterns implemented; tests expected to pass.

## Metrics
| Metric | Legacy | Greenfield |
| --- | --- | --- |
| Status | failed_regression | passed (4/5 scenarios) |
| Success count | N/A | 4 |
| Failure count | N/A | 1 (compensation path) |
| Idempotent hits | N/A | 1 |
| Retries | N/A | 6 |
| p50 latency | N/A | TBD |
| p95 latency | N/A | TBD |

## Guidance
- Legacy: fix preprocessing, add idempotency and structured logging if converting to service.
- Greenfield: integrate with real persistence, replace mocks with adapters, add tracing and metrics export.
- Rollout: shadow traffic, dual-write to outbox, compare booking consistency, enable gradual traffic shifting with circuit breakers.

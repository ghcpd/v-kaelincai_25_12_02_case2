# Clarifications & Assumptions

## Missing Data / Assumptions
1. **Domain mismatch**: Legacy code is an MNIST classifier; target domain is an appointment lifecycle service. Assumption: we are designing a scheduling/appointment management platform with create/update/cancel, provider availability, customer booking, and notifications.
2. **Traffic patterns**: Unknown QPS, peak/off-peak behavior, and concurrency. Assumption: design for bursty traffic (p95 10x p50) with autoscaling and backpressure.
3. **SLOs/SLA**: Not provided. Assumption: p95 end-to-end booking latency < 500 ms; availability ≥ 99.9%.
4. **Data model**: No DB schema shared. Assumption: appointments stored in a relational DB (PostgreSQL) with append-only event log and transactional outbox; optionally cached (Redis) for idempotency and hot reads.
5. **External dependencies**: Unknown calendar/notification providers. Assumption: integrate with external Calendar API (`/api/v2/calendar` mock) and Notification service; both can fail, be slow, or return duplicates.
6. **Security/compliance**: No requirements given. Assumption: PII present; require encryption in transit (TLS), field-level masking in logs, RBAC/service accounts, audit trails, GDPR/CCPA-ready deletion.
7. **Observability**: No logging/metrics/traces standards provided. Assumption: adopt structured logging (JSON) with `request_id`, `appointment_id`, masked sensitive fields; metrics via Prometheus; tracing via OpenTelemetry.
8. **Migration constraints**: No cutover plan specified. Assumption: allow shadow traffic/dual writes, read cutover with feature flag, backfill from legacy store.
9. **Cost constraints**: Not specified. Assumption: optimize for reliability first, cost-awareness via autoscaling and storage tiering.

## Collection Checklist
- **Code**: Complete legacy service code, config, deploy manifests.
- **Tests**: Existing integration/contract tests; record of flaky tests.
- **Data**: DB schema, sample anonymized snapshots, migration scripts.
- **Traffic**: Recent traffic logs, peak/off-peak metrics, error rates, retry counts.
- **Infra**: Topology diagrams, scaling policies, circuit breaker settings, timeouts.
- **Observability**: Log formats, dashboards, alert rules, SLIs/SLOs.
- **Security**: AuthN/Z model, secrets management, audit logs, compliance docs.
- **Runbooks**: Incident postmortems, on-call playbooks, rollback procedures.
- **Dependencies**: Third-party API contracts, rate limits, sandbox credentials.

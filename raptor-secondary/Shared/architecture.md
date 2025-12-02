# Greenfield Architecture (Appointment Lifecycle Service)

## Capability Boundaries / Services
- **API Gateway**: Authn/Authz, request validation, rate limiting, tracing.
- **Appointment Service**: Orchestrates create/update/cancel/reschedule; enforces state machine and idempotency; owns appointment write model.
- **Availability Service**: Manages provider schedules, slots, business rules.
- **Notification Service** (integration): Sends confirmations/reminders via external provider.
- **Outbox/Events Service**: Transactional outbox + event publisher (Kafka/SQS) for downstream consumers (billing, analytics, CRM).
- **Query/Read Model**: Denormalized projections (Elasticsearch/Read DB) for fast queries; updated via events.
- **Identity/RBAC**: Tenant-aware access controls; service-to-service auth.

## Unified Appointment State Machine
```
[init]
  -> REQUESTED (idempotent create)
  -> RESERVED (slot tentatively held; TTL)
  -> CONFIRMED (slot committed; payment optional)
  -> IN_PROGRESS (appointment started)
  -> COMPLETED
  -> CANCELLED (with reason codes)
  -> FAILED (terminal error)

Crash/timeout points:
- Transition to RESERVED (external availability hold)
- Transition to CONFIRMED (external calendar write)
- Notifications (external provider)

Idempotency: key = hash(tenant_id, user_id, client_token, operation, slot_id, start_at)
```

## Resiliency Patterns
- **Idempotency Store**: Write-once tokens with response replay; TTL aligned to business SLA.
- **Retries + Backoff**: Exponential backoff (jitter), max attempts configurable per dependency.
- **Circuit Breakers**: Per dependency (Availability API, Calendar API, Notification API) with open/half-open states.
- **Timeouts**: End-to-end deadline propagated via `request_id` and `x-deadline-ms` header; internal timeouts per hop.
- **Compensation (Saga)**: 
  - On failure after RESERVED, release slot (compensating action).
  - After CONFIRMED, cancel calendar entry and emit `AppointmentCancelled` event.
  - Outbox ensures reliable emission of compensating events.

## Architecture Diagram (ASCII)
```
Client
  |
  v
API Gateway --(auth/validate/trace)--> Appointment Service
  |                                      |        |  
  |                                      |        |--(async)--> Outbox -> Event Bus -> Projections/Consumers
  |                                      |        |
  |                                      |        +-> Notification Adapter -> Notification Provider
  |                                      |
  |                                      +-> Availability Adapter -> /api/v2/availability (mock)
  |                                      +-> Calendar Adapter -> /api/v2/calendar (mock)
  |                                      +-> Idempotency Store (Redis-like)
  |                                      +-> Persistence (Postgres) + Outbox table
```

## Key Schemas (JSON) & Constraints
### Appointment Create Request
```json
{
  "tenant_id": "uuid",                      // required
  "client_token": "string",                // required idempotency token
  "customer": {
    "id": "uuid",                          // required
    "name": "string",                      // masked in logs
    "email": "email"                       // masked in logs
  },
  "provider_id": "uuid",                   // required
  "slot": {
    "start_at": "ISO8601",
    "end_at": "ISO8601",
    "timezone": "IANA"
  },
  "metadata": { "source": "web|mobile|csr", "notes": "string" }
}
```
- **Validation**: `start_at < end_at`, duration ≤ 8h, timezone valid, `client_token` length <= 128, emails regex validated.

### Appointment Record (Write Model)
```json
{
  "appointment_id": "uuid",
  "tenant_id": "uuid",
  "state": "REQUESTED|RESERVED|CONFIRMED|IN_PROGRESS|COMPLETED|CANCELLED|FAILED",
  "customer_id": "uuid",
  "provider_id": "uuid",
  "slot_start": "timestamp",
  "slot_end": "timestamp",
  "idempotency_key": "string",             // unique
  "version": 3,                             // optimistic concurrency
  "created_at": "timestamp",
  "updated_at": "timestamp",
  "reason_code": "string|null",
  "error_code": "string|null"
}
```
- **Constraints**: `UNIQUE(tenant_id, idempotency_key)`, `UNIQUE(tenant_id, provider_id, slot_start, slot_end)` for conflicts; optimistic locking on `version`.

### Outbox Event
```json
{
  "event_id": "uuid",
  "aggregate_type": "appointment",
  "aggregate_id": "uuid",
  "event_type": "AppointmentConfirmed|AppointmentCancelled|AppointmentFailed|AppointmentCompleted",
  "payload": {...},
  "headers": {"request_id": "uuid", "trace_id": "..."},
  "created_at": "timestamp",
  "published_at": "timestamp|null",
  "retry_count": 0
}
```
- **Publishing**: Best-effort with retries/backoff; poison queue after N failures.

## Migration & Parallel Run
- **Read Cutover**: Start with dual reads; validate consistency via reconciliation jobs.
- **Write Strategy**: Dual-write via feature flag; shadow traffic to new service; enforce idempotency to avoid dupes.
- **Backfill**: Bulk-export legacy data -> staging -> validate -> import with preserved IDs and idempotency keys.
- **Rollback**: Feature flag to disable new writes; continue to serve reads from legacy until caught up.

## Observability & Logging
- **Structured Logging**: JSON with `timestamp`, `level`, `request_id`, `appointment_id`, `tenant_id`, `state`, `event`, `err`, `duration_ms`; mask `customer.email`, `customer.name`.
- **Metrics**: `appointment_create_latency_ms` (p50/p95/p99), `idempotency_hits`, `retry_count`, `circuit_open`, `saga_compensation_invocations`.
- **Tracing**: OpenTelemetry spans for each dependency call with status, attempts, and deadlines.

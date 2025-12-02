# oswe-mini-secondary — Appointment Service (Greenfield PoC)

Lightweight, production-inspired greenfield replacement for an appointment scheduling service.

Purpose: demonstrate robust patterns (idempotency, retry/backoff, timeout/circuit-breaker, outbox/Saga, reconciliation), with a one-click test harness.

Structure highlights:
- `src/` - core runtime code (appointment service, outbox, calendar client, logging)
- `mocks/` - deterministic calendar API mocks (success, transient failures, timeouts)
- `tests/` - integration tests validating healthy and failure scenarios
- `data/` - canonical test inputs and expected outputs
- `results/` - test artifacts (generated after runs)

Run tests (Windows PowerShell):

```powershell
pip install -r requirements.txt
./run_tests.sh
```

Design goals: idempotent create, transactional outbox pattern, retry with exponential backoff, circuit breaker to avoid thrashing, saga compensation where needed, audit and reconciliation.

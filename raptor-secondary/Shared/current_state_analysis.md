# Current State Scan & Issues (Legacy)

## Inferred Context
- Legacy artifact is an MNIST classifier demo with an intentional preprocessing regression (missing normalization).
- No appointment domain code exists; assume legacy appointment system shares similar fragilities: missing input validation, weak observability, no idempotency, and brittle dependencies.
- Deployment/runtime details are absent; assume monolithic service with direct DB/API calls and minimal resiliency.

## Issue Table

| Category | Symptom | Likely Root Cause | Evidence / Needed Evidence |
|----------|---------|-------------------|----------------------------|
| Functionality | Wrong predictions (digit 7 -> 1; digit 3 -> 0) | Missing normalization in `preprocess_image()` | Failing tests: `test_predict_digit_7_with_confidence`, `test_predict_digit_3_basic`, `test_preprocessing_output_range` |
| Performance | Potentially slow/variable inference latency under CPU load | No batching, no caching; pure Python/NumPy CPU path | Need latency profiles, CPU utilization metrics |
| Reliability | No retries/backoff; single-point failure on model load | Monolithic process, no circuit breakers, no health checks | Need runtime logs, health endpoints, failure injection results |
| Security | No authentication/authorization; PII handling unspecified | Demo code; no secrets management or encryption references | Need security review, threat model, access logs |
| Maintainability | Error-prone refactors causing regressions | Lack of guardrails; missing low-level preprocessing tests (were added after regression) | Evidence: regression bug introduced in v1.1; test suite catches it |
| Cost | Inefficient resource utilization if scaled | No autoscaling hints; CPU-bound inference | Need infra cost metrics, scaling policies |

## High-Priority Issues & Hypotheses
1. **Normalization Regression**
   - **Hypothesis**: Missing input scaling invalidates model outputs.
   - **Validation**: Unit test on preprocessed range; compare predictions before/after normalization.
   - **Fix Path**: Reinstate normalization; add guard tests and schema validation.

2. **Lack of Idempotency/Resiliency (Appointment Analogy)**
   - **Hypothesis**: Legacy appointment operations may double-book on retries and cascade failures.
   - **Validation**: Inspect persistence schema for unique constraints, idempotency keys; simulate retry storms; observe duplicate records.
   - **Fix Path**: Introduce idempotency store, unique constraints, transactional outbox, circuit breakers.

## Uncertainties
- Domain mismatch (vision vs. appointments) — mapping issues requires assumptions.
- No production telemetry or infra details.
- External dependency contracts are unknown.

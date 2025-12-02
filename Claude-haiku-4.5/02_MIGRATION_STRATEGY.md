# Migration Strategy: v1.1 → v2.0

**Scope**: Parallel run (dual-write), shadow traffic, gradual cutover, rollback plan  
**Duration**: 4 weeks (2 weeks shadow + 2 weeks gradual rollout)  
**Risk Level**: Low (comprehensive test coverage + rollback paths)

---

## Week 1-2: Shadow Mode (Validation)

### Objective
Deploy v2.0 alongside v1.1; process shadow traffic; validate correctness without impacting production users.

### Architecture

```
User Request
    │
    ├──→ v1.1 Predictor (Production)
    │    │
    │    └──→ Response (served to user) ← CURRENT BEHAVIOR
    │
    └──→ v2.0 Predictor (Shadow)
         │
         └──→ Log result (no user impact) ← NEW: Validation only
```

### Implementation: Dual-Write Pattern

```python
class DualWriteRouter:
    """Route to both v1.1 (live) and v2.0 (shadow)."""
    
    def predict(self, image_path):
        # 1. Call v1.1 (current)
        v1_result = classifier_v1.predict(image_path)
        response = v1_result  # Return immediately
        
        # 2. Call v2.0 in background (shadow)
        try:
            v2_result = classifier_v2.predict(image_path)
            compare_and_log(v1_result, v2_result)  # Log comparison
        except Exception as e:
            log_shadow_error(image_path, e)  # Log but don't fail
        
        return response  # User gets v1.1 result
```

### Validation Checklist

- [ ] **Correctness**: v2.0 predictions match expected (gold standard)
- [ ] **Latency**: v2.0 p95 < 200ms (acceptable for shadow)
- [ ] **Error Rate**: v2.0 error rate < 1% (transient failures acceptable)
- [ ] **Volume**: Process 5K+ predictions to establish confidence
- [ ] **Audit**: Compare v1.1 vs v2.0; log all mismatches

### Test Data & Validation

```python
# Validation script: compare_v1_vs_v2.py
classifier_v1 = MNISTClassifier('models/mnist_model.npy')
classifier_v2 = MNISTClassifierV2('models/mnist_model.npy')

comparisons = {
    'correct': 0,
    'mismatch': 0,
    'v2_error': 0,
    'latency_v1': [],
    'latency_v2': []
}

for image_path in test_images:
    try:
        pred_v1 = classifier_v1.predict(image_path)
        start = time.time()
        pred_v2 = classifier_v2.predict(image_path).prediction
        latency_v2 = (time.time() - start) * 1000
        
        if pred_v1 == pred_v2:
            comparisons['correct'] += 1
        else:
            comparisons['mismatch'] += 1
            log_mismatch(image_path, pred_v1, pred_v2)
        
        comparisons['latency_v2'].append(latency_v2)
    
    except Exception as e:
        comparisons['v2_error'] += 1
        log_error(image_path, e)

# Report
print(f"Correct: {comparisons['correct']}")
print(f"Mismatch: {comparisons['mismatch']}")
print(f"v2 Errors: {comparisons['v2_error']}")
print(f"v2 p95 latency: {np.percentile(comparisons['latency_v2'], 95):.2f}ms")
```

### Success Criteria for Week 1-2

| Metric | Target | Accept |
|--------|--------|--------|
| Correctness | 100% match | ≥99% |
| v2 Error Rate | <1% | <2% |
| v2 p95 Latency | <100ms | <200ms |
| Test Volume | 10K predictions | ≥5K |
| Mismatch Analysis | None expected | 0 critical; document all |

---

## Week 3-4: Gradual Cutover

### Phase 1: 10% Traffic (Day 1-3)

```
User Requests
    │
    ├─ 10% → v2.0 (Production)
    │  │
    │  └→ Log request_id, result, latency
    │
    └─ 90% → v1.1 (Fallback)
```

**Monitoring**:
- Error rate per version: target v2 ≤ 1%
- Latency p95 per version: target v2 ≤ 200ms
- SLA compliance: target 100%
- Prediction correctness: sample-check 1% of v2 predictions

**Rollback Trigger**: If v2 error rate > 1% or p95 latency > 200ms → revert to 100% v1.1

### Phase 2: 50% Traffic (Day 4-7)

**Prerequisites**: Phase 1 metrics stable for 3 days

```
User Requests
    │
    ├─ 50% → v2.0 (Production)
    └─ 50% → v1.1 (Fallback)
```

**Additional Monitoring**:
- Prediction accuracy: spot-check 100 predictions per hour
- Batch processing: verify batch_predict performance with load
- Circuit breaker state: monitor trips per hour (target: 0)

**Rollback Trigger**: If cumulative error rate > 0.5% or SLA violated → revert to 100% v1.1

### Phase 3: 100% Traffic (Day 8-14)

```
User Requests
    │
    └─ 100% → v2.0 (Primary)
       │
       └─ Fallback to cached v1.1 if v2 fails (emergency)
```

**Monitoring**:
- All SLA metrics: accuracy, latency, error rate
- Audit trail: verify all predictions logged to outbox
- Cache hit rate: target 80%+ for repeated images

**Rollback Trigger**: If error rate > 0.1% or SLA critical failure → manual intervention

### Phase 4: v1.1 Decommission (Day 15+)

Once v2 stable for 7 days:
- Archive v1.1 code (keep for 30 days in case of emergency rollback)
- Shutdown v1.1 services
- Redirect all traffic to v2 only

---

## Rollback Plan (Always Ready)

### Trigger Conditions

- **Automatic**: Error rate > 5% OR latency p95 > 500ms → revert immediately
- **Manual**: Audit findings of data corruption / incorrect predictions

### Rollback Procedure

```bash
# 1. Stop v2 services
systemctl stop mnist-classifier-v2

# 2. Clear v2 caches (prevent stale predictions)
rm /var/cache/mnist-v2/*.cache

# 3. Re-enable v1.1 services
systemctl start mnist-classifier-v1

# 4. Log rollback event with justification
logger "ROLLBACK: v2 → v1.1 due to error_rate=$(get_error_rate) > 5%"

# 5. Trigger incident response
# - Page on-call engineer
# - Create postmortem task
# - Notify stakeholders
```

### Rollback Validation

After rollback to v1.1:
- Verify error rate < 0.1% (v1.1 baseline)
- Verify latency p95 < 50ms (v1.1 baseline)
- Sample-check 100 predictions (match expected results)

---

## Read/Write Cutover Details

### Week 3 (Read Cutover Only)

v2.0 processes **read** requests (predictions) only:
```python
# v2 handles reads
prediction_v2 = classifier_v2.predict(image_path)

# v1.1 handles writes (audit/logging)
# (not applicable to stateless predictions)
```

### Write Cutover (N/A for Stateless Predictions)

For stateful systems (e.g., storing prediction results):
```python
# Dual-write: write to both v1.1 and v2.0 audit logs
class DualWriteAudit:
    def log_prediction(self, request_id, prediction):
        # Write to v1.1 audit
        audit_v1.insert(request_id, prediction)
        
        # Write to v2.0 audit (Outbox pattern)
        outbox_v2.write_event(request_id, prediction)
        
        # Both writes must succeed (or fail together)
```

---

## Data Reconciliation (Backfill)

### Scenario: v1.1 Produced Wrong Predictions

If we discover v1.1 predicted wrong digits for some images:

```python
# 1. Identify affected predictions
bad_predictions = query(
    "SELECT * FROM predictions WHERE version='1.1.0' AND created_at > ?",
    start_date
)

# 2. Reprocess with v2
for batch in chunks(bad_predictions, 1000):
    v2_predictions = []
    for record in batch:
        v2_result = classifier_v2.predict(record.image_path)
        v2_predictions.append(v2_result)
    
    # 3. Log reconciliation (for audit)
    for old, new in zip(batch, v2_predictions):
        log_reconciliation(
            old_prediction=old.prediction,
            new_prediction=new.prediction,
            correction_reason="v1.1_regression_fix",
            request_id=new.request_id
        )

# 4. Update audit trail
# Store correction events in outbox for compliance
```

---

## Metrics & SLA

### Key Metrics During Migration

| Metric | Target | Threshold (Alert) |
|--------|--------|-------------------|
| Prediction Accuracy | 100% | <99% |
| p50 Latency | <50ms | >100ms |
| p95 Latency | <100ms | >200ms |
| Error Rate | <0.1% | >1% |
| Cache Hit Rate | 80%+ | <50% |
| Batch Processing Success | 100% | <98% |

### SLA Agreement

- **Availability**: 99.9% (max 8.6 minutes downtime per month)
- **Latency**: 99% of requests < 100ms (p99)
- **Accuracy**: 100% (deterministic; same image → same digit)

---

## Testing During Migration

### Pre-Cutover Tests (Week 1-2)

```bash
# Run integration tests (5 times daily during shadow phase)
./run_all_tests.sh

# Compare v1.1 vs v2.0 on test set
python compare_v1_vs_v2.py --output results/compare_week1.json

# Load test v2 (simulate 1000 concurrent users)
locust -f locustfile.py --clients 1000 --hatch-rate 50
```

### During Cutover (Week 3-4)

```bash
# Canary test: 1% traffic test batch
pytest tests/test_v2_integration.py -v

# Golden dataset validation: 100 known images
python validate_golden_set.py --dataset data/golden_100.json

# Batch processing stress test
python test_batch_performance.py --batch_size 10000

# Cache effectiveness test
python test_cache_hit_rate.py
```

---

## Contingency Plans

### Issue: High Latency in v2.0

**Symptom**: p95 latency > 300ms (vs expected <150ms)

**Diagnosis**:
1. Check cache hit rate (if <50%, caching broken)
2. Check circuit breaker state (if OPEN, inference failing)
3. Check network I/O (image loading slow)

**Recovery**:
- Enable v2 result caching (1-hour TTL)
- Increase circuit breaker timeout (allow more retries)
- Pre-warm model in memory on startup

### Issue: Prediction Correctness Regression

**Symptom**: v2 predicts wrong digit for some images

**Diagnosis**:
1. Verify preprocessing normalization: `assert np.max(preprocessed) <= 1.0`
2. Check model was loaded correctly
3. Verify weight matrices match v1.1 model

**Recovery**:
- Rollback v2 immediately
- Investigate preprocessing (likely returned to bug)
- Re-run test suite: `pytest tests/test_v2_integration.py::TestPreprocessingNormalizationFix -v`

### Issue: Audit Trail Incomplete

**Symptom**: Outbox missing events for some predictions

**Diagnosis**:
1. Check disk space (outbox file might be full)
2. Verify outbox worker process running
3. Check permission on outbox log file

**Recovery**:
- Manually trigger outbox flush: `python flush_outbox.py`
- Re-run any missing predictions through batch processor

---

## Communication & Stakeholder Updates

### Week 1 (Start Shadow)
- Email: "v2.0 deployment started (shadow mode, no impact)"
- Include: Success criteria, expected validation duration

### Week 2 (End Shadow)
- Email: "v2.0 validation complete; ready for gradual rollout"
- Include: Metrics summary, any issues found & resolved

### Week 3 (Cutover Start)
- Email: "v2.0 live for 10% of traffic"
- Include: Monitoring dashboard link, SLA commitment

### Week 4 (100% Traffic)
- Email: "v2.0 now serving all predictions"
- Include: Performance improvement summary, v1.1 decommission timeline

---

## Sign-Off & Go-Live Checklist

- [ ] All integration tests passing (100% success rate)
- [ ] Shadow mode validation complete (>99% accuracy)
- [ ] Rollback procedure tested & documented
- [ ] Runbook & incident response updated
- [ ] Team trained on v2.0 debugging & operations
- [ ] Monitoring dashboards deployed
- [ ] On-call rotation aware of v2.0 deployment
- [ ] Stakeholders signed off on cutover plan

**Go-Live Approval**: _________________ (Eng Lead)  
**Deployment Date**: 2025-12-16 (estimated)

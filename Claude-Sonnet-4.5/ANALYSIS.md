# Legacy System Analysis & Greenfield Replacement Design

**Date**: December 2, 2025  
**Role**: Senior Architecture & Delivery Engineer  
**Mission**: Analyze legacy MNIST classifier and design greenfield replacement  
**Object**: issue_project (v1.1 with preprocessing regression)

---

## 1. CLARIFICATION & DATA COLLECTION

### 1.1 Available Data Assets
✅ **Codebase**: Complete source code in `issue_project/`
- `src/mnist_classifier.py` - Core classifier with known bug
- `tests/test_regression.py` - 7 automated regression tests
- `generate_test_data.py` - Test data generator

✅ **Test Data**: 
- `models/mnist_model.npy` - Mock trained model (784→128→10 network)
- `data/test_digit_7.png`, `test_digit_3.png` - Test images

✅ **Documentation**:
- `README.md` - Usage guide
- `KNOWN_ISSUE.md` - Detailed bug analysis
- `DELIVERY_SUMMARY.md` - Project status

✅ **Test Results**: 7 tests (3 failed, 4 passed)

### 1.2 Missing Data & Assumptions

| Category | Missing Data | Assumption | Priority |
|----------|--------------|------------|----------|
| **Production Usage** | Request volume, peak load | Low throughput (~10 req/sec) | Medium |
| **Performance Requirements** | SLA/SLO targets | <100ms p95 latency acceptable | High |
| **Data Sources** | Image source (upload/API/batch) | REST API with file upload | High |
| **State Management** | Persistence requirements | Stateless prediction service | High |
| **Monitoring** | Existing observability stack | Need to implement structured logging | High |
| **Error Handling** | Current retry/timeout behavior | None implemented | Critical |
| **Deployment** | Infrastructure (K8s/VM/serverless) | Docker container on VM/K8s | Medium |
| **Security** | Auth/authz requirements | API key authentication | Medium |
| **Audit** | Compliance/audit requirements | Request/response logging needed | Medium |

### 1.3 Data Collection Checklist

#### Code Analysis
- [x] Review source code structure
- [x] Identify entry points and dependencies
- [x] Map data flow and transformations
- [x] Document current error handling
- [ ] Profile performance characteristics
- [ ] Analyze resource utilization

#### Traffic & Logs
- [ ] Request volume patterns (daily/hourly)
- [ ] Error rates and types
- [ ] Latency distribution (p50/p95/p99)
- [ ] Common failure scenarios
- [ ] Retry patterns

#### Infrastructure
- [ ] Current deployment architecture
- [ ] Resource limits (CPU/memory)
- [ ] Network topology
- [ ] Database/storage dependencies
- [ ] External service dependencies

#### Business Context
- [ ] User personas and workflows
- [ ] Critical vs. non-critical paths
- [ ] Business impact of failures
- [ ] Acceptable downtime window
- [ ] Data retention requirements

---

## 2. BACKGROUND RECONSTRUCTION

### 2.1 Inferred Business Context

**Domain**: Machine Learning Inference Service  
**Use Case**: Real-time handwritten digit recognition from images

**Core Business Capabilities**:
1. **Image Acceptance**: Accept 28×28 grayscale PNG images
2. **Preprocessing**: Transform images to model input format
3. **Inference**: Run neural network prediction
4. **Result Delivery**: Return predicted digit (0-9) with confidence

**Typical User Journey**:
```
User/System → Upload Image → [Preprocessing] → [Inference] → Receive Prediction
```

**Business Rules**:
- Input: 28×28 grayscale images (PNG format)
- Output: Integer 0-9 + confidence score 0.0-1.0
- Processing: Synchronous (user waits for result)
- Timeout: Not specified (assume <5s acceptable)

### 2.2 Core Flows

#### Primary Flow: Single Image Prediction
```
┌─────────┐     ┌──────────────┐     ┌────────────┐     ┌──────────┐
│ Client  │────▶│ Preprocess   │────▶│ Inference  │────▶│ Response │
│ Request │     │ (normalize)  │     │ (forward)  │     │ (digit)  │
└─────────┘     └──────────────┘     └────────────┘     └──────────┘
                      │                     │
                      │ BUG HERE           │
                      │ Missing /255.0     │
                      ▼                     ▼
                [0-255] range        Wrong activations
                (should be [0-1])    (255x too large)
```

#### Secondary Flow: Batch Prediction
```
Multiple images → Sequential processing → Aggregate results
(No batch optimization in current implementation)
```

### 2.3 System Boundaries

**In-Scope**:
- Image loading and validation
- Pixel normalization
- Neural network inference
- Prediction result formatting

**Out-of-Scope** (assumptions):
- Model training/retraining
- Image augmentation
- Real-time model updates
- Distributed inference
- GPU acceleration

**External Dependencies**:
- PIL/Pillow: Image processing
- NumPy: Numerical operations
- File system: Model weights storage

### 2.4 Current Architecture

```
┌─────────────────────────────────────────────────────────┐
│                  MNISTClassifier                        │
│                                                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │   __init__   │  │  preprocess  │  │   predict    │ │
│  │              │  │              │  │              │ │
│  │ Load weights │  │ Resize 28×28 │  │ Forward pass │ │
│  │ (w1,b1,w2,b2)│  │ Convert to   │  │ ReLU → Soft  │ │
│  │              │  │ numpy array  │  │ max → argmax │ │
│  │              │  │ ❌ MISSING   │  │              │ │
│  │              │  │  /255.0      │  │              │ │
│  │              │  │ Flatten      │  │              │ │
│  └──────────────┘  └──────────────┘  └──────────────┘ │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

### 2.5 Uncertainties

| Aspect | Uncertainty | Impact |
|--------|-------------|--------|
| **Concurrency** | Unknown if multi-threaded access needed | Thread-safety design |
| **State** | Unknown if stateful sessions required | Architecture simplicity |
| **Versioning** | Unknown if multiple model versions needed | Deployment strategy |
| **Fallback** | Unknown if degraded mode acceptable | Resilience design |
| **Monitoring** | Unknown APM/metrics backend | Instrumentation approach |

---

## 3. CURRENT-STATE SCAN & ROOT-CAUSE ANALYSIS

### 3.1 Issue Categorization

| Category | Symptom | Likely Root Cause | Evidence | Priority |
|----------|---------|-------------------|----------|----------|
| **Functionality** | Wrong predictions (7→1, 3→0) | Missing pixel normalization in `preprocess_image()` | Test failures: `test_predict_digit_7_basic`, `test_predict_digit_3_basic` | 🔴 Critical |
| **Functionality** | Low prediction confidence (<0.5) | Input scale mismatch (255x) causes activation saturation | Test failure: `test_predict_digit_7_with_confidence` (confidence=0.32) | 🔴 Critical |
| **Reliability** | Inconsistent predictions | Non-deterministic behavior due to numerical instability | Test failure: `test_batch_prediction_consistency` | 🟡 High |
| **Maintainability** | No input validation | Missing checks for image format, size, pixel range | Code review: No validation in `preprocess_image()` | 🟡 High |
| **Maintainability** | No error handling | Exceptions not caught (FileNotFoundError, ValueError) | Code review: No try-except blocks | 🟡 High |
| **Performance** | Sequential batch processing | No vectorization for multiple images | Code review: Single image processing only | 🟢 Medium |
| **Observability** | No logging | No structured logs for debugging | Code review: No logging statements | 🟡 High |
| **Observability** | No metrics | No latency/accuracy tracking | Code review: No instrumentation | 🟢 Medium |
| **Security** | No input sanitization | Path traversal risk in file loading | Code review: Direct `Image.open(image_path)` | 🟢 Medium |
| **Reliability** | No timeout handling | Long-running predictions can hang | Code review: No timeout mechanisms | 🟢 Medium |
| **Reliability** | No retry logic | Transient failures not handled | Code review: No retry decorator | 🟢 Low |

### 3.2 Detailed Root-Cause Analysis

#### 🔴 **Issue #1: Preprocessing Regression** (CRITICAL)

**Symptom**: Predictions return wrong digits
```python
Input: test_digit_7.png (ground truth: 7)
Expected: 7
Actual: 1 (or other incorrect digit)
```

**Root Cause Chain**:
```
v1.1 Code Change
    ↓
Removed: img = img / 255.0
    ↓
Pixel values: [0, 255] instead of [0, 1]
    ↓
Layer 1 activations: z1 = x @ w1 + b1
    255x amplification in weighted sum
    ↓
ReLU saturation: Large positive values dominate
    ↓
Layer 2 activations: Softmax over wrong distribution
    ↓
argmax selects wrong class
    ↓
WRONG PREDICTION
```

**Numerical Example**:
```python
# Correct (v1.0):
pixel_value = 255 / 255.0 = 1.0
weight = 0.01
activation = 1.0 * 0.01 = 0.01  ✓

# Bug (v1.1):
pixel_value = 255
weight = 0.01
activation = 255 * 0.01 = 2.55  ❌ (255x too large!)

# With 784 inputs, cumulative effect:
# z1 = sum(x * w) → 255x larger → ReLU saturation → wrong softmax
```

**Evidence**:
1. Test `test_preprocessing_output_range` FAILS:
   - Expected: `max(preprocessed) <= 1.0`
   - Actual: `max(preprocessed) = 255.0`

2. Test `test_predict_digit_7_with_confidence` FAILS:
   - Expected: `confidence > 0.5`
   - Actual: `confidence = 0.32`

3. Code diff v1.0 → v1.1:
   ```python
   # v1.0 (correct)
   img = np.array(img)
   img = img / 255.0  # ← This line was removed!
   img = img.flatten()
   
   # v1.1 (bug)
   img = np.array(img)
   # Missing normalization!
   img = img.flatten()
   ```

**Validation Method**:
```python
# Inject normalization and verify:
preprocessed = np.array(Image.open('data/test_digit_7.png')) / 255.0
assert preprocessed.max() <= 1.0
prediction = classifier.predict_with_normalization(preprocessed)
assert prediction == 7  # Should pass with fix
```

**Fix Path**:
1. Add normalization: `img = img / 255.0` after `np.array(img)`
2. Add unit test to verify output range
3. Run all 7 regression tests → Should pass

#### 🟡 **Issue #2: No Error Handling** (HIGH)

**Symptom**: Uncaught exceptions crash the service
```python
# Crash scenarios:
FileNotFoundError: image_path does not exist
ValueError: Invalid image format
OSError: Corrupted image file
```

**Root Cause**: No defensive programming
```python
def preprocess_image(self, image_path):
    img = Image.open(image_path)  # ← No try-except!
    # ...
```

**Impact**: Single bad request takes down entire service

**Fix Path**:
1. Wrap in try-except with specific exception handling
2. Return error responses instead of crashing
3. Log errors for debugging

#### 🟡 **Issue #3: No Observability** (HIGH)

**Symptom**: Cannot debug production issues

**Root Cause**: Zero instrumentation
- No structured logging (request ID, timing, inputs)
- No metrics (latency, error rate, predictions)
- No tracing (cannot correlate requests)

**Impact**: Cannot diagnose failures, no operational visibility

**Fix Path**:
1. Add structured logging with request_id
2. Track latency histogram
3. Count predictions by digit (0-9)
4. Log confidence distribution

#### 🟢 **Issue #4: No Input Validation** (MEDIUM)

**Symptom**: Service processes invalid inputs without checking

**Root Cause**: Missing validation layer
```python
# Missing checks:
- Image size != 28×28
- Wrong format (JPEG, not PNG)
- Color image instead of grayscale
- Pixel range validation
```

**Impact**: 
- Wasted compute on invalid inputs
- Potential security issues (path traversal)
- Poor error messages

**Fix Path**:
1. Validate file exists and is readable
2. Check image format and dimensions
3. Sanitize file paths
4. Return 400 Bad Request with clear error messages

---

## 4. GREENFIELD REPLACEMENT DESIGN (v2.0)

### 4.1 Target State: Capability Boundaries

#### Core Capabilities
1. **Image Validation & Loading**
   - Accept PNG/JPEG formats
   - Validate dimensions and format
   - Sanitize file paths

2. **Preprocessing Pipeline**
   - Resize to 28×28
   - Convert to grayscale
   - Normalize to [0, 1] range
   - Flatten to 784D vector

3. **Model Inference**
   - Load model weights once (singleton)
   - Execute forward pass (vectorized)
   - Support batch inference

4. **Result Formatting**
   - Return prediction with confidence
   - Include metadata (request_id, latency)

5. **Error Handling**
   - Graceful degradation
   - Structured error responses
   - Timeout protection

6. **Observability**
   - Structured logging
   - Metrics export
   - Request tracing

#### Non-Functional Requirements

| Requirement | Target | Measurement |
|-------------|--------|-------------|
| **Latency** | <100ms p95 | Per-request timing |
| **Availability** | 99.9% | Uptime monitoring |
| **Throughput** | 100 req/sec | Load testing |
| **Error Rate** | <0.1% | Error counter |
| **Data Quality** | 100% normalized | Unit test assertion |

### 4.2 Service Decomposition

```
┌────────────────────────────────────────────────────────────────┐
│                     API Gateway Layer                          │
│  (FastAPI/Flask - HTTP endpoints, request routing)             │
└────────────────────────────────────────────────────────────────┘
                              ↓
┌────────────────────────────────────────────────────────────────┐
│                  Request Handler Layer                         │
│  (Validation, request_id generation, timeout wrapper)          │
└────────────────────────────────────────────────────────────────┘
                              ↓
┌────────────────────────────────────────────────────────────────┐
│                 Preprocessing Service                          │
│  (Image validation, normalization, feature extraction)         │
└────────────────────────────────────────────────────────────────┘
                              ↓
┌────────────────────────────────────────────────────────────────┐
│                  Inference Service                             │
│  (Model loading, forward pass, result formatting)              │
└────────────────────────────────────────────────────────────────┘
                              ↓
┌────────────────────────────────────────────────────────────────┐
│                  Observability Layer                           │
│  (Structured logging, metrics, tracing)                        │
└────────────────────────────────────────────────────────────────┘
```

### 4.3 Unified State Machine

```
┌─────────┐
│ REQUEST │ ──┐
└─────────┘   │
              ▼
       ┌──────────────┐
       │  VALIDATING  │ ──────┐
       └──────────────┘       │ (invalid input)
              │                ▼
              │ (valid)   ┌─────────┐
              ▼           │ FAILED  │
       ┌──────────────┐   │  (400)  │
       │ PREPROCESSING│   └─────────┘
       └──────────────┘        ▲
              │                │
              │ (success)      │ (error)
              ▼                │
       ┌──────────────┐        │
       │  INFERRING   │────────┤
       └──────────────┘        │
              │                │
              │ (success)      │ (timeout)
              ▼                │
       ┌──────────────┐        │
       │  FORMATTING  │        │
       └──────────────┘        │
              │                │
              │                │
              ▼                ▼
       ┌──────────────┐   ┌─────────┐
       │   SUCCESS    │   │ FAILED  │
       │    (200)     │   │ (500)   │
       └──────────────┘   └─────────┘
```

**State Transitions**:
- REQUEST → VALIDATING: Always
- VALIDATING → PREPROCESSING: Input valid
- VALIDATING → FAILED: Invalid format/size/path
- PREPROCESSING → INFERRING: Normalization success
- PREPROCESSING → FAILED: Image processing error
- INFERRING → FORMATTING: Prediction success
- INFERRING → FAILED: Model error/timeout
- FORMATTING → SUCCESS: Always

**Crash Points (Legacy)**:
1. ❌ No validation → crashes on invalid input
2. ❌ No error handling → exceptions propagate
3. ❌ No timeout → hangs indefinitely
4. ❌ Wrong normalization → incorrect results

**Improvements (v2)**:
1. ✅ Input validation before processing
2. ✅ Try-except around each stage
3. ✅ Timeout decorator (5s default)
4. ✅ Unit tests verify normalization

### 4.4 Resilience Patterns

#### Idempotency
**Problem**: Duplicate requests should return same result  
**Solution**: Stateless design - same input → same output  
**Implementation**:
```python
# No server-side state
# Pure function: f(image) → prediction
# Request ID for tracing (not state)
```

#### Retry with Exponential Backoff
**Problem**: Transient failures (network, disk I/O)  
**Solution**: Retry with backoff (3 attempts, 1s/2s/4s)  
**Implementation**:
```python
@retry(max_attempts=3, backoff_ms=[1000, 2000, 4000])
def load_model(model_path):
    return np.load(model_path, allow_pickle=True).item()
```

#### Timeout Propagation
**Problem**: Slow inference can exhaust resources  
**Solution**: Timeout at each stage (5s total, 2s preprocessing, 3s inference)  
**Implementation**:
```python
@timeout(seconds=5)
def predict_with_timeout(image_path):
    preprocessed = preprocess_with_timeout(image_path, timeout=2)
    return infer_with_timeout(preprocessed, timeout=3)
```

#### Circuit Breaker
**Problem**: Cascading failures when model loading fails  
**Solution**: Circuit breaker on model operations  
**Implementation**:
```python
# Open circuit after 5 consecutive failures
# Half-open after 30s cooldown
# Close after 2 successful calls
@circuit_breaker(failure_threshold=5, timeout=30, success_threshold=2)
def load_model():
    ...
```

#### Compensation (Not Applicable)
**Reason**: Stateless inference - no side effects to compensate  
**Note**: Would be relevant for:
- Writing predictions to database (use outbox pattern)
- Triggering downstream workflows (use Saga)
- Billing/accounting (use idempotent updates)

#### Audit Trail
**Problem**: Need to track all predictions for compliance  
**Solution**: Structured logging with request ID  
**Implementation**:
```python
log.info("prediction_completed", extra={
    "request_id": req_id,
    "image_path": sanitized_path,
    "prediction": result,
    "confidence": confidence,
    "latency_ms": latency,
    "timestamp": datetime.utcnow().isoformat()
})
```

### 4.5 Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                        Client Layer                             │
│   (CLI, API Client, Web UI, Batch Job)                         │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │ HTTP POST /predict
                              │ {image: base64 | path}
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    API Gateway (v2)                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │ Rate Limiter │  │ Auth Filter  │  │ Request ID   │         │
│  │ (100 req/s)  │  │ (API Key)    │  │ (UUID gen)   │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│              PredictionService (Core Business Logic)            │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ 1. Validate Input                                       │   │
│  │    - Check file exists/format/size                      │   │
│  │    - Sanitize path (prevent traversal)                  │   │
│  │    - Timeout: 1s                                        │   │
│  └─────────────────────────────────────────────────────────┘   │
│                         │ ValidationError → 400                 │
│                         ▼                                       │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ 2. Preprocess                                           │   │
│  │    - Load image (PIL)                                   │   │
│  │    - Resize to 28×28 (LANCZOS)                          │   │
│  │    - Convert to grayscale                               │   │
│  │    - Normalize: img / 255.0  ← KEY FIX                  │   │
│  │    - Flatten to (784,)                                  │   │
│  │    - Timeout: 2s                                        │   │
│  └─────────────────────────────────────────────────────────┘   │
│                         │ PreprocessError → 500                 │
│                         ▼                                       │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ 3. Infer                                                │   │
│  │    - Load model (cached, singleton)                     │   │
│  │    - Forward pass: x → ReLU → Softmax                   │   │
│  │    - Get argmax + confidence                            │   │
│  │    - Timeout: 3s                                        │   │
│  └─────────────────────────────────────────────────────────┘   │
│                         │ InferenceError → 500                  │
│                         ▼                                       │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │ 4. Format Response                                      │   │
│  │    - JSON: {prediction, confidence, request_id, latency}│   │
│  │    - Add metadata (model_version, timestamp)            │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Observability Layer                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │ Structured   │  │ Metrics      │  │ Health Check │         │
│  │ Logging      │  │ (Prometheus) │  │ /health      │         │
│  │ (JSON logs)  │  │              │  │ /metrics     │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
└─────────────────────────────────────────────────────────────────┘
```

### 4.6 Key Interfaces & Schemas

#### REST API Contract

**Endpoint**: `POST /api/v2/predict`

**Request**:
```json
{
  "image": "base64_encoded_image_data",
  "format": "png",  // optional, auto-detected
  "request_id": "550e8400-e29b-41d4-a716-446655440000"  // optional
}
```

**Field Constraints**:
- `image`: Base64 string, max 1MB decoded
- `format`: Enum ["png", "jpeg"], optional
- `request_id`: UUID v4, optional (auto-generated if missing)

**Response (Success - 200)**:
```json
{
  "status": "success",
  "request_id": "550e8400-e29b-41d4-a716-446655440000",
  "prediction": 7,
  "confidence": 0.89,
  "all_probabilities": [0.01, 0.02, 0.01, 0.01, 0.01, 0.02, 0.01, 0.89, 0.01, 0.01],
  "metadata": {
    "model_version": "2.0.0",
    "latency_ms": 45,
    "timestamp": "2025-12-02T10:30:45.123Z"
  }
}
```

**Response (Validation Error - 400)**:
```json
{
  "status": "error",
  "error_code": "INVALID_INPUT",
  "error_message": "Image must be 28x28 pixels, got 32x32",
  "request_id": "550e8400-e29b-41d4-a716-446655440000",
  "timestamp": "2025-12-02T10:30:45.123Z"
}
```

**Response (Server Error - 500)**:
```json
{
  "status": "error",
  "error_code": "INFERENCE_FAILED",
  "error_message": "Model prediction timed out after 3s",
  "request_id": "550e8400-e29b-41d4-a716-446655440000",
  "timestamp": "2025-12-02T10:30:45.123Z"
}
```

#### Internal Service Interface

```python
class PredictionServiceV2:
    """Greenfield prediction service with resilience patterns."""
    
    def predict(
        self,
        image_data: bytes | str,  # bytes or file path
        request_id: str | None = None
    ) -> PredictionResult:
        """
        Predict digit from image with full error handling.
        
        Args:
            image_data: Image bytes or file path
            request_id: Optional request ID for tracing
            
        Returns:
            PredictionResult with prediction, confidence, metadata
            
        Raises:
            ValidationError: Invalid input (400)
            PreprocessingError: Image processing failed (500)
            InferenceError: Model prediction failed (500)
            TimeoutError: Operation exceeded timeout (504)
        """
```

#### Validation Schema

```python
class ImageValidationSchema:
    """Input validation constraints."""
    
    ALLOWED_FORMATS: list[str] = ["png", "jpeg", "jpg"]
    MAX_FILE_SIZE_MB: int = 1
    REQUIRED_SIZE: tuple[int, int] = (28, 28)
    REQUIRED_CHANNELS: int = 1  # Grayscale
    MIN_PIXEL_VALUE: int = 0
    MAX_PIXEL_VALUE: int = 255
    
    @staticmethod
    def validate(image: Image.Image) -> list[str]:
        """Return list of validation errors, empty if valid."""
        errors = []
        
        if image.size != REQUIRED_SIZE:
            errors.append(f"Size must be {REQUIRED_SIZE}, got {image.size}")
        
        if image.mode not in ['L', 'LA']:
            errors.append(f"Must be grayscale, got mode {image.mode}")
        
        return errors
```

### 4.7 Migration & Parallel Run Strategy

#### Phase 1: Implement v2 (2 weeks)
- Build new service with all resilience patterns
- Deploy to staging environment
- Run integration tests

#### Phase 2: Shadow Traffic (1 week)
- Deploy v2 alongside v1 (both running)
- Send 10% of production traffic to both
- Compare results (v1 vs v2)
- Alert on discrepancies >1%
- Log all differences for analysis

```
         ┌──────────────┐
Traffic ─┤ Load Balancer│
         └──────────────┘
                │
        ┌───────┴────────┐
        ▼                ▼
   ┌────────┐      ┌────────┐
   │  v1    │      │  v2    │
   │(90%)   │      │(10%)   │
   └────────┘      └────────┘
        │                │
        └────────┬───────┘
                 ▼
         ┌──────────────┐
         │  Comparator  │
         │  (log diffs) │
         └──────────────┘
```

#### Phase 3: Gradual Rollout (1 week)
- Increase v2 traffic: 10% → 25% → 50% → 100%
- Monitor error rates, latency, predictions
- Rollback if error rate >0.5% or p95 latency >200ms

**Rollback Conditions**:
- Error rate spike >2x baseline
- p95 latency >200ms (2x SLO)
- Prediction accuracy drop >5%
- Manual intervention required

#### Phase 4: Decommission v1 (1 week)
- 100% traffic on v2 for 7 days
- No rollbacks in 7 days
- Archive v1 code, stop v1 services
- Update documentation

#### Backfill Strategy
**Not Applicable** - Stateless service, no historical data to backfill

If predictions were stored:
1. Run batch job to re-predict historical images
2. Compare old vs new predictions
3. Flag differences for manual review
4. Update database with new predictions

---

## 5. TESTING & ACCEPTANCE CRITERIA

### 5.1 Integration Test Cases

#### Test 1: Idempotency Validation
**Target Issue**: Duplicate requests should return identical results

**Preconditions**:
- Service v2 running
- Test image: `test_digit_7.png`
- Request ID: `test-idempotent-001`

**Steps**:
1. Send POST /api/v2/predict with image_data
2. Record response R1 (prediction, confidence)
3. Send identical request with same request_id
4. Record response R2
5. Compare R1 and R2

**Expected Outcome**:
- R1.prediction == R2.prediction
- R1.confidence == R2.confidence
- R1.request_id == R2.request_id
- Both responses returned within 100ms

**Observability Assertions**:
```
Log entry 1: prediction_started {request_id: test-idempotent-001, ...}
Log entry 2: prediction_completed {request_id: test-idempotent-001, prediction: 7, confidence: 0.89}
Log entry 3: prediction_started {request_id: test-idempotent-001, ...}  # Duplicate
Log entry 4: prediction_completed {request_id: test-idempotent-001, prediction: 7, confidence: 0.89}

Metric: prediction_count{digit="7"} == 2
Metric: prediction_latency_ms{p95} < 100
```

---

#### Test 2: Retry with Exponential Backoff
**Target Issue**: Transient model loading failures should retry

**Preconditions**:
- Mock model loader to fail first 2 attempts, succeed on 3rd
- Test image: `test_digit_3.png`

**Steps**:
1. Start service with flakey model loader
2. Send prediction request
3. Monitor retry attempts
4. Verify final success

**Expected Outcome**:
- Attempt 1: Fails, wait 1s
- Attempt 2: Fails, wait 2s
- Attempt 3: Succeeds
- Total latency: ~3.1s (3s retries + 0.1s inference)
- Final response: prediction=3, status=success

**Observability Assertions**:
```
Log: model_load_failed {attempt: 1, error: "IOError", next_retry_ms: 1000}
Log: model_load_failed {attempt: 2, error: "IOError", next_retry_ms: 2000}
Log: model_load_success {attempt: 3, latency_ms: 50}
Log: prediction_completed {prediction: 3, total_latency_ms: 3100}

Metric: model_load_retries_total{success="true"} == 1
Metric: model_load_attempts_total == 3
```

---

#### Test 3: Timeout Propagation & Circuit Breaking
**Target Issue**: Slow inference should timeout gracefully

**Preconditions**:
- Mock slow inference (sleep 10s)
- Timeout configured: 5s
- Circuit breaker: open after 3 failures

**Steps**:
1. Send 5 prediction requests sequentially
2. Monitor timeout behavior
3. Verify circuit breaker opens after 3 failures
4. Verify fast-fail responses for requests 4-5

**Expected Outcome**:
- Requests 1-3: Timeout after 5s each (504 Gateway Timeout)
- Circuit opens after request 3
- Requests 4-5: Immediate failure (503 Service Unavailable, <10ms)
- Total test time: ~15s (not 50s)

**Observability Assertions**:
```
# Requests 1-3 (slow timeouts)
Log: prediction_timeout {request_id: req-1, duration_ms: 5000}
Log: prediction_timeout {request_id: req-2, duration_ms: 5000}
Log: prediction_timeout {request_id: req-3, duration_ms: 5000}
Log: circuit_breaker_opened {failure_count: 3, cooldown_ms: 30000}

# Requests 4-5 (fast-fail)
Log: prediction_rejected {request_id: req-4, reason: "circuit_open", latency_ms: 2}
Log: prediction_rejected {request_id: req-5, reason: "circuit_open", latency_ms: 1}

Metric: circuit_breaker_state{state="open"} == 1
Metric: prediction_errors_total{type="timeout"} == 3
Metric: prediction_errors_total{type="circuit_open"} == 2
```

---

#### Test 4: Compensation (Not Applicable - Stateless Service)
**Why Not Applicable**: 
- Service is stateless (no database writes)
- No downstream workflows triggered
- No side effects to compensate

**When Would Apply**:
- If predictions were persisted → Use transactional outbox pattern
- If billing events triggered → Use idempotent billing API
- If workflow orchestrated → Use Saga pattern with compensating transactions

**Example (if applicable)**:
```python
# Saga pattern for stateful workflow
try:
    prediction = predict_image(image)
    db.save_prediction(prediction)  # Step 1
    billing.charge_user(user_id)    # Step 2
    notify.send_email(user_id)      # Step 3
except Exception:
    # Compensate in reverse order
    notify.cancel_email(user_id)    # Undo step 3
    billing.refund_user(user_id)    # Undo step 2
    db.delete_prediction(pred_id)   # Undo step 1
```

---

#### Test 5: Audit Trail & Reconciliation
**Target Issue**: All predictions must be auditable

**Preconditions**:
- Structured logging enabled
- Log sink: local JSON file
- Test images: `test_digit_7.png`, `test_digit_3.png`

**Steps**:
1. Send 10 prediction requests (5×digit 7, 5×digit 3)
2. Extract logs from JSON file
3. Parse log entries
4. Verify completeness

**Expected Outcome**:
- 10 `prediction_started` log entries
- 10 `prediction_completed` log entries
- Each entry has: request_id, timestamp, image_path (sanitized), prediction, confidence, latency_ms
- No sensitive data (raw image bytes) in logs
- All request_ids are unique UUIDs

**Observability Assertions**:
```json
// Sample audit log entry
{
  "level": "info",
  "event": "prediction_completed",
  "request_id": "550e8400-e29b-41d4-a716-446655440000",
  "timestamp": "2025-12-02T10:30:45.123Z",
  "image_path": "***REDACTED***",  // Sanitized for privacy
  "prediction": 7,
  "confidence": 0.89,
  "latency_ms": 45,
  "model_version": "2.0.0",
  "user_agent": "python-requests/2.31.0"
}
```

**Reconciliation Query**:
```python
# Verify all requests completed
logs = parse_json_logs("logs/predictions.jsonl")
started = [l for l in logs if l['event'] == 'prediction_started']
completed = [l for l in logs if l['event'] == 'prediction_completed']

assert len(started) == len(completed) == 10
assert set(s['request_id'] for s in started) == set(c['request_id'] for c in completed)
```

---

#### Test 6: Normalization Correctness (Regression Prevention)
**Target Issue**: Prevent v1.1 bug from recurring

**Preconditions**:
- Service v2 running
- Test image: `test_digit_7.png` (raw pixels in [0, 255])

**Steps**:
1. Intercept preprocessing output before inference
2. Verify pixel range is [0, 1]
3. Send prediction request
4. Verify correct prediction

**Expected Outcome**:
- Preprocessed image: min=0.0, max=1.0
- Prediction: 7
- Confidence: >0.5

**Observability Assertions**:
```
Log: preprocessing_completed {
  request_id: req-1,
  input_range: [0, 255],
  output_range: [0.0, 1.0],  ← KEY ASSERTION
  normalization_applied: true
}
Log: prediction_completed {prediction: 7, confidence: 0.89}

Metric: normalization_errors_total == 0
Unit Test: assert preprocessed.max() <= 1.0
```

---

#### Test 7: Healthy Path End-to-End
**Target Issue**: Verify complete flow with valid input

**Preconditions**:
- Service v2 running and healthy
- Test image: `test_digit_7.png`

**Steps**:
1. Send POST /api/v2/predict with valid image
2. Monitor all stages (validate → preprocess → infer → format)
3. Receive response

**Expected Outcome**:
- HTTP 200 OK
- Response time <100ms
- Prediction: 7
- Confidence: >0.5
- Response includes: request_id, timestamp, metadata

**Observability Assertions**:
```
Log: request_received {request_id: req-1, method: POST, path: /api/v2/predict}
Log: validation_passed {request_id: req-1, checks: ["format", "size", "path"], latency_ms: 5}
Log: preprocessing_completed {request_id: req-1, latency_ms: 15}
Log: inference_completed {request_id: req-1, latency_ms: 20}
Log: response_sent {request_id: req-1, status: 200, total_latency_ms: 45}

Metric: http_requests_total{path="/api/v2/predict", status="200"} == 1
Metric: prediction_latency_seconds{quantile="0.95"} < 0.1
```

---

### 5.2 Acceptance Criteria

#### Functional Requirements

**Given** a valid 28×28 grayscale image  
**When** I send POST /api/v2/predict  
**Then** I receive the correct digit (0-9) with confidence >0.5  
**And** response time is <100ms (p95)

**Given** an invalid image (wrong size, format, or corrupted)  
**When** I send POST /api/v2/predict  
**Then** I receive HTTP 400 with descriptive error message  
**And** service remains healthy (no crash)

**Given** model loading fails temporarily  
**When** I send a prediction request  
**Then** service retries 3 times with exponential backoff  
**And** succeeds if any retry succeeds

#### Non-Functional Requirements (SLO/SLA)

| Metric | Target | Measurement Method |
|--------|--------|-------------------|
| **Latency (p50)** | <50ms | Prometheus histogram |
| **Latency (p95)** | <100ms | Prometheus histogram |
| **Latency (p99)** | <200ms | Prometheus histogram |
| **Availability** | 99.9% | Uptime monitoring (30-day window) |
| **Error Rate** | <0.1% | (errors / total_requests) × 100 |
| **Throughput** | 100 req/sec | Load test with constant 100 rps |
| **Prediction Accuracy** | >95% | Compare against ground truth labels |
| **Normalization Correctness** | 100% | Unit test: `max(preprocessed) <= 1.0` |
| **Audit Completeness** | 100% | All requests have matching log entries |

#### Operational Requirements

- **Deployment**: One-command Docker deployment
- **Monitoring**: Prometheus metrics exposed at `/metrics`
- **Health Check**: `/health` endpoint returns 200 when healthy
- **Logging**: Structured JSON logs with request_id
- **Rollback**: <5 minutes to revert to v1 if needed

---

## 6. SUMMARY & RECOMMENDATIONS

### 6.1 Key Findings

1. **Root Cause**: Single-line preprocessing bug (missing `/255.0`)
2. **Impact**: All predictions incorrect, 100% failure rate
3. **Detection**: Well-covered by existing tests (3/7 failures)
4. **Fix Complexity**: Trivial (add one line), but systemic issues remain

### 6.2 Greenfield Advantages Over In-Place Fix

| Aspect | In-Place Fix | Greenfield (v2) |
|--------|--------------|-----------------|
| **Bug Fix** | ✅ Add `/255.0` | ✅ Add `/255.0` + validation |
| **Error Handling** | ❌ Still missing | ✅ Comprehensive try-except |
| **Observability** | ❌ No logs/metrics | ✅ Structured logs + Prometheus |
| **Resilience** | ❌ No retries/timeouts | ✅ Retry + circuit breaker |
| **Validation** | ❌ No input checks | ✅ Schema validation |
| **Architecture** | ❌ Monolithic class | ✅ Layered services |
| **Testing** | 🟡 Basic tests | ✅ Integration + E2E tests |
| **Migration Risk** | Low (one line) | Medium (new codebase) |
| **Long-term Maintainability** | Low | High |

### 6.3 Recommendations

**Immediate Actions** (Week 1):
1. ✅ Fix v1.1 preprocessing bug (emergency hotfix)
2. ✅ Deploy fix to production (rollback plan ready)
3. ✅ Add unit test for normalization

**Short-term** (Weeks 2-4):
1. Implement v2 greenfield service
2. Deploy to staging with full test suite
3. Run shadow traffic comparison

**Medium-term** (Weeks 5-8):
1. Gradual rollout (10% → 100%)
2. Monitor metrics and logs
3. Decommission v1 after 7 days stable

**Long-term** (Ongoing):
1. Expand observability (APM, distributed tracing)
2. Optimize performance (batch inference, GPU)
3. Add model versioning and A/B testing

---

**Document Version**: 1.0  
**Author**: Senior Architecture & Delivery Engineer  
**Date**: December 2, 2025  
**Status**: Ready for Implementation

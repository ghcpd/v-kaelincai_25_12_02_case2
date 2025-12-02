"""
MNIST Classifier v2.0 - Greenfield Replacement

Core improvements over v1.1:
✅ Fixed preprocessing normalization bug
✅ Retry logic with exponential backoff
✅ Request ID tracking + structured logging
✅ Circuit breaker for fault tolerance
✅ Batch prediction support
✅ Audit trail (Outbox pattern)
✅ Input validation
✅ Comprehensive error handling
"""

import numpy as np
import json
import logging
import time
import uuid
import hashlib
from PIL import Image
from enum import Enum
from typing import Tuple, List, Dict, Optional, Any
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
import os


# ============================================================================
# LOGGING & STRUCTURED OUTPUT
# ============================================================================

class StructuredLogger:
    """Structured logging with request ID context."""
    
    def __init__(self, name: str, log_dir: str = "logs"):
        self.name = name
        self.log_dir = log_dir
        os.makedirs(log_dir, exist_ok=True)
        
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.DEBUG)
        
        # File handler: JSON format for structured logs
        log_file = os.path.join(log_dir, f"{name}.jsonl")
        fh = logging.FileHandler(log_file)
        fh.setLevel(logging.DEBUG)
        self.logger.addHandler(fh)
        
        # Console handler: human-readable
        ch = logging.StreamHandler()
        ch.setLevel(logging.INFO)
        formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        ch.setFormatter(formatter)
        self.logger.addHandler(ch)
    
    def log_structured(self, level: str, event: str, request_id: str, data: Dict[str, Any]):
        """Log structured event with request ID."""
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "request_id": request_id,
            "event": event,
            "level": level,
            **data
        }
        self.logger.info(json.dumps(log_entry))


# ============================================================================
# CIRCUIT BREAKER
# ============================================================================

class CircuitBreakerState(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


@dataclass
class CircuitBreakerConfig:
    failure_threshold: int = 5
    success_threshold: int = 2
    timeout: float = 60.0


class CircuitBreaker:
    """Simple circuit breaker for fault tolerance."""
    
    def __init__(self, config: CircuitBreakerConfig):
        self.config = config
        self.state = CircuitBreakerState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time = None
    
    def call(self, fn, *args, **kwargs):
        """Execute function with circuit breaker protection."""
        if self.state == CircuitBreakerState.OPEN:
            if time.time() - self.last_failure_time > self.config.timeout:
                self.state = CircuitBreakerState.HALF_OPEN
                self.success_count = 0
            else:
                raise Exception(f"Circuit breaker is OPEN. Retry after {self.config.timeout}s")
        
        try:
            result = fn(*args, **kwargs)
            self._on_success()
            return result
        except Exception as e:
            self._on_failure()
            raise
    
    def _on_success(self):
        self.failure_count = 0
        if self.state == CircuitBreakerState.HALF_OPEN:
            self.success_count += 1
            if self.success_count >= self.config.success_threshold:
                self.state = CircuitBreakerState.CLOSED
    
    def _on_failure(self):
        self.failure_count += 1
        self.last_failure_time = time.time()
        if self.failure_count >= self.config.failure_threshold:
            self.state = CircuitBreakerState.OPEN


# ============================================================================
# OUTBOX PATTERN (AUDIT TRAIL)
# ============================================================================

@dataclass
class PredictionEvent:
    """Prediction event for audit trail."""
    request_id: str
    image_hash: str
    prediction: int
    confidence: float
    model_version: str
    input_scale: str
    latency_ms: float
    timestamp: str


class OutboxLogger:
    """Transactional outbox for audit trail and compensation."""
    
    def __init__(self, log_file: str = "logs/outbox.jsonl"):
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
        self.log_file = log_file
    
    def write_event(self, event: PredictionEvent):
        """Write event to outbox (for compensation/rollback)."""
        with open(self.log_file, 'a') as f:
            f.write(json.dumps(asdict(event)) + "\n")
    
    def read_events(self, request_id: Optional[str] = None) -> List[Dict]:
        """Read events from outbox for audit/reconciliation."""
        events = []
        if not os.path.exists(self.log_file):
            return events
        
        with open(self.log_file, 'r') as f:
            for line in f:
                if line.strip():
                    event = json.loads(line)
                    if request_id is None or event['request_id'] == request_id:
                        events.append(event)
        return events


# ============================================================================
# RETRY LOGIC WITH EXPONENTIAL BACKOFF
# ============================================================================

@dataclass
class RetryConfig:
    max_attempts: int = 3
    initial_delay: float = 0.1
    backoff_factor: float = 2.0
    max_delay: float = 5.0


class RetryableError(Exception):
    """Exception that can be retried (transient)."""
    pass


class FatalError(Exception):
    """Exception that should not be retried."""
    pass


def retry_with_backoff(fn, config: RetryConfig, logger: StructuredLogger, request_id: str):
    """Execute function with retry and exponential backoff."""
    last_error = None
    
    for attempt in range(1, config.max_attempts + 1):
        try:
            logger.log_structured(
                "INFO", "retry_attempt",
                request_id,
                {"attempt": attempt, "max_attempts": config.max_attempts}
            )
            return fn()
        except RetryableError as e:
            last_error = e
            if attempt == config.max_attempts:
                break
            
            delay = min(
                config.initial_delay * (config.backoff_factor ** (attempt - 1)),
                config.max_delay
            )
            logger.log_structured(
                "WARN", "retry_backoff",
                request_id,
                {"attempt": attempt, "delay_s": delay, "error": str(e)}
            )
            time.sleep(delay)
        except FatalError as e:
            logger.log_structured(
                "ERROR", "fatal_error",
                request_id,
                {"attempt": attempt, "error": str(e)}
            )
            raise
    
    logger.log_structured(
        "ERROR", "retry_exhausted",
        request_id,
        {"max_attempts": config.max_attempts, "last_error": str(last_error)}
    )
    raise last_error


# ============================================================================
# MNIST CLASSIFIER V2.0
# ============================================================================

@dataclass
class PredictionResult:
    request_id: str
    prediction: int
    confidence: float
    all_probabilities: List[float]
    latency_ms: float
    image_hash: str


class MNISTClassifierV2:
    """MNIST Classifier v2.0 with reliability & observability."""
    
    VERSION = "2.0.0"
    MODEL_VERSION = "1.0"
    
    def __init__(
        self,
        model_path: str,
        log_dir: str = "logs",
        enable_circuit_breaker: bool = True
    ):
        """Initialize v2 classifier with enhanced reliability."""
        self.model_path = model_path
        self.logger = StructuredLogger("mnist_v2", log_dir)
        self.outbox = OutboxLogger(os.path.join(log_dir, "outbox.jsonl"))
        
        # Load model
        request_id = str(uuid.uuid4())
        try:
            self.weights = np.load(model_path, allow_pickle=True).item()
            self.w1 = self.weights['w1']  # 784 x 128
            self.b1 = self.weights['b1']  # 128
            self.w2 = self.weights['w2']  # 128 x 10
            self.b2 = self.weights['b2']  # 10
            
            self.logger.log_structured(
                "INFO", "model_loaded",
                request_id,
                {
                    "model_path": model_path,
                    "w1_shape": str(self.w1.shape),
                    "w2_shape": str(self.w2.shape)
                }
            )
        except Exception as e:
            self.logger.log_structured(
                "ERROR", "model_load_failed",
                request_id,
                {"error": str(e), "model_path": model_path}
            )
            raise FatalError(f"Failed to load model from {model_path}: {e}")
        
        # Circuit breaker for prediction (optional)
        self.circuit_breaker = (
            CircuitBreaker(CircuitBreakerConfig()) if enable_circuit_breaker else None
        )
        
        # Retry config
        self.preprocess_retry_config = RetryConfig(max_attempts=3, initial_delay=0.1)
        
        # Prediction cache
        self.cache = {}
    
    def _compute_image_hash(self, image_path: str) -> str:
        """Compute SHA256 hash of image file."""
        sha256_hash = hashlib.sha256()
        with open(image_path, 'rb') as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return f"sha256:{sha256_hash.hexdigest()[:16]}"
    
    def preprocess_image(self, image_path: str) -> np.ndarray:
        """
        Load and preprocess image for prediction.
        
        CRITICAL: Pixel normalization [0,1] is REQUIRED (v1.1 bug fix).
        Model trained on normalized inputs; any deviation causes incorrect predictions.
        
        Args:
            image_path: Path to grayscale image file (28x28)
            
        Returns:
            Preprocessed image as numpy array (784,) with values in [0, 1]
            
        Raises:
            FatalError: Image file not found or invalid format
            RetryableError: Transient I/O errors
        """
        try:
            # Input validation
            if not os.path.exists(image_path):
                raise FatalError(f"Image file not found: {image_path}")
            
            # Load image
            img = Image.open(image_path).convert('L')
            
            # Resize to 28x28 if needed
            if img.size != (28, 28):
                img = img.resize((28, 28), Image.Resampling.LANCZOS)
            
            # Convert to numpy array
            img = np.array(img)
            
            # ✅ CRITICAL FIX v1.1 BUG: Normalize to [0, 1]
            # v1.1 accidentally removed this line, causing 255x scale mismatch
            img = img / 255.0
            
            # Validate output range
            assert np.max(img) <= 1.0, f"Max pixel value {np.max(img)} > 1.0 (not normalized!)"
            assert np.min(img) >= 0.0, f"Min pixel value {np.min(img)} < 0.0"
            
            # Flatten to 784-dimensional vector
            img = img.flatten()
            
            return img
        
        except FatalError:
            raise
        except OSError as e:  # File I/O errors (transient)
            raise RetryableError(f"Transient I/O error reading {image_path}: {e}")
        except Exception as e:
            raise FatalError(f"Failed to preprocess image {image_path}: {e}")
    
    def _relu(self, x: np.ndarray) -> np.ndarray:
        """ReLU activation function."""
        return np.maximum(0, x)
    
    def _softmax(self, x: np.ndarray) -> np.ndarray:
        """Softmax activation function with numerical stability."""
        exp_x = np.exp(x - np.max(x))
        return exp_x / np.sum(exp_x)
    
    def _forward_pass(self, x: np.ndarray) -> Tuple[int, float, np.ndarray]:
        """
        Forward pass through neural network.
        
        Args:
            x: Preprocessed image (784,) with values in [0,1]
            
        Returns:
            (prediction, confidence, all_probabilities)
        """
        # Layer 1: 784 -> 128 with ReLU
        z1 = np.dot(x, self.w1) + self.b1
        a1 = self._relu(z1)
        
        # Layer 2: 128 -> 10 with Softmax
        z2 = np.dot(a1, self.w2) + self.b2
        probs = self._softmax(z2)
        
        # Get prediction and confidence
        prediction = np.argmax(probs)
        confidence = probs[prediction]
        
        return int(prediction), float(confidence), probs
    
    def predict(
        self,
        image_path: str,
        request_id: Optional[str] = None,
        timeout_s: float = 30.0
    ) -> PredictionResult:
        """
        Predict digit from image with reliability enhancements.
        
        Args:
            image_path: Path to input image
            request_id: Optional request ID for tracking; auto-generated if None
            timeout_s: Total timeout for prediction (includes retries)
            
        Returns:
            PredictionResult with prediction, confidence, latency, image_hash
            
        Raises:
            FatalError: Image not found or corrupted
            Exception: Timeout or circuit breaker open
        """
        if request_id is None:
            request_id = str(uuid.uuid4())
        
        start_time = time.time()
        
        try:
            self.logger.log_structured(
                "INFO", "prediction_start",
                request_id,
                {"image_path": image_path, "timeout_s": timeout_s}
            )
            
            # 1. Check cache
            image_hash = self._compute_image_hash(image_path)
            cache_key = f"{image_hash}:{self.MODEL_VERSION}"
            
            if cache_key in self.cache:
                latency_ms = (time.time() - start_time) * 1000
                self.logger.log_structured(
                    "INFO", "cache_hit",
                    request_id,
                    {"image_hash": image_hash, "latency_ms": latency_ms}
                )
                return self.cache[cache_key]
            
            # 2. Preprocess with retry
            def preprocess():
                return self.preprocess_image(image_path)
            
            elapsed = time.time() - start_time
            remaining_timeout = timeout_s - elapsed
            if remaining_timeout <= 0:
                raise TimeoutError(f"Timeout during preprocessing (elapsed {elapsed:.2f}s)")
            
            x = retry_with_backoff(
                preprocess,
                self.preprocess_retry_config,
                self.logger,
                request_id
            )
            
            # 3. Forward pass with optional circuit breaker
            def forward_pass():
                return self._forward_pass(x)
            
            elapsed = time.time() - start_time
            remaining_timeout = timeout_s - elapsed
            if remaining_timeout <= 0:
                raise TimeoutError(f"Timeout during forward pass (elapsed {elapsed:.2f}s)")
            
            if self.circuit_breaker:
                prediction, confidence, probs = self.circuit_breaker.call(forward_pass)
            else:
                prediction, confidence, probs = forward_pass()
            
            # 4. Build result
            latency_ms = (time.time() - start_time) * 1000
            result = PredictionResult(
                request_id=request_id,
                prediction=prediction,
                confidence=confidence,
                all_probabilities=probs.tolist(),
                latency_ms=latency_ms,
                image_hash=image_hash
            )
            
            # 5. Write to outbox (compensation/audit trail)
            event = PredictionEvent(
                request_id=request_id,
                image_hash=image_hash,
                prediction=prediction,
                confidence=confidence,
                model_version=self.MODEL_VERSION,
                input_scale="normalized[0,1]",
                latency_ms=latency_ms,
                timestamp=datetime.now(timezone.utc).isoformat()
            )
            self.outbox.write_event(event)
            
            # 6. Cache result
            self.cache[cache_key] = result
            
            self.logger.log_structured(
                "INFO", "prediction_success",
                request_id,
                {
                    "prediction": prediction,
                    "confidence": f"{confidence:.4f}",
                    "latency_ms": f"{latency_ms:.2f}",
                    "image_hash": image_hash
                }
            )
            
            return result
        
        except Exception as e:
            latency_ms = (time.time() - start_time) * 1000
            self.logger.log_structured(
                "ERROR", "prediction_failed",
                request_id,
                {
                    "error": str(e),
                    "error_type": type(e).__name__,
                    "latency_ms": f"{latency_ms:.2f}"
                }
            )
            raise
    
    def batch_predict(
        self,
        image_paths: List[str],
        request_ids: Optional[List[str]] = None,
        timeout_s: float = 60.0,
        continue_on_error: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Predict multiple images in batch.
        
        Args:
            image_paths: List of image paths
            request_ids: Optional list of request IDs
            timeout_s: Total timeout for batch
            continue_on_error: If True, skip failed images; if False, raise on first error
            
        Returns:
            List of prediction results or error objects
        """
        if request_ids is None:
            request_ids = [str(uuid.uuid4()) for _ in image_paths]
        
        batch_id = str(uuid.uuid4())
        start_time = time.time()
        
        self.logger.log_structured(
            "INFO", "batch_predict_start",
            batch_id,
            {"batch_size": len(image_paths), "timeout_s": timeout_s}
        )
        
        results = []
        per_image_timeout = timeout_s / len(image_paths) if image_paths else 0
        
        for i, (image_path, request_id) in enumerate(zip(image_paths, request_ids)):
            try:
                elapsed = time.time() - start_time
                remaining = timeout_s - elapsed
                
                if remaining <= 0:
                    raise TimeoutError(f"Batch timeout exceeded")
                
                result = self.predict(
                    image_path,
                    request_id=request_id,
                    timeout_s=min(per_image_timeout, remaining)
                )
                results.append(asdict(result))
            
            except Exception as e:
                error_result = {
                    "request_id": request_id,
                    "image_path": image_path,
                    "error": str(e),
                    "error_type": type(e).__name__
                }
                results.append(error_result)
                
                if not continue_on_error:
                    raise
        
        latency_ms = (time.time() - start_time) * 1000
        error_count = sum(1 for r in results if 'error' in r)
        
        self.logger.log_structured(
            "INFO", "batch_predict_end",
            batch_id,
            {
                "batch_size": len(image_paths),
                "error_count": error_count,
                "success_rate": f"{(1 - error_count/len(image_paths)):.2%}",
                "latency_ms": f"{latency_ms:.2f}"
            }
        )
        
        return results


# ============================================================================
# DEMO USAGE
# ============================================================================

def main():
    """Demo usage of v2 classifier."""
    import sys
    
    if len(sys.argv) < 3:
        print(f"MNIST Classifier v{MNISTClassifierV2.VERSION}")
        print("Usage: python mnist_classifier_v2.py <model_path> <image_path>")
        sys.exit(1)
    
    model_path = sys.argv[1]
    image_path = sys.argv[2]
    
    classifier = MNISTClassifierV2(model_path)
    result = classifier.predict(image_path)
    
    print(f"Request ID: {result.request_id}")
    print(f"Prediction: {result.prediction}")
    print(f"Confidence: {result.confidence:.4f}")
    print(f"Latency: {result.latency_ms:.2f}ms")


if __name__ == "__main__":
    main()

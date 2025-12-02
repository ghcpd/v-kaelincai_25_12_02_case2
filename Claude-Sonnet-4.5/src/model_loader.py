"""Model loading with retry and circuit breaker patterns."""

import numpy as np
import time
import logging
from typing import Dict, Any, Optional
from datetime import datetime, timedelta

try:
    from .exceptions import ModelLoadError, CircuitBreakerOpenError
except ImportError:
    from exceptions import ModelLoadError, CircuitBreakerOpenError

logger = logging.getLogger(__name__)


class CircuitBreaker:
    """Circuit breaker pattern for model operations."""
    
    def __init__(
        self,
        failure_threshold: int = 5,
        timeout_seconds: int = 30,
        success_threshold: int = 2
    ):
        """
        Initialize circuit breaker.
        
        Args:
            failure_threshold: Open circuit after this many failures
            timeout_seconds: Keep circuit open for this duration
            success_threshold: Close circuit after this many successes
        """
        self.failure_threshold = failure_threshold
        self.timeout_seconds = timeout_seconds
        self.success_threshold = success_threshold
        
        self.failure_count = 0
        self.success_count = 0
        self.state = "closed"  # closed, open, half_open
        self.opened_at: Optional[datetime] = None
    
    def call(self, func, *args, **kwargs):
        """Execute function with circuit breaker protection."""
        if self.state == "open":
            # Check if timeout has elapsed
            if datetime.now() - self.opened_at > timedelta(seconds=self.timeout_seconds):
                logger.info("Circuit breaker transitioning to half-open state")
                self.state = "half_open"
                self.success_count = 0
            else:
                logger.warning(f"Circuit breaker is open, rejecting call to {func.__name__}")
                raise CircuitBreakerOpenError()
        
        try:
            result = func(*args, **kwargs)
            self._on_success()
            return result
        except Exception as e:
            self._on_failure()
            raise
    
    def _on_success(self):
        """Handle successful call."""
        self.failure_count = 0
        
        if self.state == "half_open":
            self.success_count += 1
            if self.success_count >= self.success_threshold:
                logger.info("Circuit breaker closing after successful calls")
                self.state = "closed"
                self.success_count = 0
    
    def _on_failure(self):
        """Handle failed call."""
        self.failure_count += 1
        
        if self.failure_count >= self.failure_threshold:
            logger.error(
                f"Circuit breaker opening after {self.failure_count} failures",
                extra={"failure_threshold": self.failure_threshold}
            )
            self.state = "open"
            self.opened_at = datetime.now()


class ModelLoader:
    """Loads ML model with retry logic and circuit breaker."""
    
    _instance = None
    _model_cache: Optional[Dict[str, Any]] = None
    _circuit_breaker = CircuitBreaker(
        failure_threshold=5,
        timeout_seconds=30,
        success_threshold=2
    )
    
    def __new__(cls):
        """Singleton pattern for model loader."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    @classmethod
    def load_model(
        cls,
        model_path: str,
        max_retries: int = 3,
        retry_delays_ms: list = None
    ) -> Dict[str, Any]:
        """
        Load model with retry logic.
        
        Uses exponential backoff: 1s, 2s, 4s by default.
        Implements circuit breaker to fail fast during outages.
        
        Args:
            model_path: Path to .npy model file
            max_retries: Maximum retry attempts
            retry_delays_ms: List of delay durations in milliseconds
            
        Returns:
            Dictionary containing model weights (w1, b1, w2, b2)
            
        Raises:
            ModelLoadError: If loading fails after all retries
            CircuitBreakerOpenError: If circuit breaker is open
        """
        # Use cached model if available
        if cls._model_cache is not None:
            logger.debug("Using cached model")
            return cls._model_cache
        
        if retry_delays_ms is None:
            retry_delays_ms = [1000, 2000, 4000]  # Exponential backoff
        
        # Execute with circuit breaker protection
        try:
            result = cls._circuit_breaker.call(
                cls._load_with_retries,
                model_path,
                max_retries,
                retry_delays_ms
            )
            return result
        except CircuitBreakerOpenError:
            raise
        except Exception as e:
            raise ModelLoadError(f"Failed to load model: {str(e)}")
    
    @classmethod
    def _load_with_retries(
        cls,
        model_path: str,
        max_retries: int,
        retry_delays_ms: list
    ) -> Dict[str, Any]:
        """Internal method to load model with retries."""
        last_error = None
        
        for attempt in range(1, max_retries + 1):
            try:
                logger.info(
                    f"Loading model (attempt {attempt}/{max_retries})",
                    extra={"model_path": model_path, "attempt": attempt}
                )
                
                # Load model
                start_time = time.time()
                weights = np.load(model_path, allow_pickle=True).item()
                load_time_ms = (time.time() - start_time) * 1000
                
                # Validate structure
                required_keys = ["w1", "b1", "w2", "b2"]
                if not all(key in weights for key in required_keys):
                    raise ModelLoadError(
                        f"Invalid model structure. Expected keys: {required_keys}"
                    )
                
                # Cache model
                cls._model_cache = weights
                
                logger.info(
                    "Model loaded successfully",
                    extra={
                        "model_path": model_path,
                        "attempt": attempt,
                        "load_time_ms": load_time_ms,
                        "model_shape": {
                            "w1": weights["w1"].shape,
                            "w2": weights["w2"].shape
                        }
                    }
                )
                
                return weights
                
            except Exception as e:
                last_error = e
                logger.warning(
                    f"Model load failed (attempt {attempt}/{max_retries})",
                    extra={
                        "model_path": model_path,
                        "attempt": attempt,
                        "error": str(e),
                        "error_type": type(e).__name__
                    }
                )
                
                # Retry with delay (except on last attempt)
                if attempt < max_retries:
                    delay_ms = retry_delays_ms[min(attempt - 1, len(retry_delays_ms) - 1)]
                    logger.info(
                        f"Retrying in {delay_ms}ms...",
                        extra={"next_retry_ms": delay_ms}
                    )
                    time.sleep(delay_ms / 1000.0)
        
        # All retries exhausted
        raise ModelLoadError(
            f"Failed to load model after {max_retries} attempts: {str(last_error)}"
        )
    
    @classmethod
    def clear_cache(cls):
        """Clear cached model (useful for testing)."""
        cls._model_cache = None
        logger.info("Model cache cleared")

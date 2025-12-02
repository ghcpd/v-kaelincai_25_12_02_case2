"""Custom exceptions for prediction service v2."""


class PredictionServiceError(Exception):
    """Base exception for all prediction service errors."""
    
    def __init__(self, message: str, error_code: str, status_code: int = 500):
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        super().__init__(self.message)


class ValidationError(PredictionServiceError):
    """Raised when input validation fails."""
    
    def __init__(self, message: str):
        super().__init__(
            message=message,
            error_code="INVALID_INPUT",
            status_code=400
        )


class PreprocessingError(PredictionServiceError):
    """Raised when image preprocessing fails."""
    
    def __init__(self, message: str):
        super().__init__(
            message=message,
            error_code="PREPROCESSING_FAILED",
            status_code=500
        )


class InferenceError(PredictionServiceError):
    """Raised when model inference fails."""
    
    def __init__(self, message: str):
        super().__init__(
            message=message,
            error_code="INFERENCE_FAILED",
            status_code=500
        )


class ModelLoadError(PredictionServiceError):
    """Raised when model loading fails."""
    
    def __init__(self, message: str):
        super().__init__(
            message=message,
            error_code="MODEL_LOAD_FAILED",
            status_code=500
        )


class TimeoutError(PredictionServiceError):
    """Raised when operation exceeds timeout."""
    
    def __init__(self, message: str, operation: str):
        super().__init__(
            message=f"{operation} timed out: {message}",
            error_code="TIMEOUT",
            status_code=504
        )


class CircuitBreakerOpenError(PredictionServiceError):
    """Raised when circuit breaker is open."""
    
    def __init__(self, message: str = "Circuit breaker is open"):
        super().__init__(
            message=message,
            error_code="CIRCUIT_OPEN",
            status_code=503
        )

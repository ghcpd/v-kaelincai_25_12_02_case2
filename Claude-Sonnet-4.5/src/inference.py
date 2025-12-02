"""Neural network inference engine."""

import numpy as np
import logging
from typing import Tuple, List

try:
    from .exceptions import InferenceError
except ImportError:
    from exceptions import InferenceError

logger = logging.getLogger(__name__)


class InferenceEngine:
    """Executes neural network forward pass for digit classification."""
    
    NUM_CLASSES = 10  # Digits 0-9
    
    def __init__(self, weights: dict):
        """
        Initialize inference engine with model weights.
        
        Args:
            weights: Dictionary with keys w1, b1, w2, b2
        """
        self.w1 = weights["w1"]  # Shape: (784, 128)
        self.b1 = weights["b1"]  # Shape: (128,)
        self.w2 = weights["w2"]  # Shape: (128, 10)
        self.b2 = weights["b2"]  # Shape: (10,)
        
        logger.info(
            "Inference engine initialized",
            extra={
                "w1_shape": self.w1.shape,
                "w2_shape": self.w2.shape,
                "num_classes": self.NUM_CLASSES
            }
        )
    
    def predict(
        self,
        x: np.ndarray,
        request_id: str = None
    ) -> Tuple[int, float, List[float]]:
        """
        Predict digit from preprocessed image.
        
        Args:
            x: Preprocessed image array (784,) with values in [0, 1]
            request_id: Optional request ID for logging
            
        Returns:
            Tuple of (predicted_digit, confidence, all_probabilities)
            
        Raises:
            InferenceError: If inference fails
        """
        try:
            # Validate input shape
            if x.shape != (784,):
                raise InferenceError(
                    f"Expected input shape (784,), got {x.shape}"
                )
            
            # Validate input range (should be normalized)
            if x.max() > 1.0 or x.min() < 0.0:
                logger.warning(
                    f"Input not properly normalized: range [{x.min():.3f}, {x.max():.3f}]",
                    extra={"request_id": request_id}
                )
            
            # Layer 1: Linear + ReLU
            z1 = np.dot(x, self.w1) + self.b1
            a1 = self._relu(z1)
            
            # Layer 2: Linear + Softmax
            z2 = np.dot(a1, self.w2) + self.b2
            probabilities = self._softmax(z2)
            
            # Get prediction
            predicted_digit = int(np.argmax(probabilities))
            confidence = float(probabilities[predicted_digit])
            
            logger.info(
                "Inference completed",
                extra={
                    "request_id": request_id,
                    "prediction": predicted_digit,
                    "confidence": confidence,
                    "input_range": f"[{x.min():.3f}, {x.max():.3f}]"
                }
            )
            
            return predicted_digit, confidence, probabilities.tolist()
            
        except InferenceError:
            raise
        except Exception as e:
            raise InferenceError(f"Inference failed: {str(e)}")
    
    def _relu(self, x: np.ndarray) -> np.ndarray:
        """ReLU activation function."""
        return np.maximum(0, x)
    
    def _softmax(self, x: np.ndarray) -> np.ndarray:
        """
        Softmax activation function with numerical stability.
        
        Subtracts max value to prevent overflow.
        """
        exp_x = np.exp(x - np.max(x))
        return exp_x / np.sum(exp_x)
    
    def batch_predict(
        self,
        x_batch: np.ndarray,
        request_id: str = None
    ) -> List[Tuple[int, float, List[float]]]:
        """
        Predict multiple images in batch.
        
        Args:
            x_batch: Batch of preprocessed images (N, 784)
            request_id: Optional request ID for logging
            
        Returns:
            List of (predicted_digit, confidence, probabilities) tuples
            
        Raises:
            InferenceError: If batch inference fails
        """
        try:
            if x_batch.ndim != 2 or x_batch.shape[1] != 784:
                raise InferenceError(
                    f"Expected batch shape (N, 784), got {x_batch.shape}"
                )
            
            results = []
            for i, x in enumerate(x_batch):
                result = self.predict(x, request_id=f"{request_id}_batch_{i}")
                results.append(result)
            
            logger.info(
                "Batch inference completed",
                extra={
                    "request_id": request_id,
                    "batch_size": len(x_batch),
                    "predictions": [r[0] for r in results]
                }
            )
            
            return results
            
        except InferenceError:
            raise
        except Exception as e:
            raise InferenceError(f"Batch inference failed: {str(e)}")

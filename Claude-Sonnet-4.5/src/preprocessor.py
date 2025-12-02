"""Image preprocessing for MNIST classification."""

import numpy as np
from PIL import Image
import logging
from typing import Tuple

try:
    from .exceptions import PreprocessingError
except ImportError:
    from exceptions import PreprocessingError

logger = logging.getLogger(__name__)


class ImagePreprocessor:
    """Handles image preprocessing with proper normalization."""
    
    TARGET_SIZE = (28, 28)
    TARGET_CHANNELS = 1  # Grayscale
    PIXEL_NORMALIZATION_FACTOR = 255.0
    
    @classmethod
    def preprocess(cls, img: Image.Image, request_id: str = None) -> np.ndarray:
        """
        Preprocess image for model inference.
        
        CRITICAL: Always normalizes pixel values to [0, 1] range.
        This was the missing step in v1.1 that caused the regression bug.
        
        Args:
            img: PIL Image object (should be grayscale 28x28)
            request_id: Optional request ID for logging
            
        Returns:
            Preprocessed numpy array of shape (784,) with values in [0, 1]
            
        Raises:
            PreprocessingError: If preprocessing fails
        """
        try:
            # Convert to grayscale if needed
            if img.mode != 'L':
                img = img.convert('L')
                logger.debug(f"Converted image to grayscale", extra={"request_id": request_id})
            
            # Resize if needed
            if img.size != cls.TARGET_SIZE:
                img = img.resize(cls.TARGET_SIZE, Image.Resampling.LANCZOS)
                logger.debug(
                    f"Resized image to {cls.TARGET_SIZE}",
                    extra={"request_id": request_id}
                )
            
            # Convert to numpy array
            img_array = np.array(img, dtype=np.float32)
            
            # CRITICAL: Normalize pixel values to [0, 1] range
            # This step was missing in v1.1, causing all predictions to fail
            # Model was trained on normalized data, so this is essential
            img_array = img_array / cls.PIXEL_NORMALIZATION_FACTOR
            
            # Verify normalization (defensive check)
            if img_array.max() > 1.0 or img_array.min() < 0.0:
                raise PreprocessingError(
                    f"Normalization failed: pixel range [{img_array.min():.2f}, {img_array.max():.2f}] "
                    f"should be [0.0, 1.0]"
                )
            
            # Flatten to 784-dimensional vector
            img_flat = img_array.flatten()
            
            # Log preprocessing stats
            logger.info(
                "Preprocessing completed",
                extra={
                    "request_id": request_id,
                    "input_shape": img.size,
                    "output_shape": img_flat.shape,
                    "pixel_range": f"[{img_flat.min():.3f}, {img_flat.max():.3f}]",
                    "normalization_applied": True
                }
            )
            
            return img_flat
            
        except PreprocessingError:
            # Re-raise our own exceptions
            raise
        except Exception as e:
            raise PreprocessingError(f"Preprocessing failed: {str(e)}")
    
    @classmethod
    def verify_normalized(cls, img_array: np.ndarray) -> bool:
        """
        Verify that image array is properly normalized.
        
        Args:
            img_array: Numpy array to check
            
        Returns:
            True if normalized (values in [0, 1]), False otherwise
        """
        return img_array.min() >= 0.0 and img_array.max() <= 1.0

"""Unit tests for individual components."""

import pytest
import sys
import os
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from validators import ImageValidator
from preprocessor import ImagePreprocessor
from inference import InferenceEngine
from exceptions import ValidationError, PreprocessingError, InferenceError


class TestImageValidator:
    """Unit tests for ImageValidator."""
    
    def test_validate_file_path_nonexistent(self):
        """Should raise ValidationError for nonexistent file."""
        with pytest.raises(ValidationError) as exc_info:
            ImageValidator.validate_file_path("nonexistent.png")
        
        assert "not found" in str(exc_info.value).lower()
    
    def test_validate_file_path_directory(self):
        """Should raise ValidationError for directory."""
        with pytest.raises(ValidationError) as exc_info:
            ImageValidator.validate_file_path(".")
        
        assert "not a file" in str(exc_info.value).lower()
    
    def test_validate_image_wrong_size(self):
        """Should detect wrong image size."""
        img = Image.new('L', (32, 32), color=128)
        errors = ImageValidator.validate_image(img)
        
        assert len(errors) > 0
        assert "28x28" in errors[0]
    
    def test_validate_image_wrong_mode(self):
        """Should detect non-grayscale images."""
        img = Image.new('RGB', (28, 28), color=(128, 128, 128))
        errors = ImageValidator.validate_image(img)
        
        assert len(errors) > 0
        assert "grayscale" in errors[0].lower()
    
    def test_validate_image_correct(self):
        """Should pass validation for correct image."""
        img = Image.new('L', (28, 28), color=128)
        errors = ImageValidator.validate_image(img)
        
        assert len(errors) == 0


class TestImagePreprocessor:
    """Unit tests for ImagePreprocessor."""
    
    def test_preprocess_normalizes_pixels(self):
        """Should normalize pixels to [0, 1] range."""
        # Create image with known pixel values
        img = Image.new('L', (28, 28), color=255)
        
        preprocessed = ImagePreprocessor.preprocess(img)
        
        # Check normalization
        assert preprocessed.max() <= 1.0, "Max should be <= 1.0"
        assert preprocessed.min() >= 0.0, "Min should be >= 0.0"
        assert preprocessed.max() == pytest.approx(1.0, abs=0.01), \
            f"White pixels should normalize to ~1.0, got {preprocessed.max()}"
    
    def test_preprocess_flattens_correctly(self):
        """Should flatten to 784 dimensions."""
        img = Image.new('L', (28, 28), color=128)
        
        preprocessed = ImagePreprocessor.preprocess(img)
        
        assert preprocessed.shape == (784,), \
            f"Expected shape (784,), got {preprocessed.shape}"
    
    def test_preprocess_converts_to_grayscale(self):
        """Should convert non-grayscale to grayscale."""
        img = Image.new('RGB', (28, 28), color=(128, 128, 128))
        
        # Should not raise error, should convert
        preprocessed = ImagePreprocessor.preprocess(img)
        
        assert preprocessed.shape == (784,)
        assert preprocessed.max() <= 1.0
    
    def test_preprocess_resizes_if_needed(self):
        """Should resize images that aren't 28x28."""
        img = Image.new('L', (32, 32), color=128)
        
        preprocessed = ImagePreprocessor.preprocess(img)
        
        # Should still work after resize
        assert preprocessed.shape == (784,)
    
    def test_verify_normalized(self):
        """Test normalization verification."""
        normalized = np.array([0.0, 0.5, 1.0])
        not_normalized = np.array([0, 128, 255])
        
        assert ImagePreprocessor.verify_normalized(normalized) == True
        assert ImagePreprocessor.verify_normalized(not_normalized) == False


class TestInferenceEngine:
    """Unit tests for InferenceEngine."""
    
    def setup_method(self):
        """Create mock weights for testing."""
        self.mock_weights = {
            'w1': np.random.randn(784, 128) * 0.01,
            'b1': np.zeros(128),
            'w2': np.random.randn(128, 10) * 0.01,
            'b2': np.zeros(10)
        }
        self.engine = InferenceEngine(self.mock_weights)
    
    def test_predict_returns_valid_digit(self):
        """Should return digit 0-9."""
        x = np.random.rand(784)
        
        prediction, confidence, probs = self.engine.predict(x)
        
        assert 0 <= prediction <= 9, f"Prediction {prediction} out of range"
    
    def test_predict_returns_valid_confidence(self):
        """Should return confidence in [0, 1]."""
        x = np.random.rand(784)
        
        prediction, confidence, probs = self.engine.predict(x)
        
        assert 0.0 <= confidence <= 1.0, \
            f"Confidence {confidence} out of range"
    
    def test_predict_probabilities_sum_to_one(self):
        """Probabilities should sum to 1.0."""
        x = np.random.rand(784)
        
        prediction, confidence, probs = self.engine.predict(x)
        
        assert len(probs) == 10, "Should have 10 probabilities"
        assert abs(sum(probs) - 1.0) < 0.01, \
            f"Probabilities sum to {sum(probs)}, should be ~1.0"
    
    def test_predict_rejects_wrong_shape(self):
        """Should reject input with wrong shape."""
        x = np.random.rand(100)  # Wrong shape
        
        with pytest.raises(InferenceError) as exc_info:
            self.engine.predict(x)
        
        assert "shape" in str(exc_info.value).lower()
    
    def test_batch_predict(self):
        """Should handle batch predictions."""
        x_batch = np.random.rand(5, 784)
        
        results = self.engine.batch_predict(x_batch)
        
        assert len(results) == 5, "Should return 5 results"
        for prediction, confidence, probs in results:
            assert 0 <= prediction <= 9
            assert 0.0 <= confidence <= 1.0
            assert len(probs) == 10


class TestReLU:
    """Test activation functions."""
    
    def test_relu_negative_values(self):
        """ReLU should zero out negative values."""
        engine = InferenceEngine({
            'w1': np.zeros((784, 128)),
            'b1': np.zeros(128),
            'w2': np.zeros((128, 10)),
            'b2': np.zeros(10)
        })
        
        x = np.array([-1, 0, 1])
        result = engine._relu(x)
        
        assert result[0] == 0, "Negative should become 0"
        assert result[1] == 0, "Zero should stay 0"
        assert result[2] == 1, "Positive should stay same"


class TestSoftmax:
    """Test softmax function."""
    
    def test_softmax_sums_to_one(self):
        """Softmax output should sum to 1."""
        engine = InferenceEngine({
            'w1': np.zeros((784, 128)),
            'b1': np.zeros(128),
            'w2': np.zeros((128, 10)),
            'b2': np.zeros(10)
        })
        
        x = np.array([1.0, 2.0, 3.0])
        result = engine._softmax(x)
        
        assert abs(np.sum(result) - 1.0) < 1e-6, \
            "Softmax should sum to 1"
    
    def test_softmax_all_positive(self):
        """Softmax output should be all positive."""
        engine = InferenceEngine({
            'w1': np.zeros((784, 128)),
            'b1': np.zeros(128),
            'w2': np.zeros((128, 10)),
            'b2': np.zeros(10)
        })
        
        x = np.array([-5.0, 0.0, 5.0])
        result = engine._softmax(x)
        
        assert np.all(result > 0), "All softmax values should be > 0"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

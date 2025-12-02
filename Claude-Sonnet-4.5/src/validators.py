"""Input validation for image prediction."""

import os
from pathlib import Path
from typing import List
from PIL import Image

try:
    from .exceptions import ValidationError
except ImportError:
    from exceptions import ValidationError


class ImageValidator:
    """Validates input images for prediction."""
    
    # Configuration
    ALLOWED_FORMATS = {"PNG", "JPEG", "JPG"}
    REQUIRED_SIZE = (28, 28)
    MAX_FILE_SIZE_MB = 1
    REQUIRED_MODE = "L"  # Grayscale
    
    @classmethod
    def validate_file_path(cls, file_path: str) -> None:
        """
        Validate file path for security and accessibility.
        
        Args:
            file_path: Path to image file
            
        Raises:
            ValidationError: If path is invalid or inaccessible
        """
        # Check if path exists
        if not os.path.exists(file_path):
            raise ValidationError(f"File not found: {file_path}")
        
        # Check if it's a file (not directory)
        if not os.path.isfile(file_path):
            raise ValidationError(f"Path is not a file: {file_path}")
        
        # Sanitize path to prevent traversal attacks
        try:
            # Resolve to absolute path to handle relative paths safely
            real_path = os.path.realpath(os.path.abspath(file_path))
            # Check if resolved path tries to access system directories
            if real_path.startswith("/etc") or real_path.startswith("C:\\Windows"):
                raise ValidationError(f"Suspicious file path: {real_path}")
        except Exception as e:
            raise ValidationError(f"Invalid file path: {str(e)}")
        
        # Check file size
        file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
        if file_size_mb > cls.MAX_FILE_SIZE_MB:
            raise ValidationError(
                f"File size {file_size_mb:.2f}MB exceeds limit of {cls.MAX_FILE_SIZE_MB}MB"
            )
    
    @classmethod
    def validate_image(cls, img: Image.Image) -> List[str]:
        """
        Validate image properties.
        
        Args:
            img: PIL Image object
            
        Returns:
            List of validation error messages (empty if valid)
        """
        errors = []
        
        # Check format
        if img.format and img.format.upper() not in cls.ALLOWED_FORMATS:
            errors.append(
                f"Unsupported format '{img.format}'. Allowed: {', '.join(cls.ALLOWED_FORMATS)}"
            )
        
        # Check dimensions
        if img.size != cls.REQUIRED_SIZE:
            errors.append(
                f"Image must be {cls.REQUIRED_SIZE[0]}x{cls.REQUIRED_SIZE[1]} pixels, "
                f"got {img.size[0]}x{img.size[1]}"
            )
        
        # Check mode (grayscale)
        if img.mode not in [cls.REQUIRED_MODE, "LA"]:  # L or LA (with alpha)
            errors.append(
                f"Image must be grayscale (mode 'L'), got mode '{img.mode}'"
            )
        
        return errors
    
    @classmethod
    def validate(cls, file_path: str) -> Image.Image:
        """
        Perform complete validation and return loaded image.
        
        Args:
            file_path: Path to image file
            
        Returns:
            Validated PIL Image object
            
        Raises:
            ValidationError: If any validation fails
        """
        # Validate file path
        cls.validate_file_path(file_path)
        
        # Load image
        try:
            img = Image.open(file_path)
        except Exception as e:
            raise ValidationError(f"Failed to load image: {str(e)}")
        
        # Validate image properties
        errors = cls.validate_image(img)
        if errors:
            raise ValidationError("; ".join(errors))
        
        return img

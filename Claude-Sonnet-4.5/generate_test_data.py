"""
Test data generator for v2 prediction service.

Generates canonical test cases for integration testing.
"""

import json
import numpy as np
from PIL import Image
import os


def create_test_digit(digit: int, style: str = "standard") -> np.ndarray:
    """
    Create a 28x28 test image for a specific digit.
    
    Args:
        digit: Digit to draw (0-9)
        style: Drawing style ('standard', 'noisy', 'rotated')
        
    Returns:
        28x28 numpy array with pixel values 0-255
    """
    img = np.zeros((28, 28), dtype=np.uint8)
    
    if digit == 0:
        # Draw circle
        for i in range(7, 21):
            for j in range(10, 18):
                if (i - 14)**2 + (j - 14)**2 < 49 and (i - 14)**2 + (j - 14)**2 > 25:
                    img[i, j] = 255
    
    elif digit == 1:
        # Draw vertical line
        img[5:23, 13:15] = 255
        img[5:7, 11:13] = 255  # Top angle
    
    elif digit == 2:
        # Draw 2
        img[6, 10:18] = 255  # Top
        img[7:9, 17:19] = 255  # Right top
        img[12, 10:18] = 255  # Middle
        img[16:18, 10:12] = 255  # Left bottom
        img[20, 10:18] = 255  # Bottom
    
    elif digit == 3:
        # Draw 3
        img[6, 10:18] = 255  # Top
        img[7:12, 17:19] = 255  # Right top
        img[12, 10:18] = 255  # Middle
        img[13:18, 17:19] = 255  # Right bottom
        img[18, 10:18] = 255  # Bottom
    
    elif digit == 4:
        # Draw 4
        img[6:14, 10:12] = 255  # Left vertical
        img[12, 10:18] = 255  # Horizontal
        img[6:20, 16:18] = 255  # Right vertical
    
    elif digit == 5:
        # Draw 5
        img[6, 10:18] = 255  # Top
        img[7:12, 10:12] = 255  # Left top
        img[12, 10:18] = 255  # Middle
        img[13:18, 17:19] = 255  # Right bottom
        img[18, 10:18] = 255  # Bottom
    
    elif digit == 6:
        # Draw 6
        img[6, 10:18] = 255  # Top
        img[7:18, 10:12] = 255  # Left
        img[12, 10:18] = 255  # Middle
        img[13:18, 17:19] = 255  # Right bottom
        img[18, 10:18] = 255  # Bottom
    
    elif digit == 7:
        # Draw 7
        img[5, 8:20] = 255  # Top
        for i in range(15):
            row = 6 + i
            col = 19 - i
            if 0 <= row < 28 and 0 <= col < 28:
                img[row, col] = 255
                if col + 1 < 28:
                    img[row, col + 1] = 255
    
    elif digit == 8:
        # Draw 8 (two circles)
        for i in range(6, 13):
            for j in range(10, 18):
                if (i - 9.5)**2 + (j - 14)**2 < 16 and (i - 9.5)**2 + (j - 14)**2 > 9:
                    img[i, j] = 255
        for i in range(13, 20):
            for j in range(10, 18):
                if (i - 16.5)**2 + (j - 14)**2 < 16 and (i - 16.5)**2 + (j - 14)**2 > 9:
                    img[i, j] = 255
    
    elif digit == 9:
        # Draw 9
        img[6, 10:18] = 255  # Top
        img[7:12, 10:12] = 255  # Left top
        img[7:18, 17:19] = 255  # Right
        img[12, 10:18] = 255  # Middle
        img[18, 10:18] = 255  # Bottom
    
    # Add noise if requested
    if style == "noisy":
        noise = np.random.randint(0, 50, (28, 28), dtype=np.uint8)
        img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    
    return img


def generate_test_data():
    """Generate comprehensive test dataset."""
    os.makedirs("data", exist_ok=True)
    
    test_cases = []
    
    # Generate standard test images for each digit
    for digit in range(10):
        filename = f"test_digit_{digit}.png"
        filepath = os.path.join("data", filename)
        
        img_array = create_test_digit(digit)
        img = Image.fromarray(img_array, mode='L')
        img.save(filepath)
        
        test_cases.append({
            "id": f"standard_digit_{digit}",
            "filename": filename,
            "expected_digit": digit,
            "expected_confidence_min": 0.5,
            "description": f"Standard drawing of digit {digit}"
        })
    
    # Generate edge cases
    # 1. All black image
    black_img = np.zeros((28, 28), dtype=np.uint8)
    black_path = os.path.join("data", "test_all_black.png")
    Image.fromarray(black_img, mode='L').save(black_path)
    test_cases.append({
        "id": "edge_all_black",
        "filename": "test_all_black.png",
        "expected_digit": None,  # Undefined behavior
        "expected_confidence_min": 0.0,
        "description": "All black pixels (edge case)"
    })
    
    # 2. All white image
    white_img = np.full((28, 28), 255, dtype=np.uint8)
    white_path = os.path.join("data", "test_all_white.png")
    Image.fromarray(white_img, mode='L').save(white_path)
    test_cases.append({
        "id": "edge_all_white",
        "filename": "test_all_white.png",
        "expected_digit": None,  # Undefined behavior
        "expected_confidence_min": 0.0,
        "description": "All white pixels (edge case)"
    })
    
    # 3. Noisy digit 7
    noisy_img = create_test_digit(7, style="noisy")
    noisy_path = os.path.join("data", "test_digit_7_noisy.png")
    Image.fromarray(noisy_img, mode='L').save(noisy_path)
    test_cases.append({
        "id": "noisy_digit_7",
        "filename": "test_digit_7_noisy.png",
        "expected_digit": 7,
        "expected_confidence_min": 0.3,  # Lower confidence due to noise
        "description": "Digit 7 with added noise"
    })
    
    # Save test data manifest
    manifest = {
        "version": "2.0.0",
        "generated_at": "2025-12-02",
        "total_cases": len(test_cases),
        "test_cases": test_cases
    }
    
    with open("data/test_data.json", "w") as f:
        json.dump(manifest, f, indent=2)
    
    print(f"✅ Generated {len(test_cases)} test cases")
    print(f"📁 Saved to data/test_data.json")
    
    return manifest


if __name__ == "__main__":
    generate_test_data()

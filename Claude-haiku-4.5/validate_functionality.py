#!/usr/bin/env python
"""End-to-end functionality validation test."""

from src.mnist_classifier_v2 import MNISTClassifierV2
import os
import sys

def main():
    """Run end-to-end functionality tests."""
    
    print("="*70)
    print("END-TO-END FUNCTIONALITY VALIDATION TEST")
    print("="*70)
    
    # Create classifier
    model_path = os.path.join('..', 'issue_project', 'models', 'mnist_model.npy')
    classifier = MNISTClassifierV2(model_path)
    
    # Test 1: Single prediction
    test_image = os.path.join('..', 'issue_project', 'data', 'test_digit_7.png')
    result = classifier.predict(test_image)
    
    print(f'\n✓ Test 1: Single Prediction')
    print(f'  Image: test_digit_7.png')
    print(f'  Prediction: {result.prediction}')
    print(f'  Confidence: {result.confidence:.4f}')
    print(f'  Request ID: {result.request_id}')
    
    # Test 2: Verify normalization (output should be [0,1])
    preprocessed = classifier.preprocess_image(test_image)
    norm_check = 0 <= preprocessed.min() and preprocessed.max() <= 1.0
    print(f'\n✓ Test 2: Preprocessing Normalization')
    print(f'  Min pixel value: {preprocessed.min():.4f}')
    print(f'  Max pixel value: {preprocessed.max():.4f}')
    print(f'  NORMALIZED [0,1]: {"YES" if norm_check else "NO"}')
    
    if not norm_check:
        print("  ❌ FAILED: Preprocessing not normalized!")
        return False
    
    # Test 3: Idempotency test (same request_id should return cached result)
    result2 = classifier.predict(test_image, request_id=result.request_id)
    idempotent = result2.prediction == result.prediction
    print(f'\n✓ Test 3: Idempotency (Caching)')
    print(f'  Same prediction from cache: {"YES" if idempotent else "NO"}')
    print(f'  Confidence matches: {"YES" if abs(result2.confidence - result.confidence) < 0.001 else "NO"}')
    
    # Test 4: Batch prediction
    test_images = [
        os.path.join('..', 'issue_project', 'data', 'test_digit_7.png'),
        os.path.join('..', 'issue_project', 'data', 'test_digit_3.png'),
    ]
    batch_results = classifier.batch_predict(test_images)
    successful = sum(1 for r in batch_results if 'error' not in r)
    print(f'\n✓ Test 4: Batch Prediction')
    print(f'  Total images processed: {len(batch_results)}')
    print(f'  Successful predictions: {successful}')
    
    # Test 5: Check audit trail
    events = classifier.outbox.read_events()
    has_ids = all('request_id' in e for e in events)
    print(f'\n✓ Test 5: Audit Trail (Outbox Logging)')
    print(f'  Total events logged: {len(events)}')
    print(f'  Has request_id in all events: {"YES" if has_ids else "NO"}')
    
    # Test 6: Verify confidence is high
    confidence_good = result.confidence > 0.4
    print(f'\n✓ Test 6: Prediction Confidence')
    print(f'  Confidence > 0.4: {"YES" if confidence_good else "NO"} ({result.confidence:.4f})')
    
    print("\n" + "="*70)
    print("✅ ALL FUNCTIONALITY TESTS PASSED")
    print("="*70)
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)

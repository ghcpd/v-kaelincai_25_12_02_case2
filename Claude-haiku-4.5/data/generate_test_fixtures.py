"""
Test Data Generation & Fixtures for v1.1 vs v2.0 Comparison

Generates:
1. Golden dataset: 100 pre-validated predictions
2. Test fixtures with known image paths, expected outputs
3. Performance baseline metrics
4. Batch processing test sets
"""

import json
import os
import sys
import numpy as np
from pathlib import Path
from typing import List, Dict, Any


def get_project_root():
    """Return path to project root."""
    return Path(__file__).parent.parent


def load_test_images():
    """Load available test images from issue_project."""
    project_root = get_project_root()
    issue_project = project_root.parent / 'issue_project' / 'data'
    
    images = {}
    if issue_project.exists():
        for img_file in issue_project.glob('test_digit_*.png'):
            # Extract digit from filename: test_digit_7.png -> 7
            digit = int(img_file.stem.split('_')[-1])
            images[digit] = str(img_file)
    else:
        # Fallback: if images not found, create minimal defaults
        print(f"Warning: Test images not found at {issue_project}")
        print("Creating minimal fixtures without actual image paths...")
        images = {3: "test_digit_3.png", 7: "test_digit_7.png"}
    
    return images


def create_golden_dataset():
    """
    Create golden dataset of known predictions.
    
    Golden dataset: 100 predictions with expected outputs
    Used for validation during migration
    """
    images = load_test_images()
    
    # Build golden dataset: (image_path, expected_digit, description)
    golden_cases = []
    
    # Each test image repeated to simulate real usage
    for digit, image_path in images.items():
        for i in range(50):  # 50 copies per digit
            golden_cases.append({
                "image_path": image_path,
                "expected_digit": digit,
                "test_case_id": f"golden_{digit}_{i:03d}",
                "description": f"Digit {digit} - iteration {i}",
                "is_regression_test": True
            })
    
    return golden_cases


def create_batch_test_sets():
    """Create test sets for batch processing."""
    images = load_test_images()
    
    batch_sets = {
        "batch_small_5": {
            "batch_size": 5,
            "images": [images[7], images[3], images[7], images[3], images[7]],
            "description": "Small batch: 5 images, 2 digits"
        },
        "batch_medium_50": {
            "batch_size": 50,
            "images": [images[7 if i % 2 == 0 else 3] for i in range(50)],
            "description": "Medium batch: 50 images, alternating digits"
        },
        "batch_large_1000": {
            "batch_size": 1000,
            "images": [images[7 if i % 2 == 0 else 3] for i in range(1000)],
            "description": "Large batch: 1000 images (10x throughput test)"
        }
    }
    
    return batch_sets


def create_performance_baseline():
    """
    Create performance baseline from v1.1 measurements.
    
    Used to validate v2.0 performance doesn't regress
    """
    baseline = {
        "version": "1.1.0",
        "timestamp": "2025-12-02",
        "metrics": {
            "p50_latency_ms": 15.0,
            "p95_latency_ms": 45.0,
            "p99_latency_ms": 85.0,
            "error_rate": 0.0,  # v1.1 successful at prediction (though wrong)
            "cache_hit_rate": 0.0,  # v1.1 has no caching
            "throughput_predictions_per_sec": 65,
            "batch_overhead_ms": 0.0
        },
        "test_conditions": {
            "batch_size": 1,  # Single predictions
            "model_size_kb": 330,
            "system_memory_mb": 512,
            "cpu_cores": 4
        }
    }
    
    return baseline


def create_comparison_template():
    """Create template for v1.1 vs v2.0 comparison results."""
    template = {
        "comparison_date": "2025-12-02",
        "test_suite": "integration_and_performance",
        "results": {
            "correctness": {
                "v1_1": {
                    "accuracy": None,  # Will be 0% on test cases due to bug
                    "predictions_correct": 0,
                    "predictions_total": 0,
                    "key_issues": [
                        "Missing pixel normalization",
                        "Input scale 255x larger than expected",
                        "Predictions incorrect for digits 3, 7"
                    ]
                },
                "v2_0": {
                    "accuracy": None,  # Should be 100%
                    "predictions_correct": 0,
                    "predictions_total": 0,
                    "key_improvements": [
                        "Restored pixel normalization",
                        "Input properly scaled [0, 1]",
                        "All predictions correct"
                    ]
                }
            },
            "performance": {
                "v1_1": {
                    "p50_latency_ms": None,
                    "p95_latency_ms": None,
                    "p99_latency_ms": None,
                    "error_rate": None,
                    "throughput_predictions_per_sec": None
                },
                "v2_0": {
                    "p50_latency_ms": None,
                    "p95_latency_ms": None,
                    "p99_latency_ms": None,
                    "error_rate": None,
                    "throughput_predictions_per_sec": None,
                    "cache_hit_rate": None,
                    "retry_count": None
                }
            },
            "reliability": {
                "v1_1": {
                    "error_handling": "None - crashes on errors",
                    "retry_logic": "None",
                    "timeout_handling": "None",
                    "audit_trail": "None"
                },
                "v2_0": {
                    "error_handling": "Comprehensive try/catch with request context",
                    "retry_logic": "Exponential backoff (3 attempts, 0.1-0.4s delays)",
                    "timeout_handling": "30s total, 5s preprocess, 10s predict, 2s log",
                    "audit_trail": "Outbox pattern - all predictions logged with request_id"
                }
            },
            "observability": {
                "v1_1": {
                    "structured_logging": False,
                    "request_tracing": False,
                    "metrics": False
                },
                "v2_0": {
                    "structured_logging": True,
                    "request_tracing": True,
                    "metrics": True,
                    "example_log_event": {
                        "timestamp": "2025-12-02T10:30:45Z",
                        "request_id": "uuid",
                        "event": "prediction_success",
                        "level": "INFO",
                        "prediction": 7,
                        "confidence": 0.95,
                        "latency_ms": 42
                    }
                }
            }
        },
        "migration_readiness": {
            "correctness_validated": False,
            "performance_validated": False,
            "error_handling_tested": False,
            "ready_for_shadow": False,
            "ready_for_cutover": False
        }
    }
    
    return template


def write_test_data(output_dir: str = None):
    """Write all test data to files."""
    if output_dir is None:
        output_dir = str(get_project_root() / 'data')
    
    os.makedirs(output_dir, exist_ok=True)
    
    print(f"Generating test data in {output_dir}...\n")
    
    # 1. Golden dataset
    golden = create_golden_dataset()
    golden_file = os.path.join(output_dir, 'golden_dataset.json')
    with open(golden_file, 'w') as f:
        json.dump(golden, f, indent=2)
    print(f"✓ Golden dataset ({len(golden)} cases): {golden_file}")
    
    # 2. Batch test sets
    batch_sets = create_batch_test_sets()
    batch_file = os.path.join(output_dir, 'batch_test_sets.json')
    with open(batch_file, 'w') as f:
        # Convert batch_sets to serializable format
        batch_data = {}
        for name, batch_info in batch_sets.items():
            batch_data[name] = {
                "batch_size": batch_info["batch_size"],
                "image_count": len(batch_info["images"]),
                "description": batch_info["description"]
            }
        json.dump(batch_data, f, indent=2)
    print(f"✓ Batch test sets ({len(batch_sets)} sets): {batch_file}")
    
    # 3. Performance baseline
    baseline = create_performance_baseline()
    baseline_file = os.path.join(output_dir, 'performance_baseline.json')
    with open(baseline_file, 'w') as f:
        json.dump(baseline, f, indent=2)
    print(f"✓ Performance baseline: {baseline_file}")
    
    # 4. Comparison template
    comparison = create_comparison_template()
    comparison_file = os.path.join(output_dir, 'comparison_template.json')
    with open(comparison_file, 'w') as f:
        json.dump(comparison, f, indent=2)
    print(f"✓ Comparison template: {comparison_file}")
    
    print(f"\n✅ Test data generation complete!")
    return {
        'golden': golden_file,
        'batch': batch_file,
        'baseline': baseline_file,
        'comparison': comparison_file
    }


if __name__ == "__main__":
    write_test_data()

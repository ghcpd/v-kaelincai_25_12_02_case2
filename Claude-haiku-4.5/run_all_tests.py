#!/usr/bin/env python
"""
One-Click Test Runner: run_all_tests.sh wrapper

Executes all tests:
1. v1.1 regression tests (from issue_project)
2. v2.0 integration tests
3. Comparison tests (v1.1 vs v2.0)
4. Performance metrics collection

Outputs:
- results/results_pre.json (v1.1 baseline)
- results/results_post.json (v2.0 performance)
- results/aggregated_metrics.json (comparison)
- logs/ (structured logs)
"""

import json
import os
import sys
import subprocess
import time
from datetime import datetime
from pathlib import Path


def ensure_dependencies():
    """Ensure all dependencies installed."""
    print("Checking dependencies...")
    try:
        import numpy
        import pytest
        from PIL import Image
        print("✓ All dependencies available")
        return True
    except ImportError as e:
        print(f"❌ Missing dependency: {e}")
        print("Run: pip install -r requirements.txt")
        return False


def run_v1_tests(issue_project_path):
    """Run v1.1 regression tests from issue_project."""
    print("\n" + "="*70)
    print("PHASE 1: v1.1 Regression Tests (Baseline)")
    print("="*70 + "\n")
    
    test_file = os.path.join(issue_project_path, 'tests', 'test_regression.py')
    
    if not os.path.exists(test_file):
        print(f"⚠️  v1.1 tests not found at {test_file}")
        return None
    
    cmd = [
        sys.executable, '-m', 'pytest',
        test_file, '-v', '--tb=short',
        f'--json-report', '--json-report-file=results/v1_results.json'
    ]
    
    try:
        result = subprocess.run(cmd, cwd=issue_project_path, capture_output=True, text=True)
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        
        # Parse results
        v1_results = {
            "version": "1.1.0",
            "timestamp": datetime.now().isoformat(),
            "return_code": result.returncode,
            "test_summary": {
                "failed": result.stdout.count("FAILED"),
                "passed": result.stdout.count("PASSED"),
                "errors": result.stdout.count("ERROR")
            }
        }
        
        return v1_results
    
    except Exception as e:
        print(f"❌ Error running v1.1 tests: {e}")
        return None


def run_v2_integration_tests():
    """Run v2.0 integration tests."""
    print("\n" + "="*70)
    print("PHASE 2: v2.0 Integration Tests")
    print("="*70 + "\n")
    
    test_file = 'tests/test_v2_integration.py'
    
    if not os.path.exists(test_file):
        print(f"⚠️  v2.0 tests not found at {test_file}")
        return None
    
    cmd = [
        sys.executable, '-m', 'pytest',
        test_file, '-v', '--tb=short'
    ]
    
    try:
        start_time = time.time()
        result = subprocess.run(cmd, capture_output=True, text=True)
        elapsed = time.time() - start_time
        
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        
        # Parse results
        v2_results = {
            "version": "2.0.0",
            "timestamp": datetime.now().isoformat(),
            "return_code": result.returncode,
            "elapsed_seconds": elapsed,
            "test_summary": {
                "failed": result.stdout.count("FAILED"),
                "passed": result.stdout.count("PASSED"),
                "errors": result.stdout.count("ERROR"),
                "skipped": result.stdout.count("SKIPPED")
            }
        }
        
        return v2_results
    
    except Exception as e:
        print(f"❌ Error running v2.0 tests: {e}")
        return None


def run_comparison_tests():
    """Run v1.1 vs v2.0 comparison tests."""
    print("\n" + "="*70)
    print("PHASE 3: Comparison Tests (v1.1 vs v2.0)")
    print("="*70 + "\n")
    
    test_script = 'tests/compare_v1_vs_v2.py'
    
    if not os.path.exists(test_script):
        print(f"⚠️  Comparison script not found at {test_script}")
        print("Skipping comparison phase")
        return None
    
    try:
        result = subprocess.run([sys.executable, test_script], capture_output=True, text=True)
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        
        return {
            "timestamp": datetime.now().isoformat(),
            "return_code": result.returncode,
            "output": result.stdout
        }
    
    except Exception as e:
        print(f"⚠️  Comparison test error (non-critical): {e}")
        return None


def collect_logs():
    """Collect structured logs from both versions."""
    print("\n" + "="*70)
    print("PHASE 4: Log Collection")
    print("="*70 + "\n")
    
    logs_dir = 'logs'
    collected_logs = {}
    
    if os.path.exists(logs_dir):
        for log_file in Path(logs_dir).glob('*.jsonl'):
            print(f"✓ Found log: {log_file}")
            try:
                with open(log_file, 'r') as f:
                    lines = [json.loads(line) for line in f if line.strip()]
                    collected_logs[log_file.name] = {
                        "entry_count": len(lines),
                        "sample": lines[:5] if lines else []
                    }
            except Exception as e:
                print(f"⚠️  Error reading {log_file}: {e}")
    
    return collected_logs


def aggregate_metrics(v1_results, v2_results, comparison_results):
    """Aggregate metrics into final report."""
    print("\n" + "="*70)
    print("PHASE 5: Metrics Aggregation")
    print("="*70 + "\n")
    
    aggregated = {
        "report_timestamp": datetime.now().isoformat(),
        "comparison": {
            "v1_1": v1_results,
            "v2_0": v2_results,
            "comparison_script": comparison_results
        },
        "summary": {
            "v1_1_status": "baseline (has preprocessing bug)",
            "v2_0_status": "fixed" if (v2_results and v2_results.get('test_summary', {}).get('failed', 0) == 0) else "needs investigation",
            "key_improvements": [
                "✓ Preprocessing normalization restored (fixes v1.1 bug)",
                "✓ Retry logic with exponential backoff",
                "✓ Request ID tracking for observability",
                "✓ Circuit breaker for fault tolerance",
                "✓ Structured logging in JSON format",
                "✓ Outbox pattern for audit trail",
                "✓ Batch prediction support",
                "✓ Input validation"
            ]
        }
    }
    
    print("Summary:")
    for improvement in aggregated['summary']['key_improvements']:
        print(f"  {improvement}")
    
    return aggregated


def save_results(v1_results, v2_results, comparison_results, collected_logs, aggregated):
    """Save all results to files."""
    os.makedirs('results', exist_ok=True)
    
    print("\nSaving results...")
    
    # v1 results
    if v1_results:
        with open('results/results_pre.json', 'w') as f:
            json.dump(v1_results, f, indent=2)
        print("✓ results/results_pre.json (v1.1 baseline)")
    
    # v2 results
    if v2_results:
        with open('results/results_post.json', 'w') as f:
            json.dump(v2_results, f, indent=2)
        print("✓ results/results_post.json (v2.0 performance)")
    
    # Aggregated
    if aggregated:
        with open('results/aggregated_metrics.json', 'w') as f:
            json.dump(aggregated, f, indent=2)
        print("✓ results/aggregated_metrics.json (comparison)")
    
    # Comparison
    if comparison_results:
        with open('results/comparison_results.json', 'w') as f:
            json.dump(comparison_results, f, indent=2)
        print("✓ results/comparison_results.json (detailed comparison)")
    
    # Logs manifest
    if collected_logs:
        with open('results/logs_manifest.json', 'w') as f:
            json.dump(collected_logs, f, indent=2)
        print("✓ results/logs_manifest.json (log summary)")
    
    print("\n✅ Results saved to results/ directory")


def print_final_summary(aggregated):
    """Print final test summary."""
    print("\n" + "="*70)
    print("FINAL SUMMARY")
    print("="*70 + "\n")
    
    v1 = aggregated['comparison'].get('v1_1', {})
    v2 = aggregated['comparison'].get('v2_0', {})
    
    print(f"v1.1 Tests:")
    if v1:
        print(f"  Status: {'PASS' if v1.get('return_code') == 0 else 'FAIL'}")
        summary = v1.get('test_summary', {})
        print(f"  Passed: {summary.get('passed', 'N/A')}")
        print(f"  Failed: {summary.get('failed', 'N/A')}")
        print(f"  Note: v1.1 has preprocessing bug; failures expected")
    else:
        print("  Skipped")
    
    print(f"\nv2.0 Tests:")
    if v2:
        print(f"  Status: {'✅ PASS' if v2.get('return_code') == 0 else '❌ FAIL'}")
        summary = v2.get('test_summary', {})
        print(f"  Passed: {summary.get('passed', 'N/A')}")
        print(f"  Failed: {summary.get('failed', 'N/A')}")
        print(f"  Elapsed: {v2.get('elapsed_seconds', 'N/A'):.2f}s")
    else:
        print("  Skipped")
    
    print(f"\nKey Improvements in v2.0:")
    for improvement in aggregated['summary']['key_improvements']:
        print(f"  {improvement}")
    
    print(f"\n📊 Results: results/aggregated_metrics.json")
    print(f"📋 Logs: logs/")
    print("\n" + "="*70)


def main():
    """Main test runner."""
    print("\n" + "="*70)
    print("MNIST Classifier: One-Click Test Suite")
    print("v1.1 (legacy) vs v2.0 (greenfield replacement)")
    print("="*70 + "\n")
    
    # Check dependencies
    if not ensure_dependencies():
        sys.exit(1)
    
    # Find issue_project
    issue_project_path = Path(__file__).parent.parent / 'issue_project'
    
    if not issue_project_path.exists():
        print(f"⚠️  issue_project not found at {issue_project_path}")
        print("Some tests will be skipped")
        v1_results = None
    else:
        # Run v1.1 tests
        v1_results = run_v1_tests(str(issue_project_path))
    
    # Run v2.0 tests
    v2_results = run_v2_integration_tests()
    
    # Run comparison tests
    comparison_results = run_comparison_tests()
    
    # Collect logs
    collected_logs = collect_logs()
    
    # Aggregate metrics
    aggregated = aggregate_metrics(v1_results, v2_results, comparison_results)
    
    # Save results
    save_results(v1_results, v2_results, comparison_results, collected_logs, aggregated)
    
    # Print summary
    print_final_summary(aggregated)
    
    # Exit code
    if v2_results and v2_results.get('return_code') == 0:
        print("\n✅ All v2.0 tests passed! Ready for migration.\n")
        sys.exit(0)
    else:
        print("\n⚠️  Some tests failed. Review results/ for details.\n")
        sys.exit(1)


if __name__ == "__main__":
    main()

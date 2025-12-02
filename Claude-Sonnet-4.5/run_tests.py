"""
One-click test runner for all scenarios.

Runs unit tests, integration tests, and generates reports.
"""

import subprocess
import sys
import json
import time
from datetime import datetime
import os


def run_command(cmd, description):
    """Run a command and capture output."""
    print(f"\n{'='*60}")
    print(f"🔄 {description}")
    print(f"{'='*60}")
    
    start_time = time.time()
    
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            capture_output=True,
            text=True,
            timeout=120
        )
        
        elapsed = time.time() - start_time
        
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        
        success = result.returncode == 0
        
        if success:
            print(f"✅ {description} - PASSED ({elapsed:.2f}s)")
        else:
            print(f"❌ {description} - FAILED ({elapsed:.2f}s)")
        
        return {
            "description": description,
            "command": cmd,
            "success": success,
            "duration_seconds": elapsed,
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr
        }
        
    except subprocess.TimeoutExpired:
        print(f"❌ {description} - TIMEOUT")
        return {
            "description": description,
            "command": cmd,
            "success": False,
            "duration_seconds": 120,
            "error": "Timeout after 120s"
        }
    except Exception as e:
        print(f"❌ {description} - ERROR: {str(e)}")
        return {
            "description": description,
            "command": cmd,
            "success": False,
            "error": str(e)
        }


def main():
    """Run all tests and generate report."""
    print("╔═══════════════════════════════════════════════════════════╗")
    print("║       MNIST Classifier v2.0 - Test Suite Runner         ║")
    print("╚═══════════════════════════════════════════════════════════╝")
    
    results = []
    
    # 1. Generate test data
    results.append(run_command(
        "python generate_test_data.py",
        "Generate test data"
    ))
    
    # 2. Run unit tests
    results.append(run_command(
        "pytest tests/test_unit.py -v --tb=short",
        "Unit tests"
    ))
    
    # 3. Run integration tests
    results.append(run_command(
        "pytest tests/test_integration.py -v --tb=short",
        "Integration tests"
    ))
    
    # 4. Run with coverage (if available)
    results.append(run_command(
        "pytest tests/ --tb=short",
        "Full test suite"
    ))
    
    # Generate summary report
    print("\n\n" + "="*60)
    print("📊 TEST SUMMARY")
    print("="*60)
    
    total = len(results)
    passed = sum(1 for r in results if r["success"])
    failed = total - passed
    
    for i, result in enumerate(results, 1):
        status = "✅ PASS" if result["success"] else "❌ FAIL"
        duration = result.get("duration_seconds", 0)
        print(f"{i}. {status} - {result['description']} ({duration:.2f}s)")
    
    print(f"\n{'='*60}")
    print(f"Total: {total} | Passed: {passed} | Failed: {failed}")
    
    success_rate = (passed / total * 100) if total > 0 else 0
    print(f"Success Rate: {success_rate:.1f}%")
    print(f"{'='*60}")
    
    # Save detailed results
    os.makedirs("results", exist_ok=True)
    
    report = {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "version": "2.0.0",
        "summary": {
            "total_tests": total,
            "passed": passed,
            "failed": failed,
            "success_rate": success_rate
        },
        "results": results
    }
    
    with open("results/test_results.json", "w") as f:
        json.dump(report, f, indent=2)
    
    print(f"\n📄 Detailed results saved to: results/test_results.json")
    
    # Exit with appropriate code
    sys.exit(0 if failed == 0 else 1)


if __name__ == "__main__":
    main()

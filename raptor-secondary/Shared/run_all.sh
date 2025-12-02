#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)

# Legacy
python "$ROOT_DIR/Shared/collect_legacy_results.py"

# v2
python -m pytest -q -C "$ROOT_DIR"
python "$ROOT_DIR/run_tests.py"

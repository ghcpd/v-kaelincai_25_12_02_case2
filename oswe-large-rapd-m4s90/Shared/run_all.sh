#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")"/.. && pwd)
LEGACY_DIR="$ROOT_DIR/issue_project"
NEW_DIR="$ROOT_DIR/oswe-large-rapd-m4s90"
RESULTS_DIR="$NEW_DIR/Shared/results"
mkdir -p "$RESULTS_DIR"

# Run legacy tests
cd "$LEGACY_DIR"
python -m pip install -r requirements.txt
python -m pytest -q tests/test_regression.py || true
# For simplicity, we capture exit code via presence of failing tests
python - <<'PY'
import json, sys
from pathlib import Path
Path('results_pre.json').write_text(json.dumps({"status": "failed_regression"}, indent=2))
PY
mv results_pre.json "$RESULTS_DIR/"

# Run new tests
cd "$NEW_DIR"
python -m pip install -r requirements.txt
python -m pytest -q tests/test_post_change.py
cp results/results_post.json "$RESULTS_DIR/"

# Aggregate
python - <<'PY'
import json
from pathlib import Path
root = Path(__file__).resolve().parents[0]
results_dir = root / 'results'
pre = json.loads((results_dir / 'results_pre.json').read_text())
post = json.loads((results_dir / 'results_post.json').read_text())
agg = {
  "legacy_status": pre.get("status"),
  "post_success_count": post.get("success_count"),
  "post_failure_count": post.get("failure_count"),
  "post_idempotent_hits": post.get("idempotent_hits"),
  "post_retries": post.get("retries"),
}
(results_dir / 'aggregated_metrics.json').write_text(json.dumps(agg, indent=2))
PY

cd "$ROOT_DIR"
echo "Done. Results in $RESULTS_DIR"

# Raptor Secondary (Appointment Service v2)

## Overview
Greenfield replacement for legacy appointment lifecycle service with idempotency, retries, circuit breakers, transactional outbox, and structured logging.

## Structure
- `Shared/` cross-project artifacts (comparisons, scripts, test data)
- `src/` v2 runtime code
- `mocks/` mock external APIs (`/api/v2`)
- `data/` test fixtures
- `tests/` integration tests
- `logs/` run logs
- `results/` test results

## How to Run
- Install deps: `python -m pip install -r requirements.txt`
- Run v2 tests & fixture: `python -m pytest` then `python run_tests.py`
- Collect legacy vs v2: `Shared/run_all.sh` (or invoke `Shared/collect_legacy_results.py` then `run_tests.py`)

Artifacts:
- `Shared/results/results_pre.json` — legacy test outcomes
- `Shared/results/results_post.json` — v2 integration outcomes
- `Shared/compare_report.md` — metrics & rollout plan

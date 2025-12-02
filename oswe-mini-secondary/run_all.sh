#!/usr/bin/env bash
set -e
echo "Installing requirements..."
python -m pip install -r requirements.txt
echo "Running unit tests..."
python -m pytest -q
echo "Running scenario runner..."
python run_scenarios.py
echo "Aggregating results..."
python scripts/aggregate_results.py
echo "Done. See results/ for artifacts."

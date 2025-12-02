param(
    [string]$PythonPath = "python"
)
$ErrorActionPreference = "Stop"
& $PythonPath -m pytest -q
& $PythonPath run_tests.py

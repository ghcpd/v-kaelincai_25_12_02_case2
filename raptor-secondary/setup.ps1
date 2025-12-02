param(
    [string]$PythonPath = "python"
)
$ErrorActionPreference = "Stop"
& $PythonPath -m pip install -r requirements.txt

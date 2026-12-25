# Installs dependencies if needed, then starts the dashboard.
# Usage: powershell -ExecutionPolicy Bypass -File scripts\start.ps1

$projectRoot = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { $python = "python" }

& $python -c "import importlib.util, sys; sys.exit(importlib.util.find_spec('streamlit') is None)"
if ($LASTEXITCODE -ne 0) {
  & $python -m pip install -r (Join-Path $projectRoot "requirements.txt")
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

& $python (Join-Path $projectRoot "scripts\run_ui.py") @args
exit $LASTEXITCODE

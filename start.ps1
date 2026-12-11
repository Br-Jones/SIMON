$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:SIMON_LAN = "0"
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    py -3.11 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Install Python 3.11 first." }
}
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }
& .\.venv\Scripts\python.exe -m uvicorn server.app:app --host 127.0.0.1 --port 8000

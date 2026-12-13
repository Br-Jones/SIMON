param([string]$Device="cpu")
$ErrorActionPreference="Stop"
Set-Location $PSScriptRoot
py -3.11 -m venv .retrieval-venv
if ($LASTEXITCODE -ne 0) { throw "Could not create optional retrieval environment" }
$python=(Resolve-Path ".retrieval-venv\Scripts\python.exe").Path
& $python -m pip install "numpy==1.26.4" "transformers==4.57.1" "sentence-transformers==5.1.2"
if ($LASTEXITCODE -ne 0) { throw "Optional neural dependencies failed to install" }
$env:SIMON_RETRIEVAL_DEVICE=$Device
& $python server/retrieval_worker.py --setup
if ($LASTEXITCODE -ne 0) { throw "Neural smoke test failed. Keep using BM25; do not configure SIMON_RETRIEVAL_PYTHON." }
& $python server/qa_worker.py --setup
if ($LASTEXITCODE -ne 0) { throw "Specialized QA smoke test failed. Do not configure the QA worker until this is resolved." }
Write-Host "Neural and QA smoke tests passed. Set in your SIMON startup shell:"
Write-Host ('$env:SIMON_RETRIEVAL_PYTHON = "'+$python+'"')
Write-Host ('$env:SIMON_RETRIEVAL_DEVICE = "'+$Device+'"')

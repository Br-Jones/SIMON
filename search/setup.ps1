$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw "Docker is not installed. Use a supported Linux Docker host or install a compatible Docker runtime first." }
docker info | Out-Null
if ($LASTEXITCODE -ne 0) { throw "Docker is not running or unavailable." }
New-Item -ItemType Directory -Force -Path config | Out-Null
if (-not (Test-Path config/settings.yml)) {
    $secret = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
    (Get-Content settings.example.yml -Raw).Replace("replace-with-local-random-secret",$secret) | Set-Content config/settings.yml -Encoding ascii
}
docker compose up -d
if ($LASTEXITCODE -ne 0) { throw "SearXNG failed to start." }
Write-Host "Test http://127.0.0.1:8082/search?q=Mount%20Everest&format=json after startup."
Write-Host 'In the PowerShell window used to start SIMON: $env:SIMON_SEARXNG_URL = "http://127.0.0.1:8082"'

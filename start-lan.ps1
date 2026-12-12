param([Parameter(Mandatory=$true)][string]$LanIP,[switch]$SkipInstall,[switch]$NoPassword)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$ip = Get-NetIPAddress -AddressFamily IPv4 -IPAddress $LanIP -ErrorAction SilentlyContinue
if (-not $ip) { throw "Choose an IPv4 address assigned to this server (ipconfig)." }
$parts = $LanIP.Split(".")
if ($parts.Length -ne 4 -or -not ($parts[0] -eq "10" -or ($parts[0] -eq "192" -and $parts[1] -eq "168") -or ($parts[0] -eq "172" -and [int]$parts[1] -ge 16 -and [int]$parts[1] -le 31))) { throw "Use a private LAN IPv4 address." }
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    py -3.11 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Install Python 3.11 first." }
}
if (-not $SkipInstall) {
    & .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }
}
try {
    $env:SIMON_LAN_NO_PASSWORD = "0"
    if ($NoPassword) {
        $env:SIMON_LAN_NO_PASSWORD = "1"
        Remove-Item Env:SIMON_LAN_PASSWORD -ErrorAction SilentlyContinue
        Write-Warning "TEST MODE: Anyone on the reachable private network can access SIMON and its local data."
    } else {
        $secure = Read-Host "Set SIMON LAN password (at least 16 characters)" -AsSecureString
        $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
        try {
            $env:SIMON_LAN_PASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
        } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
        if ($env:SIMON_LAN_PASSWORD.Length -lt 16) { throw "Password must be at least 16 characters." }
    }
    $env:SIMON_LAN = "1"
    $env:SIMON_LAN_IP = $LanIP
    Write-Host "Open http://$($LanIP):8000 from a trusted LAN device."
    if (-not $NoPassword) { Write-Host "Username: simon" }
    Write-Host "HTTP is not encrypted. Do not expose this port to the Internet."
    & .\.venv\Scripts\python.exe -m uvicorn server.app:app --host $LanIP --port 8000 --no-proxy-headers
} finally {
    Remove-Item Env:SIMON_LAN_PASSWORD,Env:SIMON_LAN,Env:SIMON_LAN_IP,Env:SIMON_LAN_NO_PASSWORD -ErrorAction SilentlyContinue
}

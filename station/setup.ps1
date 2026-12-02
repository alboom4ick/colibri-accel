# Run once on the Windows laptop next to the robot:  powershell -ExecutionPolicy Bypass -File station\setup.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { Write-Host "Install Python 3.10+ from python.org (tick 'Add to PATH'), then rerun"; exit 1 }
python -m venv .venv
.\.venv\Scripts\python -m pip install -q -r requirements.txt
if (-not (Test-Path .env)) {
  $tok = .\.venv\Scripts\python -c "import secrets;print(secrets.token_urlsafe(16))"
  "STATION_TOKEN=$tok`nROBOT_IP=10.10.10.10" | Set-Content .env
}
Write-Host "--- robot reachable?"
if (Test-Connection 10.10.10.10 -Count 2 -Quiet) { "yes" } else { "NO: join the Niryo hotspot / wired LAN" }
Write-Host "--- tailscale:"
if (Get-Command tailscale -ErrorAction SilentlyContinue) { tailscale ip -4 } else { "not installed: get it from tailscale.com, sign in, rerun" }
# allow the agent port in from the Tailscale range only
New-NetFirewallRule -DisplayName "station-agent" -Direction Inbound -Protocol TCP -LocalPort 8200 -RemoteAddress 100.64.0.0/10 -Action Allow -ErrorAction SilentlyContinue | Out-Null
Write-Host "`nSend the platform owner: the Tailscale IP above and STATION_TOKEN from station\.env"
Write-Host "Next: powershell -ExecutionPolicy Bypass -File station\run.ps1"

# One-shot bring-up on the Windows station:  powershell -ExecutionPolicy Bypass -File station\go.ps1
# Prompts for the robot's SSH password once (user 'niryo'). Run setup.ps1 first.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$ip = "10.10.10.10"

Write-Host "== 1/4 robot reachable?"
if (-not (Test-Connection $ip -Count 2 -Quiet)) { Write-Host "Robot not reachable: join the Niryo hotspot / LAN"; exit 1 }

Write-Host "== 2/4 start camera streamers on the robot (enter the niryo SSH password)"
cmd /c "tar cf - -C robot usbcam_server.py cams_start.sh | ssh -o StrictHostKeyChecking=accept-new niryo@$ip ""tar xf - -C ~ && bash ~/cams_start.sh"""
foreach ($p in 8099, 8100) {
  try { "port ${p}: " + (Invoke-WebRequest "http://${ip}:$p/status" -UseBasicParsing -TimeoutSec 4).Content } catch { "port ${p}: no answer" }
}

Write-Host "== 3/4 start the station agent in a new window"
Start-Process powershell -ArgumentList "-NoExit","-ExecutionPolicy","Bypass","-File","$PSScriptRoot\run.ps1"
Start-Sleep 6
$tok = ((Get-Content .env | Where-Object { $_ -like "STATION_TOKEN=*" }) -split "=",2)[1]
try {
  $h = Invoke-RestMethod "http://localhost:8200/health" -Headers @{Authorization="Bearer $tok"}
  Write-Host "agent OK: joints=$($h.joints) slots=$($h.slots)"
} catch { Write-Host "agent not healthy yet: $_"; Write-Host "check the agent window for errors" }

Write-Host "== 4/4 public tunnel"
if (-not (Get-Command cloudflared -ErrorAction SilentlyContinue)) { winget install -e --id Cloudflare.cloudflared --accept-source-agreements --accept-package-agreements; $env:Path += ";C:\Program Files (x86)\cloudflared" }
Write-Host "`nSend the platform owner: the https://....trycloudflare.com URL printed below, and this token:`n  $tok`n(Ctrl-C here closes the tunnel and cuts remote access.)`n"
cloudflared tunnel --url http://localhost:8200

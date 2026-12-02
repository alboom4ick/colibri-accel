# usage: powershell -ExecutionPolicy Bypass -File station\teach.ps1 A1 hover   (agent must be stopped)
Set-Location $PSScriptRoot
Get-Content .env | ForEach-Object { $k,$v = $_ -split '=',2; Set-Item "env:$k" $v }
.\.venv\Scripts\python teach.py $args[0] $args[1]

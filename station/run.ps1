Set-Location $PSScriptRoot
Get-Content .env | ForEach-Object { $k,$v = $_ -split '=',2; Set-Item "env:$k" $v }
.\.venv\Scripts\python -m uvicorn agent:app --host 0.0.0.0 --port 8200

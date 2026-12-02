# One-time: copy the Jupyter launcher to the Ned2, install a key for password-less SSH, install Jupyter on the robot.
# You type the robot's SSH password (up to 3 times). Needs: robot reachable at $env:ROBOT_IP (default 10.10.10.10).
$ip = if ($env:ROBOT_IP) { $env:ROBOT_IP } else { "10.10.10.10" }
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$key = "$env:USERPROFILE\.ssh\id_ed25519"
if (-not (Test-Path $key)) { ssh-keygen -t ed25519 -N '""' -f $key }
scp "$here\robot\jupyter_start.sh" "niryo@${ip}:~/"
Get-Content "$key.pub" | ssh "niryo@$ip" "mkdir -p ~/.ssh && chmod 700 ~/.ssh && cat >> ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
ssh "niryo@$ip" "sed -i 's/\r$//' ~/jupyter_start.sh; bash ~/jupyter_start.sh install"
Write-Host "Done. Start from the platform page, or: ssh niryo@$ip 'bash ~/jupyter_start.sh start'. Token: ssh niryo@$ip 'cat ~/.jupyter_token'"

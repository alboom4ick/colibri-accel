#!/usr/bin/env bash
# Run once on the laptop next to the robot (macOS or Linux):  bash station/setup.sh
set -e
cd "$(dirname "$0")"
python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt
[ -f .env ] || { echo "STATION_TOKEN=$(python3 -c 'import secrets;print(secrets.token_urlsafe(16))')" > .env; echo "ROBOT_IP=10.10.10.10" >> .env; }
echo "--- robot reachable?"; ping -c2 -t3 10.10.10.10 >/dev/null 2>&1 && echo yes || echo "NO: join the Niryo hotspot / wired LAN"
echo "--- tailscale:"; (tailscale ip -4 2>/dev/null || echo "not installed/logged in: install from tailscale.com, then 'tailscale up'")
echo; echo "Send the owner of the platform: the Tailscale IP above and the STATION_TOKEN from station/.env"
echo "Next: bash station/run.sh"

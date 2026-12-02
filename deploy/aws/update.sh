#!/bin/bash
# Pull the latest main on the server and restart. Usage: deploy/aws/update.sh <public-ip> [key.pem]
set -euo pipefail
IP=$1; KEY=${2:-$HOME/.ssh/colibri-ec2.pem}
ssh -i "$KEY" -o StrictHostKeyChecking=accept-new ec2-user@"$IP" 'cd /opt/colibri && git pull -q && .venv/bin/pip install -q -r platform/requirements.txt && sudo systemctl restart colibri && sleep 2 && systemctl is-active colibri'

#!/bin/bash
# Copy the local (git-ignored) .env to the server and restart the app. Usage: deploy/aws/push_env.sh <public-ip> [key.pem]
set -euo pipefail
IP=$1; KEY=${2:-$HOME/.ssh/colibri-ec2.pem}; HERE=$(cd "$(dirname "$0")/../.." && pwd)
scp -i "$KEY" -o StrictHostKeyChecking=accept-new "$HERE/.env" ec2-user@"$IP":/opt/colibri/.env
ssh -i "$KEY" ec2-user@"$IP" 'chmod 600 /opt/colibri/.env && sudo systemctl restart colibri && sleep 2 && systemctl is-active colibri'

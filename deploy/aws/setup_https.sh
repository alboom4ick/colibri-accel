#!/bin/bash
# Run ON the server (sudo): Caddy in front of uvicorn, HTTPS for <ip-with-dashes>.sslip.io (a hostname that resolves to the IP).
set -euo pipefail
IP=$(curl -s https://checkip.amazonaws.com); HOST=${1:-${IP//./-}.sslip.io}
[ -x /usr/local/bin/caddy ] || { curl -sL "https://caddyserver.com/api/download?os=linux&arch=amd64" -o /usr/local/bin/caddy; chmod +x /usr/local/bin/caddy; }
mkdir -p /etc/caddy /var/lib/caddy
printf '%s {\n\treverse_proxy 127.0.0.1:8000\n}\n' "$HOST" > /etc/caddy/Caddyfile
cp /opt/colibri/deploy/aws/colibri.service /opt/colibri/deploy/aws/caddy.service /etc/systemd/system/
systemctl daemon-reload; systemctl restart colibri; systemctl enable --now caddy; systemctl restart caddy
echo "https://$HOST/"

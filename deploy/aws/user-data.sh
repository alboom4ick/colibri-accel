#!/bin/bash
# EC2 user data (Amazon Linux 2023): install Colibri from the public GitHub repo and run it on port 80 under systemd.
# The secret .env is NOT in git: copy it afterwards with deploy/aws/push_env.sh (scp to /opt/colibri/.env).
set -euxo pipefail
dnf install -y git python3.11 python3.11-pip
git clone https://github.com/alboom4ick/colibri-accel.git /opt/colibri
python3.11 -m venv /opt/colibri/.venv
/opt/colibri/.venv/bin/pip install -q --upgrade pip
/opt/colibri/.venv/bin/pip install -q -r /opt/colibri/platform/requirements.txt
chown -R ec2-user:ec2-user /opt/colibri
cp /opt/colibri/deploy/aws/colibri.service /etc/systemd/system/colibri.service
systemctl daemon-reload
systemctl enable --now colibri
bash /opt/colibri/deploy/aws/setup_https.sh

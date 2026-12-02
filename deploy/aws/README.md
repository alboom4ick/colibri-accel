# AWS deployment (one EC2 instance)

Why EC2 and not Lambda/Vercel: managed runs use background threads and in-memory run/session state, so the app needs one
long-running process. Region eu-central-1 (Frankfurt), t3.small, Amazon Linux 2023, uvicorn on port 80 under systemd.

- `user-data.sh`: first boot installs Python 3.11, clones this repo to `/opt/colibri`, creates the venv, starts `colibri.service`.
- `push_env.sh <ip>`: copies your local git-ignored `.env` (see `.env.example`) to the server and restarts. Keys never go through git.
- `update.sh <ip>`: `git pull` on the server + restart (after pushing to main).
- Logs: `ssh -i ~/.ssh/colibri-ec2.pem ec2-user@<ip> journalctl -u colibri -f`

Created resources (tag `Project=colibri`): key pair `colibri-ec2`, security group `colibri-web` (80 + 443 open, 22 from the
deployer's IP only), one instance. Stop it with `aws ec2 stop-instances --region eu-central-1 --instance-ids <id>`
or delete with `terminate-instances` when the demo is over (t3.small is about $0.02/hour).

HTTPS: `setup_https.sh` (run on the server with sudo) puts Caddy in front of uvicorn (127.0.0.1:8000) and serves
`https://<ip-with-dashes>.sslip.io/` with an automatic Lets Encrypt certificate. Chrome blocks plain http on a raw IP.

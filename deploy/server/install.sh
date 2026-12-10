#!/usr/bin/env bash
# Runs on the server, as root, from an unpacked release:  install.sh BUCKET      (deploy/deploy.sh). Safe to run again.
set -euo pipefail
bucket=${1:?the S3 bucket}
cd "$(dirname "$0")/../.."
release=$PWD

id sixty &>/dev/null || useradd --system --home-dir /var/lib/sixty --shell /usr/sbin/nologin sixty
uv sync --frozen --no-dev --compile-bytecode --python /usr/bin/python3 --quiet

install -d -m 0755 /etc/sixty
echo "SIXTY_BUCKET=$bucket" > /etc/sixty/server.env         # read by sixty-log and sixty-backup
install -m 0644 deploy/server/*.service deploy/server/*.timer /etc/systemd/system/
install -m 0644 deploy/server/Caddyfile /etc/caddy/Caddyfile
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile &>/dev/null
ln -sfn "$release" /opt/sixty/current
systemctl daemon-reload
systemctl start sixty-log.service                       # the API needs the log before it takes clips
systemctl enable --quiet --now sixty-log.timer sixty-backup.timer
systemctl enable --quiet sixty-api.service
systemctl restart sixty-api.service
systemctl reload-or-restart caddy

for _ in $(seq 30); do
  curl -fsS -o /dev/null http://127.0.0.1:8000/healthz 2>/dev/null && healthy=1 && break
  sleep 1
done
[[ "${healthy:-}" ]] || { journalctl -u sixty-api -n 30 --no-pager; exit 1; }
curl -fsS http://127.0.0.1:8000/log; echo

# Keep this release and the two before it.
ls -1dt /opt/sixty/releases/*/ | tail -n +4 | xargs -r rm -rf

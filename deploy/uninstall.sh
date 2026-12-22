#!/usr/bin/env bash
# Ludus UI uninstaller. Run as root on the Ludus server.
# Usage: bash /opt/ludus-ui/deploy/uninstall.sh
set -euo pipefail

SERVICE=ludusui.service

echo "==> Stopping and disabling $SERVICE"
systemctl stop "$SERVICE" 2>/dev/null || true
systemctl disable "$SERVICE" 2>/dev/null || true
rm -f "/etc/systemd/system/$SERVICE"
systemctl daemon-reload

if [ "${KEEP_APP_DIR:-0}" != "1" ]; then
  echo "==> Removing /opt/ludus-ui"
  rm -rf /opt/ludus-ui
fi

echo "==> Removing 'ludusui' user"
userdel ludusui 2>/dev/null || true

echo "==> Ludus UI uninstalled"
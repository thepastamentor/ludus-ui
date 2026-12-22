#!/usr/bin/env bash
# Ludus UI installer. Run as root on the Ludus server.
# Usage: bash /opt/ludus-ui/deploy/install.sh
set -euo pipefail

APP_DIR=/opt/ludus-ui
VENV=$APP_DIR/venv
CERT_DIR=$APP_DIR/certs
HOST_IP=${LUDUSUI_HOST_IP:-$(hostname -I 2>/dev/null | awk '{print $1}')}
[ -n "$HOST_IP" ] || HOST_IP=127.0.0.1
SERVICE=ludusui.service

echo "==> Creating unprivileged user 'ludusui'"
id -u ludusui >/dev/null 2>&1 || useradd --system --home "$APP_DIR" --shell /usr/sbin/nologin ludusui

echo "==> Ensuring $APP_DIR"
mkdir -p "$APP_DIR" "$CERT_DIR"
chown -R ludusui:ludusui "$APP_DIR"

echo "==> Generating self-signed TLS certificate (SAN: $HOST_IP, ludus, localhost)"
openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout "$CERT_DIR/ludusui.key" \
  -out "$CERT_DIR/ludusui.crt" \
  -days 3650 \
  -subj "/CN=ludus" \
  -addext "subjectAltName=IP:$HOST_IP,DNS:ludus,DNS:localhost,IP:127.0.0.1" \
  2>/dev/null
chown ludusui:ludusui "$CERT_DIR/ludusui.key" "$CERT_DIR/ludusui.crt"
chmod 600 "$CERT_DIR/ludusui.key"

echo "==> Creating Python virtualenv"
if python3 -m venv "$VENV" 2>/dev/null; then
  :
else
  # Some minimal Debian installs lack python3-venv (ensurepip). Fall back to
  # bootstrapping pip via get-pip.py.
  echo "    python3-venv unavailable; bootstrapping with --without-pip + get-pip"
  rm -rf "$VENV"
  python3 -m venv --without-pip "$VENV"
  curl -fsSL https://bootstrap.pypa.io/get-pip.py -o /tmp/ludusui-get-pip.py
  "$VENV/bin/python" /tmp/ludusui-get-pip.py --quiet
fi

echo "==> Installing Python dependencies"
"$VENV/bin/pip" install --quiet --upgrade pip
"$VENV/bin/pip" install --quiet -r "$APP_DIR/requirements.txt"

echo "==> Installing systemd unit"
cp "$APP_DIR/deploy/ludusui.service" "/etc/systemd/system/$SERVICE"
systemctl daemon-reload
systemctl enable --now "$SERVICE"

echo "==> Ludus UI installed and started: https://$HOST_IP:8443"
echo "    (self-signed certificate; accept/pin it on first visit)"
systemctl --no-pager status "$SERVICE" || true
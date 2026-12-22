# Ludus UI

A self-hosted web interface for a **Ludus** cyber-range server. Built with Python,

Runs as an unprivileged system user on the Ludus server, only uses the logged-in users own API key.

The tool, and this readme was largely built with DeepSeek V4 Flash.

## Features

- **Login** with a Ludus API key → whoami dashboard (quotas, ranges)
- **Ranges** — list, create (incl. from a blueprint), delete, VM list + power on/off
- **Range config** — view/edit/validate/import YAML, deploy, abort, live + historical logs
- **Templates** — list, build, build status, live logs
- **Snapshots & testing mode** — take/rollback/delete snapshots, enter/exit testing
- **Users & groups (admin)** — CRUD users, reset keys, groups + members/ranges,
  impersonate another user, assign a range to a user
- **Sources & Blueprints** — add/sync/delete git sources, import a blueprint
  bundle, create a blueprint from a range
- **Downloads** — WireGuard config, ansible inventory, SSH config, RDP configs,
  `/etc/hosts`

## Requirements

- A Ludus 2.x server (the app runs on the same host).
- Python 3.10+ and the ability to run a systemd service as a non-root user.

## Install (on the Ludus server, as root)

1. Copy the repo to the server: `app/`, `requirements.txt`, `deploy/`.
2. Run the installer:

```bash
cd /opt/ludus-ui
bash deploy/install.sh
```

The installer:
- creates an unprivileged `ludusui` user and `/opt/ludus-ui`
- generates a self-signed TLS certificate (SAN includes the host's primary IP)
- creates a Python virtualenv and installs dependencies
- installs and starts the `ludusui.service` systemd unit on **port 8443**

> On minimal Debian installs without `python3-venv`, the installer falls back to
> bootstrapping pip via `get-pip.py`.

Verify:

```bash
systemctl status ludusui.service
curl -k https://HOST_IP:8443/login
```

### Configuration (environment variables)

Set these in the systemd unit (defaults shown):

| Variable | Default | Purpose |
|---|---|---|
| `LUDUSUI_HOST` | `0.0.0.0` | Bind address |
| `LUDUSUI_PORT` | `8443` | HTTPS port |
| `LUDUSUI_API_URL` | `https://127.0.0.1:8080/api/v2` | Main Ludus API |
| `LUDUSUI_ADMIN_URL` | `https://127.0.0.1:8081/api/v2` | Admin (localhost) API |
| `LUDUSUI_TLS_CERT` / `LUDUSUI_TLS_KEY` | `/opt/ludus-ui/certs/...` | TLS cert/key |
| `LUDUSUI_COOKIE` | `ludusui_session` | Session cookie name |
| `LUDUSUI_SESSION_TTL` | `43200` | Session lifetime (s) |

## Update

```bash
# push new code, then restart:
scp -r app requirements.txt root@HOST:/opt/ludus-ui/
ssh root@HOST 'systemctl restart ludusui.service'
```

If `requirements.txt` changed, also run
`/opt/ludus-ui/venv/bin/pip install -r /opt/ludus-ui/requirements.txt`.

## Uninstall

```bash
bash /opt/ludus-ui/deploy/uninstall.sh
```

Stops/disables the service, removes the unit, `/opt/ludus-ui`, and the `ludusui`
user. Set `KEEP_APP_DIR=1` to keep the files.

## Development

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt pytest
# For local dev against a remote Ludus server, override the API URLs:
LUDUSUI_API_URL=https://<your-ludus-host>:8080/api/v2 \
  .venv/bin/python -m uvicorn app.main:app --port 8089
.venv/bin/python -m pytest tests/
```

## Notes

- The app uses a **self-signed** certificate; clients must accept/pin it once.
- Sessions are stored in memory (a service restart clears them).
- Range configs require a `vlan:` on every VM in Ludus 2.3.x — see
  `GET /range/config/example` for the schema.

## License

MIT License — Copyright (c) 2026

Permission is hereby granted, free of charge, to any person obtaining a copy of
this software, to use, copy, modify, merge, publish, distribute, sublicense,
and/or sell copies, subject to the condition that the above copyright notice and
this permission notice are included in all copies or substantial portions.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND.
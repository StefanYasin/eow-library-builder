# Security Policy

## Supported Versions

| Version | Supported |
|---|---|
| 1.1.x | ✅ |
| 1.0.x | ⚠️ upgrade recommended |

## Reporting a Vulnerability

Please **do not** open a public issue for security vulnerabilities.

Report privately via GitHub Security Advisories:
https://github.com/StefanYasin/eow-library-builder/security/advisories/new

Include:
- Affected version
- Steps to reproduce
- Impact assessment
- Any suggested fix (optional)

You can expect an acknowledgement within a few days. This is a volunteer-maintained project; fixes are released as soon as practical.

## Security model & hardening notes

- **Dashboard access token:** on first boot the app generates a random token and writes it to
  `EOW-Library/_state/ui_token.txt` (also printed once in the container log). The UI asks for it
  before showing the dashboard. Set `EOW_AUTH_TOKEN` to supply your own token. Never leave the
  dashboard exposed directly to the internet; put it behind a VPN/reverse proxy with TLS/auth.
- **CSRF:** all write endpoints require the `X-Requested-With: EOW-UI` header and same-origin
  `Origin` (when sent). A secret token is also required on API calls.
- **Containers:** runs as non-root UID/GID `1000:1000`; no `privileged`, no `network_mode: host`,
  no Docker socket mounted. The web server never executes user-supplied shell strings; URLs are
  fetched as data by `curl`/`wget` with validated paths and schemes.
- **URL queue:** custom URLs are restricted to `http://`/`https://` and file paths are validated
  (no `..`, no absolute paths) before being written to `_state/custom_urls.txt`.
- **Health endpoint:** `/health` is intentionally unauthenticated for container healthchecks and
  returns only app name/version.
- **Secrets:** no secrets, API keys, or analytics are baked into the image. `EOW_WEBHOOK_URL` is
  optional and should be set via environment variable if used.

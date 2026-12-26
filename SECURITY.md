# Security Policy

## Supported Versions

| Version | Supported |
|---|---|
| 1.2.x | :white_check_mark: current release |
| 1.1.x | :warning: upgrade recommended |
| 1.0.x | :x: upgrade to 1.2.x |

## Reporting a Vulnerability

Please **do not** open a public issue for security vulnerabilities.

Report privately via GitHub Security Advisories:
https://github.com/StefanYasin/eow-library-builder/security/advisories/new

Include:
- Affected version and install method (TOS package / Docker Compose / image digest)
- Steps to reproduce or proof of concept
- Impact assessment
- Any suggested fix (optional)

You can expect an acknowledgement within a few days. This is a volunteer-maintained project; fixes are released as soon as practical. We support coordinated disclosure and will credit reporters in release notes unless you prefer otherwise.

## Security model & hardening notes

- **Dashboard access token:** on first boot the app generates a random token and writes it to
  `EOW-Library/_state/ui_token.txt` (mode 0600; also printed once in the container log). The UI asks for it
  before showing the dashboard. Set `EOW_AUTH_TOKEN` to supply your own token. Never leave the
  dashboard exposed directly to the internet; put it behind a VPN/reverse proxy with TLS/auth.
- **CSRF:** all write endpoints require the `X-Requested-With: EOW-UI` header and same-origin
  `Origin` (when sent). A secret token is also required on API calls.
- **File browser:** `/api/file` only serves files resolved inside the library root; `..`, absolute
  paths, drive paths, symlinks escaping the root, `_state`, and `_logs` are rejected. Only safe
  document/image extensions are served inline; HTML/SVG/JS/XML are forced to
  `application/octet-stream` + `Content-Disposition: attachment`. All responses send
  `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: no-referrer`,
  and `Cache-Control: no-store`.
- **Settings & custom URLs:** rate limits, `HH:MM` schedule values, URL schemes/hosts, and
  destination paths are strictly validated before use or disk writes.
- **Containers:** the app runs as non-root UID/GID `1000:1000`; no `privileged`, no
  `network_mode: host`, no Docker socket mounted. Import and Kiwix mounts are read-only. The
  Kiwix-serve sidecar is pinned to `ghcr.io/kiwix/kiwix-serve:4.0.0`.
- **Web server execution:** the server never executes user-supplied shell strings; URLs are
  fetched as data by `curl`/`wget`/`aria2c` with validated paths and schemes.
- **Health endpoint:** `/health` is intentionally unauthenticated for container healthchecks and
  returns only app name/version.
- **Secrets:** no secrets, API keys, or analytics are baked into the image. `EOW_WEBHOOK_URL` is
  optional and should be set via environment variable if used. The TerraMaster publishing helper
  `tools/publish_tos.py` reads `TDP_API_TOKEN` from the environment only and never writes it.
- **Supply chain:** images are built with BuildKit SBOM + max-mode provenance and signed keylessly
  with cosign; release packages carry GitHub build-provenance attestations and SHA-256 checksums.
  See [docs/STANDARDS.md](docs/STANDARDS.md) for verification commands.
- **Automated analysis:** CodeQL (`security-extended`), Ruff, ShellCheck, pytest security tests,
  OpenSSF Scorecard, and Dependabot run in GitHub Actions.

## Out of scope

- Misconfiguration of a user's reverse proxy, VPN, or NAS firewall.
- Content downloaded from upstream sources (availability, licensing, or accuracy of third-party
  files). Report broken upstream links as regular issues.
- Vulnerabilities in third-party upstream projects that have no impact on this app's container
  configuration (report them upstream, and to us if our defaults amplify the issue).

# Changelog

## 1.1.0 - 2026-12-26

Security, reliability, and community polish.

- Added auto-generated dashboard access token (stored in `_state/ui_token.txt`, printed once in logs;
  override with `EOW_AUTH_TOKEN`), login overlay in the UI, and authenticated API requests.
- Added CSRF protection: `X-Requested-With: EOW-UI` + same-origin checks on POST endpoints.
- Added free-space preflight before starting phases/batches with UI confirmation on low-space override.
- Added custom URL queue in the dashboard (`POST /api/urls`, stored in `_state/custom_urls.txt`,
  downloaded by `60_extras` into `Extras/Custom/`).
- Added optional completion webhook (`EOW_WEBHOOK_URL`).
- Added job persistence (`_state/job.json`) and log rotation (80 files max).
- Hardened URL/path validation in shell scripts; removed hardcoded timezone default in compose
  (now `${TZ:-America/Toronto}`, container default `Etc/UTC`).
- Improved UI responsiveness and added confirmations for large batches.
- Added README badges + dashboard screenshot, CONTRIBUTING.md, SECURITY.md,
  docs/THIRD_PARTY.md, docs/COMPARISON.md.

## 1.0.0 - 2026-12-26

- Initial release of **EOW Library Builder**.
- Pure-Python web dashboard and job controller with live logs, disk stats, and phase controls.
- Phased, resumable downloads:
  - Kiwix essential ZIMs (dynamically resolves latest files from download.kiwix.org)
  - Full Wikipedia English Maxi ZIM
  - Survivor Library full PDF archive from Hugging Face
  - CD3WD full collection from Internet Archive
  - Official-guide, banned/declassified, and extras URL phases
  - Manifest/checksum verification phase
- TerraMaster TOS 7 Docker app package (`stefanthepro-eow-library.tar.gz`), 26-language lang file, SVG icon, non-root container, healthcheck.
- GitHub Actions multi-arch image publishing (`linux/amd64`, `linux/arm64`) to GHCR.

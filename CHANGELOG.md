# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## 1.2.1 - 2026-12-30

Reliability, observability, and TerraMaster compliance follow-up to 1.2.0.

### Changed
- `kiwix-serve` is now bundled in the application image from the Debian `kiwix-tools` package and
  supervised by `scripts/entrypoint.sh`; it starts once ZIM files exist and reloads when they
  change. The TOS package is a single non-root service with a healthcheck, and its image comes
  from Docker Hub (`stefanyasin/eow-library-builder`) as required by the TOS 7 Docker review
  rules. The TOS compose uses only literal environment values and publishes the reader on
  host port `8888` (container port `8081`).

### Fixed
- Phase output is mirrored to the top-level job log with `tee` so the dashboard's live log
  tail and progress/ETA hints update while a phase is still running, not only after it ends.
- Progress hints are read only from the current phase's log segment, so a stale `aria2`/`tqdm`
  ETA from an earlier phase in the same batch is never shown as current progress.
- `tools/publish_tos.py submit --sha256` verifies the parsed `file_hash` against the published
  checksum before confirming a TerraMaster version.

## 1.2.0 - 2026-12-26

Community, observability, and trust release.

### Added
- **Kiwix-serve sidecar** (`ghcr.io/kiwix/kiwix-serve:4.0.0`) in both Docker Compose stacks,
  a dashboard "Open Kiwix Library" button, and a **Kiwix update watcher** (`GET /api/kiwix/updates`)
  that compares installed ZIMs with the latest upstream editions.
- **Library file browser** (`GET /api/files`, `GET /api/file`) with search, folder filter,
  sorting, pagination, inline preview for safe document/image types, and authenticated downloads.
- **Live per-phase progress and ETA** in the dashboard, derived from aria2/tqdm progress hints
  and filesystem growth sampling, plus structured job progress in `GET /api/status`.
- **Bandwidth limit and off-peak schedule** (`/api/settings`, persisted in `_state/settings.json`,
  env defaults `EOW_RATE_LIMIT` and `EOW_SCHEDULE`). Rate caps apply to aria2, curl, and wget;
  jobs started outside the window are queued until the window opens.
- **Import Existing Library phase** (`05_import_existing`) using `rsync --ignore-existing` from a
  read-only `EOW_IMPORT_SOURCE` mount.
- **Curated catalog packs** under `scripts/urls/catalogs/`: preparedness (Ready.gov/FEMA,
  Canadian Red Cross), medical/humanitarian field manuals (WHO, MSF, ICRC), map-reading references
  (USGS), and public-domain Prelinger films (Internet Archive).
- **aarch64 TOS package variant** (`python packaging/build_package.py --platform aarch64
  --app-id stefanthepro-eow-library-aarch64`) and a **TerraMaster Agent API publishing helper**
  (`tools/publish_tos.py`) that reads `TDP_API_TOKEN` from the environment.
- **Test suite** (`pytest`), **GitHub Actions CI** (lint, tests + coverage, ShellCheck, package
  validation, YAML checks), **CodeQL**, **OpenSSF Scorecard**, **Dependabot**, issue/PR templates,
  OpenAPI description, contributor covenant, governance/support/standards docs, and citation metadata.
- **Supply-chain provenance**: multi-arch image build with BuildKit SBOM + max provenance, keyless
  Sigstore (cosign) image signing, source SPDX SBOM, and GitHub artifact attestations for release
  packages.
- Landing page under `docs/` for GitHub Pages.

### Changed
- `40_official_pdfs` now downloads the curated catalog packs; `60_extras` also downloads the film
  catalog plus the custom URL queue.
- Dashboard UI refreshed with progress banner, settings card, Kiwix card, and file browser;
  remains fully offline (no external scripts, fonts, or images).
- Container image includes OCI labels; base pinned to `python:3.12-slim-bookworm`.

### Security
- Tests cover authentication, CSRF/origin checks, path traversal, symlink handling, settings
  validation, and schedule logic.
- File responses use `X-Content-Type-Options: nosniff`, safe inline types only, attachment
  disposition for HTML/SVG/JS, and reject `_state`/`_logs` and paths outside the library root.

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

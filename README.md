# EOW Library Builder

[![Release](https://img.shields.io/github/v/release/StefanYasin/eow-library-builder?sort=semver&style=flat-square)](https://github.com/StefanYasin/eow-library-builder/releases)
[![Build & publish](https://github.com/StefanYasin/eow-library-builder/actions/workflows/docker-publish.yml/badge.svg)](https://github.com/StefanYasin/eow-library-builder/actions/workflows/docker-publish.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green?style=flat-square)](LICENSE)
[![Container](https://img.shields.io/badge/ghcr.io-eow--library--builder-2496ed?style=flat-square&logo=docker&logoColor=white)](https://github.com/StefanYasin/eow-library-builder/pkgs/container/eow-library-builder)
[![TOS 7](https://img.shields.io/badge/TerraMaster-TOS%207%20Docker%20App-0ea5e9?style=flat-square)](https://github.com/StefanYasin/eow-library-builder/releases)

> **Build and maintain your own resilient offline library — right on your NAS.**

![EOW Library Builder dashboard](docs/dashboard.jpeg)

EOW Library Builder is an independent, self-hosted web app that turns a TerraMaster NAS (and any Docker host) into a phased, resumable offline-library factory. One clean dashboard lets you download and manage curated public-domain / openly licensed knowledge collections for emergencies, off-grid living, education, and long-term preservation.

It is **not affiliated with** TerraMaster, Kiwix, Internet Archive, Survivor Library, or any upstream content project. Upstream content keeps its own licenses; this project only automates fetching and maintaining it.

- **App ID:** `stefanthepro-eow-library`
- **Publisher:** StefanThePro
- **Current version:** `1.1.0`
- **License:** MIT (this software); content licenses vary by source — see [docs/THIRD_PARTY.md](docs/THIRD_PARTY.md)
- **Platform:** Docker (`x86_64`, `aarch64` image built; TOS package currently targets `x86_64`)
- **Docs:** [Comparison & roadmap](docs/COMPARISON.md) · [Third-party notices](docs/THIRD_PARTY.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md)

---

## What it does

- **Browser dashboard** at `http://<nas-ip>:8787` with live status, disk usage, folder sizes, phase buttons, stop button, custom URL queue, and a live log viewer.
- **Protected by an auto-generated access token** (stored in `_state/ui_token.txt` and printed once in the container log; override with `EOW_AUTH_TOKEN`). Same-origin/header checks block CSRF on all write endpoints.
- **Phased downloads** that run in the background on the NAS — close the browser and they keep going.
- **Resumable and idempotent:** completed files are skipped; interrupted downloads resume; each phase leaves a done marker in `_state/`.
- **Free-space preflight:** refuses risky starts and asks for confirmation when space looks tight, so a batch won't silently brick your volume.
- **Custom URL queue:** paste any direct file URL in the dashboard; it is saved to `_state/custom_urls.txt` and downloaded during `60_extras` into `Extras/Custom/`.
- **Optional webhook notifications:** set `EOW_WEBHOOK_URL` to POST a JSON summary whenever a job finishes.
- **Maintenance friendly:** re-run any phase with `FORCE=1` to pick up new versions/additions, or recompute manifests/checksums any time; logs are capped at 80 files.
- **Self-contained:** all library data lives in one Docker bind mount (`/Volume1/DockerAppData/stefanthepro-eow-library/data` on TOS) and survives container rebuilds.

### Phases

| Phase | Contents | Approx. size |
|---|---|---:|
| `10_kiwix_essentials` | WikiMed, iFixit, Wiktionary, Wikisource, Wikibooks, Wikivoyage, Appropedia, MDWiki, 15 Stack Exchange packs (resolved dynamically to the latest ZIM versions) | ~45–55 GB |
| `11_kiwix_wikipedia_maxi` | Full English Wikipedia with images | ~119 GB |
| `20_survivor_library` | Full Survivor Library PDF archive from Hugging Face (`SFRNai/survivor-library-pdfs`) | ~209 GB |
| `30_archive_org` | CD3WD full DVD set + any items listed in `scripts/urls/archive_items.txt` | ~26 GB |
| `40_official_pdfs` | Official guides/manuals listed in `scripts/urls/official_pdfs.txt` | variable |
| `50_banned_declassified` | Public-domain banned/declassified documents in `scripts/urls/banned_declassified.txt` | variable |
| `60_extras` | Maps/software/video or other direct files in `scripts/urls/extras.txt` | variable |
| `90_verify` | Writes `_state/MANIFEST_generated.tsv`, reports disk use, optionally hashes files (`HASH=1`) | — |

**Batches:**
- **Run Standard Batch (`all`)** = phases 10, 20, 30, 40, 50, 60, 90 (~310–350 GB)
- **Run Everything (`everything`)** = all phases including Wikipedia maxi (~430–470 GB)

---

## Install on TerraMaster TOS 7 (App Center)

The TOS release asset is attached to this repository's GitHub Releases as `stefanthepro-eow-library.tar.gz`.

1. Ensure **DockerEngine** is installed and enabled from the TOS App Center.
2. Install the package when available via the TerraMaster App Center (after review/publication), or install the `.tar.gz` build on a compatible TOS 7 system.
3. Open **EOW Library Builder** from the TOS desktop; it opens in a new browser tab at `http://<nas-ip>:8787`.
4. Click **Run Standard Batch** or individual phase buttons. Downloads run directly on your NAS.

Package contents (exactly four files):
```
stefanthepro-eow-library.tar.gz
├── config.ini
├── stefanthepro-eow-library.lang
├── stefanthepro-eow-library.svg
└── docker-compose.yml
```

Data location on TOS: `/Volume1/DockerAppData/stefanthepro-eow-library/data` (mounted as `/data` in the container; the library root is `/data/EOW-Library`).

---

## Run with Docker Compose (any Docker host)

```bash
git clone https://github.com/StefanYasin/eow-library-builder.git
cd eow-library-builder

# Build locally (or use the published image ghcr.io/stefanyasin/eow-library-builder:1.1.0)
docker compose up -d --build
# Open http://localhost:8787
```

The repository's root `docker-compose.yml` is for local/self-hosted use; the TOS-specific compose file lives in `packaging/docker-compose.yml`.

### Data and backups
- Everything downloaded is stored under `/data/EOW-Library` (inside the container).
- `_state/` holds phase `.done` markers, `kiwix_sources.tsv`, `MANIFEST_generated.tsv`, and optional checksums.
- `_logs/` holds per-run logs visible in the UI.
- Back up the host data directory to keep your library and the app's state.

---

## Architecture

```
┌──────────────────────────────┐
│  Browser (LAN)  :8787        │
└──────────────┬───────────────┘
               │ HTTP/JSON
┌──────────────▼───────────────┐
│ app/server.py                │  Pure Python stdlib web server
│  - dashboard + REST API      │  (no framework, no cloud calls)
│  - one background job slot    │
└──────────────┬───────────────┘
               │ subprocess
┌──────────────▼───────────────┐
│ scripts/run_phase.sh         │  Phase orchestrator + done markers
│  ├─ kiwix_resolve.py         │  Latest ZIM discovery + aria2c
│  ├─ 20_survivor_library.sh   │  hf download (Hugging Face)
│  ├─ 30_archive_org.sh        │  wget recursive from archive.org
│  ├─ 40/50/60_*.sh            │  resumable curl URL lists
│  └─ 90_verify.sh             │  manifest + optional sha256
└──────────────┬───────────────┘
               │ writes
        /data/EOW-Library/
```

### API (used by the dashboard; handy for automation)
Send `X-EOW-Token: <token>` on API calls and `X-Requested-With: EOW-UI` on POSTs.
- `GET /health` → `{ "ok": true, ... }` (public, for container healthchecks)
- `GET /api/status` → disk, job, phases, folders, recent logs, active log tail, custom URLs
- `POST /api/run` `{ "phase": "10_kiwix_essentials", "force": false, "allow_low_space": false }`
- `POST /api/stop`
- `GET /api/urls` / `POST /api/urls` `{ "url": "https://…/file.pdf", "filename": "file.pdf" }`
- `GET /api/log?file=<name>.log`
- `GET /api/logs`

Only one batch/phase runs at a time (prevents overlapping writes and keeps bandwidth predictable).

---

## Adding content

Edit URL lists under `scripts/urls/` (then rebuild the image or mount/bake updated lists):
- `archive_items.txt` — `<archive_item_id>|<destination_subfolder>`
- `official_pdfs.txt`, `banned_declassified.txt`, `extras.txt` — `<relative/path/filename>|<https://url>`

Or add targets directly in `scripts/kiwix_resolve.py` under `TARGETS`.

---

## Security & data notes
- Runs as non-root user `1000:1000`; no privileged mode; no host networking; no Docker socket mounted.
- Dashboard is protected by an auto-generated access token (`_state/ui_token.txt`, or `EOW_AUTH_TOKEN`); API calls require `X-EOW-Token`, POSTs require `X-Requested-With: EOW-UI` and same-origin. Do not expose port `8787` directly to the internet — put it behind a VPN/reverse proxy with TLS.
- Environment options: `EOW_AUTH_TOKEN` (custom token), `EOW_AUTH_DISABLED=1` (local development only), `EOW_WEBHOOK_URL` (completion webhook), `TZ` (timezone), `HASH=1` for `90_verify` checksums.
- No credentials, API keys, or analytics are included in the image. See [SECURITY.md](SECURITY.md) for the full policy.
- Downloads are rate-neutral by default (aria2c uses up to 4 connections per file); add a reverse-proxy or bandwidth limit if you share your connection with streaming.
- Only fetch material you have the right to store; the built-in sources are public-domain, CC-licensed, or otherwise free to redistribute. Keep upstream attribution/license files with redistributed content.

## Roadmap
- [ ] Kiwix-serve sidecar so downloaded ZIMs can be read from the same stack
- [ ] Manifest/file browser with search over downloaded files
- [ ] Localized descriptions for all 26 TOS languages (currently English fallback, compliant)
- [ ] Bandwidth/schedule controls + per-phase progress/ETA
- [ ] Docker Hub mirror + `aarch64` TOS package
- [ ] OPDS catalog for e-readers & optional offline AI assistant

See [docs/COMPARISON.md](docs/COMPARISON.md) for how EOW Library Builder relates to Kiwix/Internet-in-a-Box, RACHEL, Project N.O.M.A.D., PrepperDisk, ArchiveBox, and more.

## Credits & upstream projects
EOW Library Builder automates downloading from fantastic independent projects:
- [Kiwix](https://www.kiwix.org/) / openZIM / Wikimedia / Stack Exchange
- [Survivor Library](https://www.survivorlibrary.com/)
- [CD3WD](https://cd3wdproject.org/) and the [Internet Archive](https://archive.org/)
- [Hugging Face](https://huggingface.co/datasets/SFRNai/survivor-library-pdfs)
- [Hesperian](https://hesperian.org/), FEMA, USDA, CDC/EPA and other public-domain sources

Built by [StefanThePro](https://github.com/StefanYasin). If this helps you, share it, improve it, and keep offline knowledge alive.

## License
MIT — see [LICENSE](LICENSE). Upstream content is distributed under its own licenses, not the MIT license.

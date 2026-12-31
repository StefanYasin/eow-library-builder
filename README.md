# EOW Library Builder

[![CI](https://github.com/StefanYasin/eow-library-builder/actions/workflows/ci.yml/badge.svg)](https://github.com/StefanYasin/eow-library-builder/actions/workflows/ci.yml)
[![CodeQL](https://github.com/StefanYasin/eow-library-builder/actions/workflows/codeql.yml/badge.svg)](https://github.com/StefanYasin/eow-library-builder/actions/workflows/codeql.yml)
[![OpenSSF Scorecard](https://api.securityscorecards.dev/projects/github.com/StefanYasin/eow-library-builder/badge)](https://scorecard.dev/viewer/?uri=github.com/StefanYasin/eow-library-builder)
[![Release](https://img.shields.io/github/v/release/StefanYasin/eow-library-builder?sort=semver&style=flat-square)](https://github.com/StefanYasin/eow-library-builder/releases)
[![Build & publish](https://github.com/StefanYasin/eow-library-builder/actions/workflows/docker-publish.yml/badge.svg)](https://github.com/StefanYasin/eow-library-builder/actions/workflows/docker-publish.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green?style=flat-square)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776ab?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Container](https://img.shields.io/badge/ghcr.io-eow--library--builder-2496ed?style=flat-square&logo=docker&logoColor=white)](https://github.com/StefanYasin/eow-library-builder/pkgs/container/eow-library-builder)
[![TOS 7](https://img.shields.io/badge/TerraMaster-TOS%207%20Docker%20App-0ea5e9?style=flat-square)](https://github.com/StefanYasin/eow-library-builder/releases)
[![Security policy](https://img.shields.io/badge/security-policy-blue?style=flat-square)](SECURITY.md)
[![Conventional Commits](https://img.shields.io/badge/commits-conventional-fe519f?style=flat-square)](https://www.conventionalcommits.org/)
[![SemVer](https://img.shields.io/badge/versioning-SemVer%202.0.0-orange?style=flat-square)](https://semver.org/)

> **Build and maintain your own resilient offline library - right on your NAS.**
>
> Landing page: https://stefanyasin.github.io/eow-library-builder/

![EOW Library Builder dashboard](docs/dashboard.jpeg)

![Animated demo: switching dashboard view and searching the library files](docs/demo.gif)

EOW Library Builder is an independent, self-hosted web app that turns a TerraMaster NAS (and any Docker host) into a phased, resumable offline-library factory. One clean dashboard lets you download, read, search, and manage curated public-domain / openly licensed knowledge collections for emergencies, off-grid living, education, and long-term preservation.

It is **not affiliated with** TerraMaster, Kiwix, Internet Archive, Survivor Library, or any upstream content project. Upstream content keeps its own licenses; this project only automates fetching, serving, and maintaining it.

- **App ID:** `stefanthepro-eow-library` (x86_64) · `stefanthepro-eow-library-aarch64` (aarch64 variant)
- **Publisher:** StefanThePro
- **Current version:** `1.2.1`
- **License:** MIT (this software); content licenses vary by source - see [docs/THIRD_PARTY.md](docs/THIRD_PARTY.md)
- **Platform:** Docker (`linux/amd64` + `linux/arm64` images; TOS packages for `x86_64` and `aarch64`)
- **Docs:** [Standards](docs/STANDARDS.md) · [API](docs/API.md) · [Catalogs](docs/CATALOGS.md) · [Publishing](docs/PUBLISHING.md) · [Comparison & roadmap](docs/COMPARISON.md) · [Third-party notices](docs/THIRD_PARTY.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md)

---

## What it does

- **Browser dashboard** at `http://<nas-ip>:8787` with live status, disk usage, folder sizes, phase buttons, live per-phase progress/ETA, stop/cancel button, custom URL queue, and a live log viewer.
- **Bundled Kiwix reader** on port `8888`: `kiwix-serve` (Debian `kiwix-tools`) runs alongside the dashboard in the same container, starts automatically once at least one ZIM exists, and restarts when new ZIMs arrive. The dashboard has an **Open Kiwix Library** button and a **ZIM update watcher** comparing installed files with the latest upstream editions.
- **Library file browser** with search, folder filter, sorting, pagination, inline preview (PDF/text/images) and authenticated downloads.
- **Bandwidth & off-peak scheduler**: set a download limit (e.g. `5M`; applied to aria2, curl, and wget) and an off-peak window (e.g. `23:00–07:00`). Jobs started outside the window wait in a cancellable scheduled state.
- **Protected by an auto-generated access token** (stored in `_state/ui_token.txt`, mode 0600, printed once in the container log; override with `EOW_AUTH_TOKEN`). Same-origin/header checks block CSRF on all write endpoints.
- **Phased downloads** that run in the background on the NAS - close the browser and they keep going.
- **Resumable and idempotent:** completed files are skipped; interrupted downloads resume; each phase leaves a done marker in `_state/`.
- **Free-space preflight:** refuses risky starts and asks for confirmation when space looks tight, so a batch won't silently brick your volume.
- **Import Existing Library phase:** merge a previous USB/NAS library into the managed library from a read-only mount before downloading (`EOW_IMPORT_SOURCE`, default `/import`).
- **Curated catalog packs:** verified entries for FEMA/Ready.gov, Canadian Red Cross, WHO, MSF, ICRC, USGS map references, and public-domain Prelinger films - see [docs/CATALOGS.md](docs/CATALOGS.md).
- **Custom URL queue:** paste any direct file URL in the dashboard; it is saved to `_state/custom_urls.txt` and downloaded during `60_extras` into `Extras/Custom/`.
- **Optional webhook notifications:** set `EOW_WEBHOOK_URL` to POST a JSON summary whenever a job finishes.
- **Self-contained:** all library data lives in one Docker bind mount (`/Volume1/DockerAppData/stefanthepro-eow-library/data` on TOS) and survives container rebuilds.

### Phases

| Phase | Contents | Approx. size |
|---|---|---:|
| `05_import_existing` | Merge an existing library from `EOW_IMPORT_SOURCE` (`rsync --ignore-existing`, nothing deleted) | depends on source |
| `10_kiwix_essentials` | WikiMed, iFixit, Wiktionary, Wikisource, Wikibooks, Wikivoyage, Appropedia, MDWiki, 15 Stack Exchange packs (resolved dynamically to the latest ZIM versions) | ~45-55 GB |
| `11_kiwix_wikipedia_maxi` | Full English Wikipedia with images | ~119 GB |
| `20_survivor_library` | Full Survivor Library PDF archive from Hugging Face (`SFRNai/survivor-library-pdfs`) | ~209 GB |
| `30_archive_org` | CD3WD full DVD set + any items listed in `scripts/urls/archive_items.txt` | ~26 GB |
| `40_official_pdfs` | Official guides + curated preparedness, medical/humanitarian, and map reference catalogs (`scripts/urls/catalogs/`) | ~1-3 GB |
| `50_banned_declassified` | Public-domain banned/declassified documents in `scripts/urls/banned_declassified.txt` | variable |
| `60_extras` | Extras, public-domain film catalog, and your custom URL queue | variable |
| `90_verify` | Writes `_state/MANIFEST_generated.tsv`, reports disk use, optionally hashes files (`HASH=1`) | - |

**Batches:**
- **Run Standard Batch (`all`)** = phases 05, 10, 20, 30, 40, 50, 60, 90 (~310-350 GB)
- **Run Everything (`everything`)** = all phases including Wikipedia maxi (~430-470 GB)

---

## Install on TerraMaster TOS 7 (App Center)

The TOS release assets are attached to this repository's GitHub Releases:

- `stefanthepro-eow-library.tar.gz` - x86_64
- `stefanthepro-eow-library-aarch64.tar.gz` - aarch64 (ARM)

1. Ensure **DockerEngine** is installed and enabled from the TOS App Center.
2. Install the package via the TerraMaster App Center (after review/publication), or upload the `.tar.gz` build on a compatible TOS 7 system.
3. Open **EOW Library Builder** from the TOS desktop; it opens at `http://<nas-ip>:8787`.
4. Read the first-boot token from the container log or `/Volume1/DockerAppData/stefanthepro-eow-library/data/EOW-Library/_state/ui_token.txt`.
5. Click **Run Standard Batch** or individual phase buttons. Downloads run directly on your NAS.
6. Optional: the bundled Kiwix reader is published on `http://<nas-ip>:8888` and starts automatically once a ZIM file has been downloaded. The TOS package uses the Docker Hub image `stefanyasin/eow-library-builder`, one non-root service, and literal environment values per the TOS 7 Chapter 9 requirements.

Package contents:
```
stefanthepro-eow-library.tar.gz
├── config.ini
├── stefanthepro-eow-library.lang
├── stefanthepro-eow-library.svg
└── docker-compose.yml
```

Data location on TOS: `/Volume1/DockerAppData/stefanthepro-eow-library/data` (mounted as `/data` in the container; the library root is `/data/EOW-Library`).

To import an existing NAS/USB library, add a read-only bind mount for your source folder in the TOS compose/Docker Manager and set `EOW_IMPORT_SOURCE` to that container path (e.g. `/import`), then run `05_import_existing`.

---

## Run with Docker Compose (any Docker host)

```bash
git clone https://github.com/StefanYasin/eow-library-builder.git
cd eow-library-builder
mkdir -p data import   # writable data dir for UID 1000; import is optional (existing library to merge in phase 05)

# Use the published image, or add --build for a local build
docker compose up -d
# Dashboard: http://localhost:8787   Kiwix reader: http://localhost:8888
# First-boot token: data/EOW-Library/_state/ui_token.txt
```

The repository's root `docker-compose.yml` is for local/self-hosted use; the TOS-specific compose file lives in `packaging/docker-compose.yml`.

### Environment options

| Variable | Default | Purpose |
|---|---|---|
| `TZ` | `Etc/UTC` (compose: `America/Toronto`) | Container timezone; also used by the off-peak schedule |
| `EOW_AUTH_TOKEN` | auto-generated | Fixed dashboard/API token |
| `EOW_AUTH_DISABLED` | unset | Local development only: disable auth |
| `EOW_WEBHOOK_URL` | unset | Optional JSON POST on job completion |
| `EOW_KIWIX_URL` | UI derives `http://<host>:8888` | Reader URL shown by the **Open Kiwix Library** button |
| `EOW_KIWIX_PORT` | `8081` | Internal `kiwix-serve` port (compose maps host `8888` to it) |
| `EOW_KIWIX_SERVE` | `1` | Set `0` to disable the bundled `kiwix-serve` supervisor |
| `EOW_IMPORT_SOURCE` | `/import` | Existing library source directory for `05_import_existing` |
| `EOW_RATE_LIMIT` | unset | Default download limit (e.g. `5M`); settings in UI override |
| `EOW_SCHEDULE` | unset | Default off-peak window (e.g. `23:00-07:00`) |
| `HASH` | `0` | Set `HASH=1` when running `90_verify` to also write SHA-256 checksums |

---

## Architecture

```
Browser (LAN) :8787  ──▶  app/server.py  (pure Python stdlib: dashboard, REST API, auth,
                          job controller, progress sampler, file index, Kiwix watcher)
                                 │ subprocess + env
                                 ▼
                          scripts/run_phase.sh  ──▶ kiwix_resolve.py (aria2c)
                                                   ├─ 05_import_existing.sh (rsync)
                                                   ├─ 20_survivor_library.sh (hf download)
                                                   ├─ 30_archive_org.sh (wget)
                                                   ├─ 40/50/60_*.sh (curl URL lists + custom queue)
                                                   └─ 90_verify.sh (manifest + optional sha256)
                                 │ writes
                                 ▼
               /data/EOW-Library/  ◀── read-only ──  bundled kiwix-serve :8888
```

### API

See [docs/API.md](docs/API.md) and the machine-readable [docs/openapi.yaml](docs/openapi.yaml). Send `X-EOW-Token: <token>` on API calls and `X-Requested-With: EOW-UI` on POSTs.

- `GET /health`
- `GET /api/status`
- `POST /api/run` · `POST /api/stop`
- `GET/POST /api/urls`
- `GET/POST /api/settings`
- `GET /api/files` · `GET /api/file?path=...`
- `GET /api/kiwix/updates`
- `GET /api/log?file=...` · `GET /api/logs`

Only one batch/phase runs at a time (prevents overlapping writes and keeps bandwidth predictable).

---

## Engineering standards & trust

We aim to meet a high, auditable open-source bar. Full mapping with verification commands: [docs/STANDARDS.md](docs/STANDARDS.md).

- **Code quality:** pure-stdlib runtime; Ruff linting; ShellCheck for all shell scripts; Python 3.12/3.13 CI matrix; pytest suite with an **80% coverage gate**; CodeQL (`security-extended`).
- **Supply chain:** OpenSSF Scorecard published to code scanning; Dependabot for Actions/pip/Docker; SBOM + max-mode provenance attestations attached to the multi-arch image; keyless **Sigstore/cosign** image signing; SPDX source SBOM and **GitHub build-provenance attestations** for release packages.
- **Reproducible releases:** TOS packages are built with fixed tar metadata and `gzip mtime=0`, so the same sources produce the same SHA-256; GitHub Releases publish per-file checksums and `SHA256SUMS`.
- **Security:** non-root `1000:1000` containers, no privileged/host network/Docker socket, token auth + CSRF/origin checks, traversal/symlink-safe file serving, attachment disposition for HTML/SVG/JS, `nosniff`/`X-Frame-Options`/`Referrer-Policy`; private vulnerability reporting via GitHub Security Advisories.
- **Privacy:** no telemetry, analytics, CDNs, or cloud accounts; the dashboard is fully offline (zero external assets).
- **Community:** [Contributor Covenant 2.1](CODE_OF_CONDUCT.md), [Governance](GOVERNANCE.md), [Support](SUPPORT.md), [Security Policy](SECURITY.md), issue/PR templates, [CITATION.cff](CITATION.cff).

---

## Adding content

Edit URL lists under `scripts/urls/` (then rebuild the image or mount/bake updated lists):
- `archive_items.txt` - `<archive_item_id>|<destination_subfolder>`
- `official_pdfs.txt`, `banned_declassified.txt`, `extras.txt` - `<relative/path/filename>|<https://url>`
- `catalogs/preparedness.txt`, `catalogs/medical.txt`, `catalogs/maps.txt`, `catalogs/films.txt` - curated packs

Or add targets directly in `scripts/kiwix_resolve.py` under `TARGETS`. See [docs/CATALOGS.md](docs/CATALOGS.md).

---

## Security & data notes
- Runs as non-root user `1000:1000`; no privileged mode; no host networking; no Docker socket mounted. Import and Kiwix mounts are read-only.
- Dashboard is protected by an auto-generated access token (`_state/ui_token.txt`, or `EOW_AUTH_TOKEN`). Do not expose port `8787` or `8888` directly to the internet - put it behind a VPN/reverse proxy with TLS.
- No credentials, API keys, or analytics are included in the image. See [SECURITY.md](SECURITY.md) for the full policy.
- Rate limit applies to aria2/curl/wget phases; Hugging Face downloads (`20_survivor_library`) do not support a rate cap (the schedule window still queues the phase).
- Only fetch material you have the right to store; the built-in sources are public-domain, CC-licensed, or otherwise free to redistribute. Keep upstream attribution/license files with redistributed content.

## Roadmap
- [x] Bundled Kiwix-serve reader so downloaded ZIMs can be read from the same container
- [x] Manifest/file browser with search over downloaded files
- [x] Per-phase progress/ETA + bandwidth/schedule controls
- [x] Kiwix update watcher (latest upstream ZIM editions vs installed)
- [x] Curated catalog packs + import-existing-library phase
- [x] Optional Docker Hub mirror job (GHCR is primary; add `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` secrets to enable the manifest mirror)
- [x] `aarch64` TOS package build (separate app entity)
- [ ] Localized descriptions for all 26 TOS languages (currently English fallback, compliant)
- [ ] OPDS catalog for e-readers & optional offline AI assistant

See [docs/COMPARISON.md](docs/COMPARISON.md) for how EOW Library Builder relates to Kiwix/Internet-in-a-Box, RACHEL, Project N.O.M.A.D., PrepperDisk, ArchiveBox, and more.

## Credits & upstream projects
EOW Library Builder automates downloading from fantastic independent projects:
- [Kiwix](https://www.kiwix.org/) / openZIM / Wikimedia / Stack Exchange
- [Survivor Library](https://www.survivorlibrary.com/)
- [CD3WD](https://cd3wdproject.org/) and the [Internet Archive](https://archive.org/)
- [Hugging Face](https://huggingface.co/datasets/SFRNai/survivor-library-pdfs)
- WHO, MSF, ICRC, Ready.gov/FEMA, Canadian Red Cross, USGS, Prelinger Archives and other public-domain/openly licensed sources

Built by [StefanThePro](https://github.com/StefanYasin). If this helps you, share it, improve it, and keep offline knowledge alive.

## License
MIT - see [LICENSE](LICENSE). Upstream content is distributed under its own licenses, not the MIT license.

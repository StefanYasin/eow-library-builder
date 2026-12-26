# EOW Library Builder

> **Build and maintain your own resilient offline library — right on your NAS.**

EOW Library Builder is an independent, self-hosted web app that turns a TerraMaster NAS (and any Docker host) into a phased, resumable offline-library factory. One clean dashboard lets you download and manage curated public-domain / openly licensed knowledge collections for emergencies, off-grid living, education, and long-term preservation.

It is **not affiliated with** TerraMaster, Kiwix, Internet Archive, Survivor Library, or any upstream content project. Upstream content keeps its own licenses; this project only automates fetching and maintaining it.

- **App ID:** `stefanthepro-eow-library`
- **Publisher:** StefanThePro
- **Current version:** `1.0.0`
- **License:** MIT (this software); content licenses vary by source
- **Platform:** Docker (`x86_64`, `aarch64` image built; TOS package currently targets `x86_64`)

---

## What it does

- **Browser dashboard** at `http://<nas-ip>:8787` with live status, disk usage, folder sizes, phase buttons, stop button, and a live log viewer.
- **Phased downloads** that run in the background on the NAS — close the browser and they keep going.
- **Resumable and idempotent:** completed files are skipped; interrupted downloads resume; each phase leaves a done marker in `_state/`.
- **Maintenance friendly:** re-run any phase with `FORCE=1` to pick up new versions/additions, or recompute manifests/checksums any time.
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

# Build locally (or use the published image ghcr.io/stefanyasin/eow-library-builder:1.0.0)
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
- `GET /health` → `{ "ok": true, ... }`
- `GET /api/status` → disk, job, phases, folders, recent logs, active log tail
- `POST /api/run` `{ "phase": "10_kiwix_essentials", "force": false }`
- `POST /api/stop`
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
- No credentials, API keys, or analytics are included. The app is LAN-facing by default on port `8787`; do not expose it directly to the internet without a reverse proxy/auth.
- Downloads are rate-neutral by default (aria2c uses up to 4 connections per file); add a reverse-proxy or bandwidth limit if you share your connection with streaming.
- Only fetch material you have the right to store; the built-in sources are public-domain, CC-licensed, or otherwise free to redistribute. Keep upstream attribution/license files with redistributed content.

## Roadmap
- [ ] Localized descriptions for all 26 TOS languages (currently English fallback, compliant)
- [ ] Optional checksum verification & scheduling UI
- [ ] Docker Hub mirror + multi-arch TOS packages
- [ ] Expand curated URL catalogs (official manuals, maps, public-domain films)
- [ ] Optional token auth for LAN-facing deployments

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

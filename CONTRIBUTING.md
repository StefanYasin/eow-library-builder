# Contributing to EOW Library Builder

Thanks for helping make offline knowledge more accessible! Contributions of all kinds are welcome:
bug reports, new curated URL lists, translations, UI improvements, documentation, and testing.

## Quick start

```bash
git clone https://github.com/StefanYasin/eow-library-builder.git
cd eow-library-builder
python3 packaging/build_package.py   # validates + builds TOS package
docker compose up -d --build          # runs the app at http://localhost:8787
```

Local server without Docker:
```bash
EOW_ROOT=./dev-data EOW_PORT=8787 EOW_SCRIPTS_DIR=./scripts EOW_AUTH_DISABLED=1 \
  python3 app/server.py
```
(`EOW_AUTH_DISABLED=1` is for local development only; never use it on a shared network.)

## Project layout
- `app/server.py` — pure stdlib HTTP server, auth, job controller, REST API
- `app/static/index.html` — self-contained dashboard (HTML/CSS/JS, no external CDN)
- `scripts/` — phase runners and URL lists (shell + `kiwix_resolve.py`)
- `packaging/` — TerraMaster TOS 7 package files + `build_package.py`
- `docs/` — screenshots, architecture, third-party notices, comparisons

## Guidelines
- Keep the app **dependency-free** in Python (stdlib only) unless there is a strong reason.
- Keep the dashboard **offline-friendly** (no external fonts/scripts/images).
- Never commit secrets, tokens, or personal paths.
- Test `python3 packaging/build_package.py`, `python3 -m py_compile app/server.py`, and
  `bash -n scripts/*.sh` before opening a PR.
- Respect upstream content licenses: only add sources that are public domain, openly licensed,
  or explicitly free to redistribute. When in doubt, link to them instead of redistributing.
- Be kind, be specific, and keep PRs focused.

## Adding content sources
Edit the URL lists in `scripts/urls/` or add targets to `scripts/kiwix_resolve.py`.
Each URL list line is `relative/path/filename|https://url`; `archive_items.txt` uses
`archive_item_id|subfolder`.

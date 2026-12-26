# Contributing to EOW Library Builder

Thanks for helping make offline knowledge more accessible! Contributions of all kinds are welcome:
bug reports, new curated URL lists, translations, UI improvements, documentation, testing, and
security reviews.

Please follow [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) and report vulnerabilities privately per
[SECURITY.md](SECURITY.md). Governance and release roles are described in [GOVERNANCE.md](GOVERNANCE.md).

## Quick start

```bash
git clone https://github.com/StefanYasin/eow-library-builder.git
cd eow-library-builder
python3 -m pip install -r requirements-dev.txt
python3 packaging/build_package.py   # validates + builds TOS package
docker compose up -d --build          # runs app + Kiwix reader at http://localhost:8787
```

Local server without Docker:
```bash
EOW_ROOT=./dev-data EOW_PORT=8787 EOW_SCRIPTS_DIR=./scripts EOW_AUTH_DISABLED=1 \
  python3 app/server.py
```
(`EOW_AUTH_DISABLED=1` is for local development only; never use it on a shared network.)

## Checks before opening a PR

```bash
python -m ruff check .
python -m pytest --cov=app --cov=scripts --cov=tools --cov=packaging --cov-fail-under=80
python packaging/build_package.py
python packaging/build_package.py --platform aarch64 --app-id stefanthepro-eow-library-aarch64
shellcheck -x scripts/*.sh
git diff --check
```

CI runs the same checks on Python 3.12 and 3.13, plus ShellCheck, CodeQL, and package checksum
verification. Pre-commit config is provided in `.pre-commit-config.yaml`.

## Project layout
- `app/server.py` - pure stdlib HTTP server, auth, job controller, progress sampler, file index, Kiwix watcher, REST API
- `app/static/index.html` - self-contained dashboard (HTML/CSS/JS, no external CDN)
- `scripts/` - phase runners, `kiwix_resolve.py`, URL lists and curated `urls/catalogs/`
- `packaging/` - TerraMaster TOS 7 package files + `build_package.py` (x86_64 and aarch64 variants)
- `tools/publish_tos.py` - TerraMaster Agent API publish/withdraw/supplement helper (`TDP_API_TOKEN` env only)
- `tests/` - pytest suite (server, scripts, packaging, publishing helper, URL lists)
- `docs/` - standards, API/OpenAPI, catalogs, publishing runbook, comparison, third-party notices, landing page

## Guidelines
- Keep the app **dependency-free** in Python (stdlib only) unless there is a strong reason; dev-only
  packages belong in `requirements-dev.txt`.
- Keep the dashboard **offline-friendly** (no external fonts/scripts/images) and escape all
  dynamic content.
- Never commit secrets, tokens, or personal paths. Use environment variables.
- Keep API/UI backwards-compatible within a major version; document user-visible changes in
  `CHANGELOG.md` (Keep a Changelog) and update docs/OpenAPI where relevant.
- Use Conventional Commit style messages (`feat:`, `fix:`, `docs:`, `test:`, `chore:`) where practical.
- Respect upstream content licenses: only add sources that are public domain, openly licensed, or
  explicitly free to redistribute. Document attribution in `docs/THIRD_PARTY.md` and
  `docs/CATALOGS.md`.
- Be kind, be specific, and keep PRs focused.

## Adding content sources
Edit the URL lists in `scripts/urls/` or add targets to `scripts/kiwix_resolve.py`.
Each URL list line is `relative/path/filename|https://url`; `archive_items.txt` uses
`archive_item_id|subfolder`. See [docs/CATALOGS.md](docs/CATALOGS.md).

## Releasing
Maintainers follow [docs/PUBLISHING.md](docs/PUBLISHING.md) (version bump, tag, GitHub Actions
release, TerraMaster Agent API submission).

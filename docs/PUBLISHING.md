# Release & TerraMaster publishing guide

This is the maintainer runbook for shipping a new version of EOW Library Builder.

## 1. Prepare the version

1. Update the version in all places (a test enforces consistency):
   - `app/server.py` (`APP_VERSION`)
   - `packaging/config.ini` (`version`)
   - `Dockerfile` (`ARG APP_VERSION`)
   - `docker-compose.yml` and `packaging/docker-compose.yml` (image tags)
   - `CHANGELOG.md` (new `## X.Y.Z` section)
   - `CITATION.cff` (`version`, `date-released`)
2. Run the checks locally:

```bash
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m pytest --cov=app --cov=scripts --cov=tools --cov=packaging --cov-fail-under=80
python packaging/build_package.py
python packaging/build_package.py --platform aarch64 --app-id stefanthepro-eow-library-aarch64
```

## 2. Publish the GitHub release

```bash
git add -A
git commit -m "release: vX.Y.Z"
git push origin main
git tag vX.Y.Z
git push origin vX.Y.Z
```

Tag push triggers:

- **CI** (branch/PR also) — lint, tests, coverage gate, ShellCheck, package validation.
- **Build and publish container** - multi-arch (`linux/amd64`, `linux/arm64`) GHCR image with SBOM +
  max provenance attestations and keyless cosign signature. If `DOCKERHUB_USERNAME` and
  `DOCKERHUB_TOKEN` repository secrets exist, the same manifest is mirrored to Docker Hub
  (`docker.io/<DOCKERHUB_USERNAME>/eow-library-builder:<tag>`), which TOS package installation
  requires. The hand-kept `packaging/docker-compose.yml` uses `stefanyasin/eow-library-builder`.
- **Release packages** — x86_64 and aarch64 TOS packages, SHA-256 checksums, keyless Sigstore
  blob signatures + certificates (`.sig` / `.pem`), source SPDX SBOM, build-provenance attestation,
  and a GitHub Release with all assets.

To rebuild/re-sign assets for an existing release without moving the tag, run the release workflow
manually: `gh workflow run release.yml -f tag=vX.Y.Z --ref main`.

Wait for both tag workflows to finish:

```bash
gh run list --limit 10
gh release view vX.Y.Z
```

If the Docker Hub mirror was skipped (secrets added later, or rebuilding an existing tag), run it
manually after the GHCR build succeeds:

```bash
gh workflow run dockerhub-mirror.yml -f tag=X.Y.Z --ref main
gh run list --workflow dockerhub-mirror.yml --limit 3
docker buildx imagetools inspect stefanyasin/eow-library-builder:X.Y.Z
```

The TOS package compose references the Docker Hub image, so **do not submit to TerraMaster until
that manifest exists and is anonymously pullable**.

## 3. Submit to TerraMaster (Agent API)

The helper `tools/publish_tos.py` uses only the standard library and reads the token from
`TDP_API_TOKEN` (never pass tokens as command-line arguments or commit them):

```bash
export TDP_API_TOKEN="tdp_..."   # PowerShell: $env:TDP_API_TOKEN = "..."
python tools/publish_tos.py status
EXPECTED_SHA="$(cut -d' ' -f1 <(curl -fsSL https://github.com/StefanYasin/eow-library-builder/releases/download/v1.2.1/stefanthepro-eow-library.tar.gz.sha256))"
python tools/publish_tos.py submit \
  --tag 1.2.1 \
  --url https://github.com/StefanYasin/eow-library-builder/releases/download/v1.2.1/stefanthepro-eow-library.tar.gz \
  --sha256 "$EXPECTED_SHA" \
  --comments "Short reviewer-facing summary (max 500 characters)."
```

What `submit` does:

1. `POST /v1/apps/{uuid}/versions` → validation task.
2. Polls the task (`all_status` 2 = passed, 3 = failed) and prints every failed step's message and
   advice without confirming.
3. Fetches the parse result and checks `version_number` matches the tag, `platform` matches the
   app, and (when `--sha256` is given) `file_hash` matches the published checksum before confirming;
   on mismatch it cancels the task instead of creating a bad version.
4. Optionally uploads a supporting attachment (`--attachment release-notes.pdf`), confirms with
   comments, and prints the new version UUID.

Useful follow-ups:

```bash
python tools/publish_tos.py reviews --version-id <uuid>
python tools/publish_tos.py supplement --version-id <uuid> --comments "..."   # status 8
python tools/publish_tos.py withdraw --version-id <uuid> --comments "Superseded by 1.2.1"
python tools/publish_tos.py takedown --version-id <uuid> --comments "Security issue"
```

Notes:

- Only one version per app can be in review (`status=0`) at a time, and only one validation task
  can run per developer at a time.
- The release package URL host must match the app repo host (`github.com`).
- The x86_64 app entity is `stefanthepro-eow-library` (UUID `1cd915cf-09ed-48d8-b45c-8e8bbb1244a1`).
- aarch64 is a separate app entity because architecture is fixed per app: app ID
  `stefanthepro-eow-library-aarch64`, UUID `2919e410-1b76-433a-b99e-f4e8b96c47df`. Pass it with
  `--app 2919e410-1b76-433a-b99e-f4e8b96c47df` or `TDP_APP_UUID`, and submit
  `stefanthepro-eow-library-aarch64.tar.gz`.
- If you ever replace a GitHub Release asset at the exact same URL, TerraMaster's validator may
  serve a cached copy of the previous bytes; append a harmless query string (for example
  `?v=<sha256-prefix>`) to `browser_download_url` so the new bytes are fetched.
- Never log or share `TDP_API_TOKEN`; rotate it in the developer portal if it is exposed.

## 4. After publishing

- Verify the GHCR and Docker Hub images anonymously:
  `docker pull ghcr.io/stefanyasin/eow-library-builder:X.Y.Z` and
  `docker pull stefanyasin/eow-library-builder:X.Y.Z`
- Verify the TOS package itself: 4 files only, one service, `user: "1000:1000"`, healthcheck,
  `image: stefanyasin/eow-library-builder:X.Y.Z`, no `ghcr.io`, no `${...}` variables, no
  `privileged`/`host` network.
- Verify signature/provenance (commands in [STANDARDS.md](STANDARDS.md)).
- Update the NAS compose file and deploy via Portainer / TOS Docker Manager.
- Announce the release in the GitHub Release notes (auto-generated) and update the landing page if
  needed.

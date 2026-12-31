# Engineering, security & open-source standards

EOW Library Builder aims to be a model small self-hosted project: boring to operate, easy to audit,
and built with the same practices used by mature open-source infrastructure. This page maps each
claim to something you can inspect or verify.

## At a glance

| Area | Standard / practice | Evidence |
|---|---|---|
| License | OSI-approved MIT, SPDX identifier `MIT` | [LICENSE](../LICENSE), OCI image label `org.opencontainers.image.license` |
| Versioning | [Semantic Versioning 2.0.0](https://semver.org/) | Tags `vX.Y.Z`, [CHANGELOG.md](../CHANGELOG.md) |
| Changelog | [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/) | [CHANGELOG.md](../CHANGELOG.md) |
| Commits | Conventional Commits style encouraged | [CONTRIBUTING.md](../CONTRIBUTING.md) |
| Python style | Ruff (`E`, `F`, `W`, `I`, `B`) | [pyproject.toml](../pyproject.toml), CI `Lint (ruff)` |
| Shell style | ShellCheck on every `scripts/*.sh` | CI `ShellCheck` job |
| Tests | pytest, Python 3.12 + 3.13, coverage gate **80%** | [tests/](../tests), CI `Tests` job |
| Static analysis | CodeQL (`security-extended`) on push/PR/weekly | [.github/workflows/codeql.yml](../.github/workflows/codeql.yml) |
| Supply-chain posture | OpenSSF Scorecard published to GitHub code scanning | [.github/workflows/scorecard.yml](../.github/workflows/scorecard.yml) |
| Dependency updates | Dependabot for Actions, pip dev tools, Docker | [.github/dependabot.yml](../.github/dependabot.yml) |
| GitHub Actions pinning | Every third-party action pinned to a full commit SHA with version comment | [.github/workflows/](../.github/workflows/) |
| Build provenance | GitHub artifact attestations for release packages | [.github/workflows/release.yml](../.github/workflows/release.yml) |
| Container SBOM | BuildKit SBOM attestation attached to image digest | `docker-publish.yml` (`sbom: true`) |
| Container provenance | BuildKit max-mode provenance attestation | `docker-publish.yml` (`provenance: mode=max`) |
| Image signing | Keyless Sigstore / cosign signature by digest | `docker-publish.yml` (`cosign sign --yes`) |
| Source SBOM | SPDX JSON published with each release | `anchore/sbom-action` in `release.yml` |
| Reproducible packages | Fixed tar metadata + `gzip mtime=0` | [packaging/build_package.py](../packaging/build_package.py); tested in `test_packaging.py` |
| Release checksums | SHA-256 per package + combined `SHA256SUMS` | GitHub Releases assets |
| Signed release blobs | Keyless Sigstore signatures + certificates (`.sig` / `.pem`) for packages and `SHA256SUMS` | `release.yml` (`cosign sign-blob`), GitHub Releases assets |
| Container hardening | Non-root `1000:1000`, no privileged mode, no host network, no Docker socket | [Dockerfile](../Dockerfile), compose files |
| Health checks | Container `HEALTHCHECK` + public `GET /health` | [Dockerfile](../Dockerfile) |
| API description | OpenAPI 3.0.3 document for all endpoints | [docs/openapi.yaml](openapi.yaml) |
| Web security | Token auth, CSRF header + same-origin checks, path traversal & symlink protection, safe inline types, `nosniff`, `X-Frame-Options`, no-referrer | [app/server.py](../app/server.py), [SECURITY.md](../SECURITY.md) |
| Secrets | No tokens/keys in repo or image; `TDP_API_TOKEN` env only for publishing helper; generated dashboard token stored 0600 | `tools/publish_tos.py`, `app/server.py` |
| Privacy | No telemetry, analytics, CDNs, or cloud accounts; UI loads zero external assets | `app/static/index.html` |
| Community health | Code of Conduct 2.1, Governance, Support, Security policy, issue/PR templates, Citation | [CODE_OF_CONDUCT.md](../CODE_OF_CONDUCT.md), [GOVERNANCE.md](../GOVERNANCE.md), [SUPPORT.md](../SUPPORT.md), [SECURITY.md](../SECURITY.md), [CITATION.cff](../CITATION.cff) |
| TerraMaster packaging | TOS 7 Chapter 9 checks: 4 packaged files, JSON config, 26-language set covering all 14 required locales, safe SVG icon, exactly one non-root service with a healthcheck, literal env values, Docker Hub image pinned to the app version (no ghcr/quay/privileged/host network in the TOS compose) | [packaging/build_package.py](../packaging/build_package.py), [packaging/docker-compose.yml](../packaging/docker-compose.yml) |
| Docker Hub mirror | Optional multi-arch manifest mirror (`dockerhub-mirror.yml`) publishes the verified GHCR image to Docker Hub for TOS installation; byte-identical manifest, no rebuild | [.github/workflows/dockerhub-mirror.yml](../.github/workflows/dockerhub-mirror.yml) |

## Verify a release yourself

```bash
# 1. Package checksum
sha256sum -c stefanthepro-eow-library.tar.gz.sha256

# 2. GitHub build provenance attestation (requires GitHub CLI)
gh attestation verify stefanthepro-eow-library.tar.gz \
  --repo StefanYasin/eow-library-builder

# 3. Keyless Sigstore blob signature on the package
cosign verify-blob stefanthepro-eow-library.tar.gz \
  --signature stefanthepro-eow-library.tar.gz.sig \
  --certificate stefanthepro-eow-library.tar.gz.pem \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity-regexp 'https://github.com/StefanYasin/eow-library-builder/.github/workflows/.*'

# 4. Keyless Sigstore signature on the container image
cosign verify ghcr.io/stefanyasin/eow-library-builder:1.2.1 \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity-regexp 'https://github.com/StefanYasin/eow-library-builder/.github/workflows/.*'

# 5. Reproducible TOS package
python packaging/build_package.py
diff <(cut -d' ' -f1 dist/stefanthepro-eow-library.tar.gz.sha256) \
     <(cut -d' ' -f1 <(curl -fsSL https://github.com/StefanYasin/eow-library-builder/releases/download/v1.2.1/stefanthepro-eow-library.tar.gz.sha256))
```

The container image is published with BuildKit provenance and SBOM attestations; inspect them with:

```bash
docker buildx imagetools inspect ghcr.io/stefanyasin/eow-library-builder:1.2.1
```

## OpenSSF guidance

We align with the [OpenSSF](https://openssf.org/) ecosystem:

- **Scorecard** runs weekly and on `main`; results are uploaded as SARIF to GitHub code scanning and
  published to the public Scorecard API (badge in the README).
- **OpenSSF Best Practices Badge criteria** — this document, `SECURITY.md`, `CONTRIBUTING.md`,
  `CHANGELOG.md`, `LICENSE`, tests, CI, signed releases, and vulnerability reporting are maintained
  to satisfy the passing-level criteria. The project is not claiming a badge until it is formally
  registered on bestpractices.dev.
- **SLSA** — release artifacts carry GitHub-signed build provenance attestations, and container
  images carry BuildKit max-mode provenance plus SBOM attestations. We describe what is actually
  emitted rather than claiming a certification level.

## Design principles

1. **Dependency-free runtime.** The web server, dashboard, packaging builder, and publishing helper
   use only the Python standard library; content tools live in the container image.
2. **Offline-first UI.** No external fonts, scripts, images, or analytics; works on an isolated LAN.
3. **Fail safely.** Free-space preflight, resumable phases, timestamped done markers, log rotation,
   atomic settings writes, and guarded destructive operations.
4. **Least privilege.** Non-root user, read-only mounts for import/kiwix data, no Docker socket.
5. **Honest catalogs.** Only public-domain, openly licensed, or freely downloadable sources with
   attribution notes in [CATALOGS.md](CATALOGS.md) and [THIRD_PARTY.md](THIRD_PARTY.md).
6. **Reviewable changes.** Small commits, tests for behavior changes, CI gates, and documented
   release steps in [PUBLISHING.md](PUBLISHING.md).

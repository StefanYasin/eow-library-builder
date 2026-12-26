# Changelog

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

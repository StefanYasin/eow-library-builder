# How EOW Library Builder compares

The offline-knowledge space has excellent projects. EOW Library Builder is designed to fill a
specific gap: **a turnkey, self-hosted library builder/manager/reader for NAS users (especially
TerraMaster TOS) that orchestrates many upstream collections in resumable phases**.

| Capability / project | EOW Library Builder | Kiwix / Internet-in-a-Box (IIAB) | RACHEL / World Possible | Project N.O.M.A.D. | PrepperDisk | ArchiveBox |
|---|---|---|---|---|---|---|
| Runs on a NAS (Docker) with a web dashboard | Yes — TOS 7 app + Compose | Partial — Linux/Pi-focused IIAB | Partial — dedicated hardware/server | Partial — Linux PC | No — prebuilt hardware | Yes — Docker |
| One-click phased offline-library builder (ZIMs + PDFs + archive.org + Hugging Face) | Yes — built in | Partial — content catalog + ZIM downloads | Partial — bundled content, not a custom builder | Yes — curated setup | Partial — content preloaded | No — general web archiver |
| Resumable, idempotent phase markers | Yes | Partial — updates via image rebuild | Partial — updates via image | Partial — installer/updates | No — manual | Partial — per-snapshot |
| Curated survival/reference mix beyond education | Yes — Kiwix + Survivor Library + CD3WD + manuals + preparedness/medical/map catalogs + declassified lists | Partial — mostly ZIM/education | Partial — education-focused | Yes — Kiwix + courses + maps + AI | Yes — curated prepper package | No — user-defined URLs |
| Custom URL queue | Yes — dashboard | Partial — URL/ZIM manager | Partial | Partial | No | Yes |
| Live per-phase progress/ETA | Yes | Partial | Partial | Partial | No | Partial |
| Bandwidth limit + off-peak scheduler | Yes — aria2/curl/wget + queued schedule | Partial | Partial | Partial | No | Partial |
| Import existing USB/NAS library | Yes — phase 05 read-only import | Partial | Partial | Partial | No | Partial |
| Dedicated offline reader/serving | Yes — Kiwix-serve sidecar + Open Library button | Yes — Kiwix server | Yes — built-in | Yes — dashboard | Yes — Kiwix | No |
| ZIM update watcher | Yes — compare installed vs latest upstream | Partial — catalog updates | Partial | Partial | No | N/A |
| File browser/search over downloaded library | Yes — dashboard search/preview/download | Partial | Partial | Partial | Partial | Yes — archive UI |
| Optional offline AI assistant | Roadmap | No | No | Yes | Partial | No |
| Offline maps | Partial — map references + custom URL queue | Partial — OSM integration | Partial — RACHEL modules | Yes | Partial | Partial |
| Open source, self-hosted, no subscription | Yes — MIT | Yes — GPL | Yes — non-profit | Yes | No — hardware/product | Yes |
| TOS App Center listing | Submitted — pending review | No | No | No | No | No |
| Signed images, SBOM + provenance, reproducible packages | Yes | Partial | Partial | Partial | No | Partial |

## Implemented since 1.1.0

- Kiwix-serve sidecar reader, Kiwix update watcher, and dashboard "Open Kiwix Library" button.
- Manifest/file browser with search, folder filter, sorting, pagination, safe preview/download.
- Per-phase progress/ETA plus bandwidth limit and off-peak scheduled starts.
- Import-existing-library phase and curated preparedness/medical/maps/films catalogs.
- aarch64 TOS package variant, Agent API publishing helper, tests/CI/CodeQL/Scorecard,
  SBOM/provenance/cosign signing, and optional Docker Hub mirror.

## Ideas worth adopting next

- Localized `.lang` descriptions for all 26 TOS languages (currently English fallback, compliant).
- OPDS catalog for e-readers (Calibre-Web parity).
- Library replication/sync between NAS boxes and BitTorrent distribution of built libraries.
- Optional offline RAG/AI assistant with citations over the local manifest.
- Full IIAB/RACHEL-style captive portal + Wi-Fi AP mode.

## What we will not do
- Bundle or redistribute copyrighted books from shadow libraries.
- Present misinformation/pseudoscience as fact; upstream curated sources keep their own terms.
- Require a cloud account or subscription.

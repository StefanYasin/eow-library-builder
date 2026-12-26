# How EOW Library Builder compares

The offline-knowledge space has excellent projects. EOW Library Builder is designed to fill a
specific gap: **a turnkey, self-hosted library builder/manager for NAS users (especially
TerraMaster TOS) that orchestrates many upstream collections in resumable phases**.

| Capability / project | EOW Library Builder | Kiwix / Internet-in-a-Box (IIAB) | RACHEL / World Possible | Project N.O.M.A.D. | PrepperDisk | ArchiveBox |
|---|---|---|---|---|---|---|
| Runs on a NAS (Docker) with a web dashboard | ✅ TOS 7 app + Compose | ✅ Linux/Pi-focused IIAB | ✅ dedicated hardware / server | ✅ Linux PC | ✅ prebuilt hardware | ✅ Docker |
| One-click phased offline-library builder (ZIMs + PDFs + archive.org + Hugging Face) | ✅ built in | partial (content catalog + ZIM downloads) | bundled content, not a custom builder | ✅ curated setup | content preloaded | ❌ general web archiver |
| Resumable, idempotent phase markers | ✅ | updates via image rebuild | updates via image | installer/updates | manual | per-snapshot |
| Curated survival/reference mix beyond education | ✅ Kiwix + Survivor Library + CD3WD + manuals + declassified lists | mostly ZIM/education | education-focused | ✅ Kiwix + courses + maps + AI | ✅ curated prepper package | user-defined URLs |
| Custom URL queue | ✅ dashboard | ✅ URL/ZIM manager | ❌ | partial | ❌ | ✅ |
| Optional offline AI assistant | roadmap | ❌ | ❌ | ✅ | ❌ | ❌ |
| Offline maps | roadmap/extra URLs | ✅ OSM integration | ✅ RACHEL modules | ✅ | ✅ | ❌ |
| Dedicated offline reader/serving | roadmap (Kiwix-serve sidecar) | ✅ Kiwix server | ✅ built-in | ✅ dashboard | ✅ Kiwix | ❌ |
| Reader apps included | roadmap | ✅ | ✅ | ✅ | ✅ | ❌ |
| Open source, self-hosted, no subscription | ✅ MIT | ✅ | ✅ non-profit | ✅ | ❌ hardware/product | ✅ |
| TOS App Center listing | ✅ submitted (pending) | ❌ | ❌ | ❌ | ❌ | ❌ |

## Ideas worth adopting (now vs later)

**Now / near-term**
- Optional **Kiwix-serve sidecar** (serve downloaded ZIMs from the same stack) — highest-impact next feature.
- **Manifest/file browser** with search over downloaded files (Calibre-Web / ArchiveBox-style).
- **Webhook notifications** (implemented: `EOW_WEBHOOK_URL`) and per-phase progress/ETA parsing.
- **Bandwidth/schedule controls** for shared home connections.
- **Localized `.lang` descriptions** for all 26 TOS languages (currently English fallback).

**Later**
- OPDS catalog for e-readers (Calibre-Web parity).
- Full IIAB/RACHEL-style captive portal + Wi-Fi AP mode.
- Library replication/sync between NAS boxes and BitTorrent distribution of built libraries
  (PrepperDisk-style sharing).
- Multi-architecture TOS packages (`aarch64`) published alongside `x86_64`.

## What we will not do
- Bundle or redistribute copyrighted books from shadow libraries.
- Present misinformation/pseudoscience as fact; upstream curated sources keep their own terms.
- Require a cloud account or subscription.

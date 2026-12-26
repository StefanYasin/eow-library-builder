# HTTP API

The dashboard talks to the same REST API you can automate against. The machine-readable
description is [openapi.yaml](openapi.yaml).

## Authentication

- Send `X-EOW-Token: <token>` on `/api/*` requests (or `?token=<token>` where headers are
  inconvenient). `/health` is public for container healthchecks.
- `POST` requests must also send `X-Requested-With: EOW-UI`. If an `Origin` header is present it
  must match the request `Host` (blocks cross-site requests).
- On first boot the token is generated, written to `EOW-Library/_state/ui_token.txt` (mode 0600),
  and printed once in the container log. Override with `EOW_AUTH_TOKEN`.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Public liveness/version probe |
| GET | `/api/status` | Disk, job (progress/schedule), phases, folders, logs, settings, kiwix URL |
| POST | `/api/run` | Start a phase or batch: `{ "phase": "10_kiwix_essentials", "force": false, "allow_low_space": false }` |
| POST | `/api/stop` | Stop the running job or cancel a scheduled job |
| GET | `/api/log?file=<name>.log` | Tail a log (filename validated) |
| GET | `/api/logs` | List recent logs |
| GET | `/api/urls` | List custom URL queue |
| POST | `/api/urls` | Add custom URL: `{ "url": "https://...", "filename": "optional.pdf" }` |
| GET | `/api/settings` | Current rate limit / off-peak schedule settings |
| POST | `/api/settings` | Update settings (validated; persisted in `_state/settings.json`) |
| GET | `/api/files` | Search/paginate the library index: `q`, `folder`, `offset`, `limit` (≤200), `sort=path\|size\|mtime`, `order=asc\|desc`, `refresh=1` |
| GET | `/api/file?path=<relative path>` | Download/preview a file under the library root (state/log dirs blocked) |
| GET | `/api/kiwix/updates` | Compare installed ZIMs with latest upstream editions (`refresh=1` bypasses the 1-hour cache) |

## Examples

```bash
TOKEN="$(cat EOW-Library/_state/ui_token.txt)"
curl -s -H "X-EOW-Token: $TOKEN" http://nas:8787/api/status
curl -s -H "X-EOW-Token: $TOKEN" -H "X-Requested-With: EOW-UI" -H "Content-Type: application/json" \
  -d '{"phase":"90_verify"}' http://nas:8787/api/run
curl -s -H "X-EOW-Token: $TOKEN" "http://nas:8787/api/files?q=who&folder=Official_Guides"
```

Progress fields in `job.progress`:

```json
{
  "phase": "10_kiwix_essentials",
  "percent": 27.0,
  "bytes_done": 1288490188,
  "bytes_expected": 4831838208,
  "bytes_per_sec": 12582912,
  "eta_seconds": 240,
  "source": "aria2"
}
```

`source` is `aria2` or `tqdm` when a parser hint is present, otherwise `growth` (filesystem growth
against the phase estimate). During a batch, `job.phase_actual` tracks the currently executing
phase.

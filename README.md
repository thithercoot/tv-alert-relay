# tv-alert-relay

Tiny HTTP relay so TradingView can wake a Cursor webhook routine.

TradingView webhooks cannot set `Authorization` headers. This service
accepts `POST /tv/<PATH_TOKEN>` and forwards the raw body to the
upstream URL as JSON:

```json
{"source":"tradingview","body":"<raw text>","received_at":"<UTC ISO>"}
```

with `Authorization: Bearer $FORWARD_SECRET`.

## Endpoints

- `GET /` — returns `ok`
- `POST /tv/<PATH_TOKEN>` — forwards the body; responds `200` with
  `{"ok":true,"upstream_status":<int>}` (`0` means the upstream call failed)

## Environment

All of these are required except `PORT`:

- `FORWARD_URL` — upstream webhook URL (required)
- `FORWARD_SECRET` — bearer token for the upstream webhook (required)
- `PATH_TOKEN` — random path segment that callers must include (required)
- `PORT` — listen port (Render sets this)

No secrets or tokens are stored in this repository. Set them as
environment variables on the host.

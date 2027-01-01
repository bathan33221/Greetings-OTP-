# SAFI Business Manager

FastAPI + SQLite backend with a mobile-first PWA (Admin & Client panels), Lamix API sync, live SMS OTP streaming, atomic number assignment, inventory and APK hosting. All UI text is English.

## Quick start

```bash
pip install -r requirements.txt
python api_server.py
# or: uvicorn api_server:app --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000` on your phone or desktop. Add to Home Screen to install as an app.

Default demo credentials (change via `.env` / environment variables before production):
- Admin: `admin` / `Admin@12345`
- Demo client: `demo` / `Demo@12345`
- Pending client (for approval test): `client` / `Client@12345`

By default the app runs in **Lamix demo mode** so ranges, unassigned numbers and realistic live OTPs are generated automatically.

## Configuration

Copy `.env.example` to `.env` and set the Lamix endpoints and credentials:

| Variable | Purpose |
| --- | --- |
| `LAMIX_BASE_URL` | Base URL of upstream API; empty = demo mode |
| `LAMIX_API_KEY` | Developer API key (Bearer for `/v1/*` on UnixSMS) |
| `LAMIX_OTPS_TOKEN` | Simple API V2 token for UnixSMS `/v2/cdr?token=` |
| `LAMIX_UNIX_MODE` | `1` enables UnixSMS normalization + 2.2s global request pacing |
| `LAMIX_AUTH_HEADER` / `LAMIX_AUTH_PREFIX` | Auth header name and prefix (default `Authorization` / `Bearer`) |
| `LAMIX_RANGES_PATH` | GET path returning ranges (default `/api/ranges`; UnixSMS `/v1/ranges`) |
| `LAMIX_UNASSIGNED_PATH` | GET path returning unassigned numbers (default `/api/unassigned`; UnixSMS `/v1/numbers`) |
| `LAMIX_OTPS_PATH` | GET path returning SMS messages (default `/api/messages`; UnixSMS `/v2/cdr`), supports `?since=<UTC ISO>` for generic APIs |
| `SAFI_OTP_POLL_INTERVAL` | Fast OTP poll interval in seconds (default `1.5`, auto `2.2` in UnixSMS live mode) |
| `SAFI_UPSTREAM_MIN_GAP` | Minimum seconds between upstream calls in UnixSMS mode (default `2.2`) |
| `SAFI_SYNC_INTERVAL` | Ranges & pool sync interval in seconds (default `60`) |
| `SAFI_ADMIN_USERNAME` / `SAFI_ADMIN_PASSWORD` | Admin login |
| `SAFI_JWT_SECRET` | Persist JWT signing key across reinstalls |
| `SAFI_DEFAULT_DAILY_LIMIT` | Default rolling 24h per-range assignment limit |
| `SAFI_DB_PATH` / `SAFI_UPLOAD_DIR` | SQLite database and APK storage paths |

### UnixSMS live setup
Set `LAMIX_BASE_URL=https://agent-api.unixsms.com`, `LAMIX_API_KEY=<Developer API Key>`, `LAMIX_OTPS_TOKEN=<Simple API V2 API Token>`, paths `/v1/ranges`, `/v1/numbers`, `/v2/cdr`, `LAMIX_UNIX_MODE=1`, `LAMIX_DEMO_MODE=0`. UnixSMS enforces at least 2 seconds between V1+V2 requests for one agent, so a shared async throttle paces all upstream calls (fast OTP poll and 60s sync) automatically. Ranges without an explicit prefix are derived from the number pool (e.g. `474`, `479`).

### Expected response shapes
The adapter accepts lists directly or wrapped in `data`, `items`, `ranges`, `numbers`, `unassigned`, `messages`, `otps`, `sms`, `result`.

- Ranges: `{"id", "prefix" | "range_prefix", "sub_prefix", "name" | "range_name"}`
- Unassigned numbers: `{"number" | "phone" | "msisdn", "sub_prefix"}` (UnixSMS agent-owned free numbers have `status="assigned"` and `assigned_client=null`)
- OTP messages: `{"id", "phone" | "number" | "num" | "to", "panel_username" | "account", "message" | "text" | "body", "received_at" | "dt" | "timestamp", "service" | "cli"}`

OTP ownership is resolved by exact/canonical phone match against assigned numbers (and last allocation), then by linked `panel_username`. Unmatched messages are visible to Admin only.

## Key features

- **JWT auth**: signup creates `pending` clients; Admin can approve, suspend or reactivate. Suspended sessions are disconnected immediately.
- **Panel linking**: direct link when username is free; conflict creates an admin approval/reject request.
- **Atomic assignment**: `BEGIN IMMEDIATE` SQLite transaction enforces a rolling 24-hour per-range limit (`daily_limit` override per client or global default). Returns and bulk returns are logged in `allocations`.
- **Live OTPs**: `_fast_otp_poll_loop` polls every 1.5s, normalizes timestamps to UTC, extracts alphanumeric codes, deduplicates via `external_id`, and stores with `idx_otp_received_at` and `idx_otp_user_received_at` indexes.
- **Real-time SSE**: `GET /api/otps/stream?token=<JWT>` pushes new OTPs. Strict privacy enforced server-side: clients only receive their own OTPs, Admin receives all.
- **APK hosting**: `POST /api/admin/upload-apk` publishes an `.apk` (max 100 MB) and `GET /downloads/` provides an install page; `GET /downloads/{filename}` serves the file.
- **Non-blocking**: heavy SQLite operations run through `asyncio.to_thread()`.

## API overview

| Method | Path | Access |
| --- | --- | --- |
| POST | `/api/auth/signup`, `/api/auth/login` | Public |
| GET | `/api/auth/me`, `/api/apk/latest` | Authenticated |
| GET | `/api/admin/dashboard`, `/api/admin/users`, `/api/admin/panel-conflicts`, `/api/admin/ranges`, `/api/admin/numbers`, `/api/admin/inventory`, `/api/admin/otps` | Admin |
| POST | `/api/admin/users/{id}/status`, `/api/admin/users/{id}/limit`, `/api/admin/panel-conflicts/{id}/decide`, `/api/admin/numbers/bulk-return`, `/api/admin/inventory`, `/api/admin/settings`, `/api/admin/sync`, `/api/admin/upload-apk` | Admin |
| GET | `/api/client/overview`, `/api/client/history`, `/api/client/otps` | Client |
| POST | `/api/client/numbers/assign`, `/api/client/numbers/{number}/return`, `/api/client/panel-link` | Client |
| DELETE | `/api/client/panel-link` | Client |
| GET | `/api/otps/stream` | Authenticated (SSE) |

## Deploy on Enzonic (Python server)

1. Upload this repository's files to the server root (`/home/container`): `main.py`, `api_server.py`, `requirements.txt`, `static/`.
2. In **Startup → Startup command**, use:

```sh
mkdir -p /home/container/.tmp; export TMPDIR=/home/container/.tmp; export PORT=${SERVER_PORT}; cd /home/container && python3 -u main.py
```

3. In **Startup → Variables**, set secrets there (never commit them to GitHub):
   - `SAFI_ADMIN_USERNAME`, `SAFI_ADMIN_PASSWORD` (strong password)
   - `SAFI_JWT_SECRET` (long random string, keeps sessions valid across restarts)
   - `LAMIX_BASE_URL`, `LAMIX_API_KEY`, `LAMIX_DEMO_MODE=0` when your Lamix credentials are ready
4. Restart the server and open `https://<your-enzonic-address>`.

## Production notes

Run behind TLS (reverse proxy such as Nginx/Caddy) with `X-Accel-Buffering: no` for SSE, set a strong `SAFI_ADMIN_PASSWORD` and fixed `SAFI_JWT_SECRET`, and restrict `/api/admin/upload-apk` to admin accounts (already enforced).

## Security / GitHub

`.gitignore` excludes `.env`, `*.db`, `uploads/`, `*.apk` and caches. Never commit API keys, JWT secrets, database files or uploaded APKs; keep those only on the server as environment variables / runtime files.

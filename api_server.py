"""
SAFI Business Manager - FastAPI + SQLite backend.

Features:
  * JWT authentication with admin approval / suspension
  * Panel username linking with admin conflict resolution
  * Lamix API adapter (configurable via .env, plus demo mode)
  * 60s background sync for ranges & unassigned number pool
  * 1.5s fast async OTP poller (_fast_otp_poll_loop) with alphanumeric extraction,
    UTC timestamp normalization and SQLite indexing
  * Real-time OTP delivery via SSE (/api/otps/stream) with strict owner privacy
  * Atomic number assignment with rolling 24h per-range limits
  * Number return, allocation history, inventory management
  * APK upload / update hosting (/api/admin/upload-apk, /downloads/)
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import mimetypes
import os
import re
import secrets
import sqlite3
import time
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx
import jwt
from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    WebSocket,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    StreamingResponse,
)
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


def _load_env_file() -> None:
    """Load optional .env file without extra dependencies (system env wins)."""
    env_file = BASE_DIR / ".env"
    if not env_file.is_file():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


_load_env_file()

UPLOAD_DIR = Path(os.getenv("SAFI_UPLOAD_DIR", str(BASE_DIR / "uploads"))).resolve()
DB_PATH = Path(os.getenv("SAFI_DB_PATH", str(BASE_DIR / "safi.db"))).resolve()

JWT_ALGORITHM = "HS256"
JWT_EXPIRE_HOURS = int(os.getenv("SAFI_JWT_EXPIRE_HOURS", "12"))
OTP_POLL_INTERVAL = float(os.getenv("SAFI_OTP_POLL_INTERVAL", "1.5"))
SYNC_INTERVAL = float(os.getenv("SAFI_SYNC_INTERVAL", "60"))
MAX_APK_BYTES = int(os.getenv("SAFI_MAX_APK_MB", "100")) * 1024 * 1024
DEFAULT_DAILY_LIMIT = int(os.getenv("SAFI_DEFAULT_DAILY_LIMIT", "5"))

ADMIN_USERNAME = os.getenv("SAFI_ADMIN_USERNAME", "admin").strip().lower()
ADMIN_PASSWORD = os.getenv("SAFI_ADMIN_PASSWORD", "Admin@12345")

LAMIX_BASE_URL = os.getenv("LAMIX_BASE_URL", "").strip().rstrip("/")
LAMIX_API_KEY = os.getenv("LAMIX_API_KEY", "").strip()
LAMIX_AUTH_HEADER = os.getenv("LAMIX_AUTH_HEADER", "Authorization").strip()
LAMIX_AUTH_PREFIX = os.getenv("LAMIX_AUTH_PREFIX", "Bearer").strip()
LAMIX_RANGES_PATH = os.getenv("LAMIX_RANGES_PATH", "/api/ranges").strip()
LAMIX_UNASSIGNED_PATH = os.getenv("LAMIX_UNASSIGNED_PATH", "/api/unassigned").strip()
LAMIX_OTPS_PATH = os.getenv("LAMIX_OTPS_PATH", "/api/messages").strip()
# UnixSMS agent panel: Simple API V2 CDR token (separate from developer Bearer key)
LAMIX_OTPS_TOKEN = os.getenv("LAMIX_OTPS_TOKEN", "").strip()
LAMIX_UNIX_MODE = os.getenv(
    "LAMIX_UNIX_MODE", "1" if "unixsms.com" in LAMIX_BASE_URL else "0"
).strip().lower() in ("1", "true", "yes", "on")
# UnixSMS enforces >= 2s between V1 + V2 requests for one agent.
UPSTREAM_MIN_GAP = float(os.getenv("SAFI_UPSTREAM_MIN_GAP", "2.2"))
if LAMIX_UNIX_MODE and OTP_POLL_INTERVAL < UPSTREAM_MIN_GAP:
    OTP_POLL_INTERVAL = UPSTREAM_MIN_GAP
LAMIX_DEMO_MODE = os.getenv("LAMIX_DEMO_MODE", "1" if not LAMIX_BASE_URL else "0").strip().lower() in ("1", "true", "yes", "on")

CORS_ORIGINS = [o.strip() for o in os.getenv("SAFI_CORS_ORIGINS", "*").split(",") if o.strip()]

# ---------------------------------------------------------------------------
# Time & text utilities
# ---------------------------------------------------------------------------


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def normalize_utc(value: Any) -> str:
    """Normalize any supported timestamp representation to UTC ISO-8601 Z."""
    if value is None or value == "":
        return now_utc()
    dt: datetime | None = None
    if isinstance(value, (int, float)) or (isinstance(value, str) and value.isdigit()):
        raw = float(value)
        if raw > 1e12:  # milliseconds
            raw /= 1000.0
        if raw > 1e11:  # microseconds
            raw /= 1000.0
        try:
            dt = datetime.fromtimestamp(raw, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            dt = None
    if dt is None and isinstance(value, str):
        text = value.strip().replace("/", "-")
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            for fmt in (
                "%Y-%m-%d %H:%M:%S.%f",
                "%Y-%m-%d %H:%M:%S",
                "%d-%m-%Y %H:%M:%S",
                "%Y-%m-%dT%H:%M:%S",
                "%d %b %Y %H:%M:%S",
            ):
                try:
                    dt = datetime.strptime(text, fmt)
                    break
                except ValueError:
                    continue
    if dt is None:
        return now_utc()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def phone_digits(value: Any) -> str:
    """Return national digits without leading trunk zero (0300 -> 300, 00923... -> 923...)."""
    if value is None:
        return ""
    digits = re.sub(r"\D+", "", str(value))
    if digits.startswith("00"):
        digits = digits[2:]
    elif digits.startswith("0") and len(digits) > 1:
        digits = digits[1:]
    return digits


def canonical_number(value: Any) -> str:
    """Keep national 10-digit format for local numbers, international otherwise."""
    d = phone_digits(value)
    if len(d) == 12 and d.startswith("92"):
        return d[2:]
    if len(d) == 11 and d.startswith("0"):
        return d[1:]
    return d


def clean_username(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "", value.strip()).lower()


def find_range(conn: sqlite3.Connection, num: str, sub_hint: str = "") -> sqlite3.Row | None:
    """Match a number to the most specific active range (prefix + optional sub-prefix)."""
    if sub_hint:
        exact = conn.execute(
            "SELECT id, prefix, sub_prefix FROM ranges WHERE active=1 AND prefix=? AND IFNULL(sub_prefix,'')=?",
            (num[:3], sub_hint),
        ).fetchone()
        if exact:
            return exact
        exact = conn.execute(
            "SELECT id, prefix, sub_prefix FROM ranges WHERE active=1 AND IFNULL(sub_prefix,'')=? AND ? LIKE (prefix || sub_prefix || '%')",
            (sub_hint, num),
        ).fetchone()
        if exact:
            return exact
    rows = conn.execute(
        """SELECT id, prefix, sub_prefix FROM ranges WHERE active=1
           ORDER BY LENGTH(prefix) + LENGTH(IFNULL(sub_prefix,'')) DESC"""
    ).fetchall()
    for r in rows:
        key = (r["prefix"] or "") + (r["sub_prefix"] or "")
        if key and num.startswith(key):
            return r
    return None


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode(), 200_000)
    return f"pbkdf2_sha256$200000${salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iterations, salt, digest = stored.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode(), int(iterations))
        return hmac.compare_digest(dk.hex(), digest)
    except Exception:
        return False


CODE_KEYWORDS = re.compile(r"\b(otp|code|pin|passcode|verification|verify|token|vcode|auth|one[- ]time)\b", re.I)
CODE_CANDIDATE = re.compile(r"\b[A-Z0-9]{4,10}\b")
CODE_NOISE = {
    "YOUR", "CODE", "OTP", "PIN", "VALID", "VALIDITY", "MINUTES", "MINUTE",
    "EXPIRES", "EXPIRE", "LAMIX", "ACCOUNT", "PHONE", "NUMBER", "VERIFY",
    "VERIFICATION", "MESSAGE", "TEXT", "SMS", "FROM", "WITH", "THIS", "IS",
    "THE", "FOR", "USE", "DO", "NOT", "SHARE", "SAFI", "TIME", "HOURS",
}


def extract_code(message: str) -> str | None:
    """Extract an alphanumeric OTP/code from free-form SMS text."""
    if not message:
        return None
    text = re.sub(r"[\u00a0\u200b-\u200f]", " ", str(message)).upper()
    candidates: list[tuple[int, str]] = []

    def score(token: str) -> int:
        if token in CODE_NOISE or len(token) < 4 or len(token) > 10:
            return 0
        has_digit = any(c.isdigit() for c in token)
        has_alpha = any(c.isalpha() for c in token)
        if not has_digit:
            return 0
        if len(token) > 8:
            return 0
        s = 10
        if 4 <= len(token) <= 6:
            s += 8
        if has_alpha:
            s += 6  # alphanumeric codes are explicitly supported
        if token.isdigit():
            s += 2
        return s

    for match in CODE_CANDIDATE.finditer(text):
        s = score(match.group(0))
        if s:
            keyword_pos = CODE_KEYWORDS.search(text[max(0, match.start() - 40): match.start() + 10])
            proximity = 15 if keyword_pos else 0
            # Prefer tokens appearing shortly after an OTP keyword
            after_keyword = CODE_KEYWORDS.search(text[max(0, match.start() - 60): match.start()])
            if after_keyword:
                proximity += 12
            candidates.append((s + proximity, match.group(0)))

    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][1]


# ---------------------------------------------------------------------------
# SQLite layer
# ---------------------------------------------------------------------------


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    conn = get_conn()
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'client' CHECK(role IN ('admin','client')),
                status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','suspended')),
                panel_username TEXT,
                panel_link_status TEXT NOT NULL DEFAULT 'none'
                    CHECK(panel_link_status IN ('none','pending','approved','rejected')),
                requested_panel_username TEXT,
                daily_limit INTEGER,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                last_login_at TEXT
            );

            CREATE TABLE IF NOT EXISTS ranges (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                prefix TEXT NOT NULL,
                sub_prefix TEXT,
                name TEXT,
                lamix_range_id TEXT,
                active INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL
            );
            CREATE UNIQUE INDEX IF NOT EXISTS uq_ranges_prefix_sub
                ON ranges(prefix, IFNULL(sub_prefix, ''));

            CREATE TABLE IF NOT EXISTS number_pool (
                number TEXT PRIMARY KEY,
                range_id INTEGER REFERENCES ranges(id) ON DELETE SET NULL,
                prefix TEXT NOT NULL,
                sub_prefix TEXT,
                status TEXT NOT NULL DEFAULT 'unassigned'
                    CHECK(status IN ('unassigned','assigned','inventory')),
                assigned_to INTEGER REFERENCES users(id) ON DELETE SET NULL,
                assigned_at TEXT,
                source TEXT NOT NULL DEFAULT 'lamix',
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_pool_status ON number_pool(status);
            CREATE INDEX IF NOT EXISTS idx_pool_assigned_to ON number_pool(assigned_to);
            CREATE INDEX IF NOT EXISTS idx_pool_range ON number_pool(range_id, status);

            CREATE TABLE IF NOT EXISTS allocations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                number TEXT NOT NULL,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                range_id INTEGER,
                prefix TEXT,
                action TEXT NOT NULL CHECK(action IN ('assign','return','bulk_return','admin_revoke')),
                created_at TEXT NOT NULL,
                note TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_alloc_user_time ON allocations(user_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_alloc_range_time ON allocations(user_id, range_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_alloc_number ON allocations(number);

            CREATE TABLE IF NOT EXISTS inventory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                number TEXT NOT NULL UNIQUE,
                prefix TEXT NOT NULL,
                sub_prefix TEXT,
                note TEXT,
                created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS otps (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                external_id TEXT UNIQUE,
                user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                phone TEXT,
                panel_username TEXT,
                message TEXT NOT NULL,
                code TEXT,
                service TEXT,
                received_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_otp_received_at ON otps(received_at DESC);
            CREATE INDEX IF NOT EXISTS idx_otp_user_received_at ON otps(user_id, received_at DESC);
            CREATE INDEX IF NOT EXISTS idx_otp_phone ON otps(phone);
            """
        )

        defaults = {
            "global_daily_limit": str(DEFAULT_DAILY_LIMIT),
            "jwt_secret": secrets.token_hex(32),
            "apk_latest": "",
            "apk_version": "",
            "apk_notes": "",
            "apk_size": "0",
            "apk_uploaded_at": "",
            "apk_filename": "",
        }
        for k, v in defaults.items():
            conn.execute("INSERT OR IGNORE INTO settings(key, value) VALUES (?, ?)", (k, v))

        # Ensure admin account exists
        row = conn.execute("SELECT id, password_hash, status FROM users WHERE username = ?", (ADMIN_USERNAME,)).fetchone()
        if row is None:
            conn.execute(
                """INSERT INTO users(username, password_hash, role, status, created_at, updated_at)
                   VALUES (?, ?, 'admin', 'approved', ?, ?)""",
                (ADMIN_USERNAME, hash_password(ADMIN_PASSWORD), now_utc(), now_utc()),
            )
        else:
            if "SAFI_ADMIN_PASSWORD" in os.environ and not verify_password(ADMIN_PASSWORD, row["password_hash"]):
                conn.execute("UPDATE users SET password_hash=? WHERE id=?", (hash_password(ADMIN_PASSWORD), row["id"]))
            conn.execute("UPDATE users SET role='admin', status='approved', updated_at=? WHERE id=?", (now_utc(), row["id"]))

        conn.commit()
    finally:
        conn.close()


def get_setting(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(conn: sqlite3.Connection, key: str, value: Any) -> None:
    conn.execute(
        "INSERT INTO settings(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, str(value)),
    )


def jwt_secret() -> str:
    return os.getenv("SAFI_JWT_SECRET") or get_setting(get_conn(), "jwt_secret")


def user_to_dict(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    d = dict(row)
    d.pop("password_hash", None)
    d["panel_link_status"] = d.get("panel_link_status") or "none"
    return d


def otp_to_dict(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    d = dict(row)
    d["phone"] = d.get("phone") or ""
    d["code"] = d.get("code") or ""
    return d


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


def create_token(user: dict[str, Any]) -> str:
    payload = {
        "sub": str(user["id"]),
        "username": user["username"],
        "role": user["role"],
        "iat": int(time.time()),
        "exp": int(time.time()) + JWT_EXPIRE_HOURS * 3600,
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, jwt_secret(), algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(token, jwt_secret(), algorithms=[JWT_ALGORITHM])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session") from exc


def load_user(user_id: int) -> dict[str, Any] | None:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return user_to_dict(row) if row else None
    finally:
        conn.close()


def get_current_user(request: Request) -> dict[str, Any]:
    auth = request.headers.get("Authorization", "")
    if not auth.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Authentication required")
    payload = decode_token(auth.split(" ", 1)[1].strip())
    try:
        uid = int(payload["sub"])
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=401, detail="Invalid session payload") from exc
    user = load_user(uid)
    if not user:
        raise HTTPException(status_code=401, detail="Account not found")
    if user["status"] != "approved":
        raise HTTPException(status_code=403, detail=f"Account is {user['status']}")
    return user


def require_admin(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


def require_client(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    if user["role"] != "client":
        raise HTTPException(status_code=403, detail="Client access required")
    return user


# ---------------------------------------------------------------------------
# SSE Hub (strict owner privacy)
# ---------------------------------------------------------------------------


@dataclass
class SSESubscriber:
    user_id: int
    role: str
    queue: asyncio.Queue = field(default_factory=asyncio.Queue)


class SSEHub:
    def __init__(self) -> None:
        self.subscribers: dict[str, SSESubscriber] = {}

    def add(self, user: dict[str, Any]) -> SSESubscriber:
        sub = SSESubscriber(user_id=user["id"], role=user["role"])
        self.subscribers[sub.queue] = sub  # queue is hashable by identity
        return sub

    def remove(self, sub: SSESubscriber) -> None:
        self.subscribers.pop(sub.queue, None)

    def disconnect_user(self, user_id: int) -> None:
        for sub in list(self.subscribers.values()):
            if sub.user_id == user_id:
                sub.queue.put_nowait(None)
                self.remove(sub)

    def publish(self, otp: dict[str, Any]) -> None:
        owner = otp.get("user_id")
        dead: list[SSESubscriber] = []
        for sub in list(self.subscribers.values()):
            # Strict privacy: clients only receive their own OTPs; admin receives all.
            if sub.role != "admin" and owner != sub.user_id:
                continue
            if owner is None and sub.role != "admin":
                continue
            try:
                sub.queue.put_nowait(otp)
            except asyncio.QueueFull:
                dead.append(sub)
        for sub in dead:
            self.remove(sub)

    async def events(self, sub: SSESubscriber):
        yield "event: connected\ndata: " + json.dumps({"ok": True, "role": sub.role}) + "\n\n"
        try:
            while True:
                try:
                    item = await asyncio.wait_for(sub.queue.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
                    continue
                if item is None:
                    break
                yield "event: otp\ndata: " + json.dumps(item, ensure_ascii=False) + "\n\n"
        finally:
            self.remove(sub)


hub = SSEHub()

# ---------------------------------------------------------------------------
# Lamix API adapter (configurable via .env + demo mode)
# ---------------------------------------------------------------------------


def as_list(payload: Any, *keys: str) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if isinstance(payload, dict):
        for k in keys:
            v = payload.get(k)
            if isinstance(v, list):
                return [x for x in v if isinstance(x, dict)]
            if isinstance(v, dict):
                nested = as_list(v, *keys)
                if nested:
                    return nested
        for v in payload.values():
            if isinstance(v, list):
                return [x for x in v if isinstance(x, dict)]
    return []


def first(item: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for k in keys:
        if k in item and item[k] not in (None, ""):
            return item[k]
    return default


class LamixClient:
    def __init__(self) -> None:
        self.demo = LAMIX_DEMO_MODE
        self.counter = 0
        self._demo_lock = asyncio.Lock()
        # Single upstream throttle shared by fast OTP polls and 60s range/pool sync.
        self._net_lock = asyncio.Lock()
        self._last_call = 0.0

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if LAMIX_API_KEY:
            val = f"{LAMIX_AUTH_PREFIX} {LAMIX_API_KEY}".strip() if LAMIX_AUTH_PREFIX else LAMIX_API_KEY
            headers[LAMIX_AUTH_HEADER] = val
        return headers

    async def _get(self, path: str, *, params: dict[str, Any] | None = None,
                   auth: bool = True, timeout: float = 12.0) -> Any:
        if not LAMIX_BASE_URL:
            return []
        # UnixSMS rejects calls made less than 2s apart across V1 and V2 combined.
        async with self._net_lock:
            wait = UPSTREAM_MIN_GAP - (time.monotonic() - self._last_call) if LAMIX_UNIX_MODE else 0
            if wait > 0:
                await asyncio.sleep(wait)
            url = f"{LAMIX_BASE_URL}/{path.lstrip('/')}"
            headers = self._headers() if auth else {"Accept": "application/json"}
            try:
                async with httpx.AsyncClient(headers=headers, timeout=timeout) as client:
                    resp = await client.get(url, params=params)
                    resp.raise_for_status()
                    return resp.json()
            finally:
                # UnixSMS measures the 2s gap from the end of the previous request.
                self._last_call = time.monotonic()

    async def fetch_ranges(self) -> list[dict[str, Any]]:
        if self.demo:
            return [
                {"id": "R-300", "prefix": "0300", "sub_prefix": "", "name": "Jazz"},
                {"id": "R-301", "prefix": "0301", "sub_prefix": "", "name": "Jazz"},
                {"id": "R-302", "prefix": "0302", "sub_prefix": "11", "name": "Jazz / Zone 11"},
                {"id": "R-302B", "prefix": "0302", "sub_prefix": "22", "name": "Jazz / Zone 22"},
                {"id": "R-303", "prefix": "0303", "sub_prefix": "", "name": "Zong"},
                {"id": "R-334", "prefix": "0334", "sub_prefix": "", "name": "Telenor"},
            ]
        data = await self._get(LAMIX_RANGES_PATH, params={"page_size": 100} if LAMIX_UNIX_MODE else None)
        items = as_list(data, "ranges", "items", "data", "result")
        if LAMIX_UNIX_MODE:
            for item in items:
                item["id"] = str(first(item, "id", "range_id", default="") or "")
                item["name"] = str(first(item, "range_name", "name", "label", default="") or f"Range {item['id']}")
                if not first(item, "prefix", "range_prefix", default=None):
                    item["prefix"] = ""
        return items

    async def fetch_unassigned(self) -> list[dict[str, Any]]:
        if self.demo:
            return []
        if LAMIX_UNIX_MODE:
            items: list[dict[str, Any]] = []
            for page in range(1, 6):
                data = await self._get(LAMIX_UNASSIGNED_PATH, params={"page": page, "page_size": 100})
                batch = as_list(data, "numbers", "unassigned", "items", "data", "result")
                items.extend(batch)
                pagination = (data or {}).get("data", {}).get("pagination", {}) if isinstance(data, dict) else {}
                if len(batch) < 100 or page >= int(pagination.get("total_pages", 1) or 1):
                    break
            # UnixSMS marks agent-owned available numbers as status='assigned' with no assigned_client.
            return [
                x for x in items
                if first(x, "msisdn", "number", "phone", default=None)
                and not first(x, "assigned_client", "client_id", default=None)
                and str(first(x, "status", default="")).lower() not in ("disabled", "inactive", "blocked")
            ]
        data = await self._get(LAMIX_UNASSIGNED_PATH)
        return as_list(data, "numbers", "unassigned", "data", "result")

    async def fetch_otps(self, since: str | None = None) -> list[dict[str, Any]]:
        if self.demo:
            return await self._demo_fetch_otps()
        if not LAMIX_BASE_URL:
            return []
        if LAMIX_UNIX_MODE:
            if not LAMIX_OTPS_TOKEN:
                return []
            data = await self._get(
                LAMIX_OTPS_PATH,
                params={"token": LAMIX_OTPS_TOKEN},
                auth=False,
                timeout=10.0,
            )
            out: list[dict[str, Any]] = []
            for row in as_list(data, "data", "records", "messages", "items", "result"):
                msg = str(first(row, "message", "text", "body", default="") or "")
                if not msg.strip():
                    continue
                dt = str(first(row, "dt", "received_at", "timestamp", "date", default="") or "")
                num = str(first(row, "num", "phone", "number", "msisdn", "to", default="") or "")
                digest = hashlib.sha256(f"{dt}|{num}|{msg}".encode("utf-8")).hexdigest()[:24]
                out.append({
                    "id": f"unix-{digest}",
                    "phone": num,
                    "message": msg,
                    "service": first(row, "cli", "service", "sender", default=None),
                    "received_at": dt,
                })
            return out
        params = {"since": since} if since else {}
        data = await self._get(LAMIX_OTPS_PATH, params=params, timeout=10.0)
        return as_list(data, "messages", "otps", "sms", "data", "result")

    async def _demo_fetch_otps(self) -> list[dict[str, Any]]:
        async with self._demo_lock:
            self.counter += 1
            # Emit a realistic demo OTP every 3 polls (~4.5s) so real-time UI is alive.
            if self.counter % 3 != 0:
                return []
            conn = get_conn()
            try:
                rows = conn.execute(
                    """SELECT np.number, np.assigned_to, u.panel_username
                       FROM number_pool np JOIN users u ON u.id = np.assigned_to
                       WHERE np.status='assigned' AND u.status='approved'
                       ORDER BY np.assigned_at DESC LIMIT 20"""
                ).fetchall()
            finally:
                conn.close()
            if not rows:
                return []
            row = rows[self.counter % len(rows)]
            code = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(6))
            service = secrets.choice(["Google", "WhatsApp", "Bank", "Shop", "Portal", "Mail"])
            msg = f"Your {service} verification code is {code}. Do not share this code. Valid for 10 minutes."
            return [
                {
                    "id": f"demo-{int(time.time() * 1000)}-{self.counter}",
                    "phone": row["number"],
                    "panel_username": row["panel_username"],
                    "message": msg,
                    "received_at": now_utc(),
                    "service": service,
                }
            ]


lamix = LamixClient()

# ---------------------------------------------------------------------------
# OTP ingestion & sync
# ---------------------------------------------------------------------------


def resolve_otp_owner(conn: sqlite3.Connection, phone: str, panel_username: str | None) -> int | None:
    if panel_username:
        row = conn.execute(
            "SELECT id FROM users WHERE panel_username = ? AND status='approved'",
            (clean_username(panel_username),),
        ).fetchone()
        if row:
            return row["id"]
    if not phone:
        return None
    num = canonical_number(phone)
    candidates = [num, phone] if num else [phone]
    for cand in candidates:
        if len(cand) >= 10:
            short = cand[-10:]
            row = conn.execute(
                "SELECT assigned_to FROM number_pool WHERE number IN (?, ?) AND status='assigned'",
                (cand, short),
            ).fetchone()
            if row and row["assigned_to"]:
                return row["assigned_to"]
        else:
            row = conn.execute(
                "SELECT assigned_to FROM number_pool WHERE number = ? AND status='assigned'",
                (cand,),
            ).fetchone()
            if row and row["assigned_to"]:
                return row["assigned_to"]
    # Fallback: last allocation owner for this number
    if len(num) >= 10:
        row = conn.execute(
            "SELECT user_id FROM allocations WHERE number IN (?, ?) ORDER BY created_at DESC LIMIT 1",
            (num, num[-10:]),
        ).fetchone()
        if row:
            return row["user_id"]
    return None


def ingest_otps_batch(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize, dedupe, index and persist OTPs. Returns newly inserted OTPs."""
    if not items:
        return []
    conn = get_conn()
    inserted: list[dict[str, Any]] = []
    try:
        conn.execute("BEGIN IMMEDIATE")
        for item in items:
            message = str(first(item, "message", "text", "body", "sms", "content", default="") or "")
            message = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", message).strip()
            if not message:
                continue
            phone = phone_digits(first(item, "phone", "number", "num", "to", "recipient", "msisdn", "mobile", default=""))
            panel = first(item, "panel_username", "panel", "account", "username", default="")
            received_at = normalize_utc(first(item, "received_at", "timestamp", "dt", "date", "created_at", "time", default=None))
            external = first(item, "id", "external_id", "message_id", "sms_id", default=None)
            if external is None:
                digest = hashlib.sha256(f"{phone}|{message}|{received_at}".encode()).hexdigest()[:32]
                external = f"auto-{digest}"
            else:
                external = str(external)
            code = extract_code(message) or first(item, "code", "otp", "pin", default=None)
            if code:
                code = re.sub(r"[^A-Za-z0-9]", "", str(code)).upper()[:10] or None
            service = first(item, "service", "cli", "app", "sender", "brand", default=None)
            owner = resolve_otp_owner(conn, phone, str(panel) if panel else None)
            cur = conn.execute(
                """INSERT OR IGNORE INTO otps
                   (external_id, user_id, phone, panel_username, message, code, service, received_at, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (external, owner, phone, clean_username(str(panel)) if panel else None,
                 message, code, str(service) if service else None, received_at, now_utc()),
            )
            if cur.rowcount > 0:
                row = conn.execute("SELECT * FROM otps WHERE id = ?", (cur.lastrowid,)).fetchone()
                inserted.append(otp_to_dict(row))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return inserted


async def poll_otps_once() -> int:
    conn = get_conn()
    try:
        since = get_setting(conn, "otp_cursor")
    finally:
        conn.close()
    items = await lamix.fetch_otps(since=since or None)
    inserted = await asyncio.to_thread(ingest_otps_batch, items)
    if inserted:
        latest = max(o["received_at"] for o in inserted)
        conn = get_conn()
        try:
            set_setting(conn, "otp_cursor", latest)
            conn.commit()
        finally:
            conn.close()
        for otp in inserted:
            hub.publish(otp)
    return len(inserted)


async def _fast_otp_poll_loop() -> None:
    """Dedicated 1.5s async poller for live SMS OTPs."""
    while True:
        try:
            await poll_otps_once()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print(f"[SAFI OTP poll] {type(exc).__name__}: {exc}")
        await asyncio.sleep(OTP_POLL_INTERVAL)


async def sync_lamix_once() -> dict[str, int]:
    """Sync active ranges and unassigned numbers from Lamix (60s loop)."""
    try:
        # Sequential: upstream enforces a global minimum gap between all requests.
        ranges_data = await lamix.fetch_ranges()
        numbers_data = await lamix.fetch_unassigned()
    except Exception as exc:
        print(f"[SAFI Lamix sync] {type(exc).__name__}: {exc}")
        return {"ranges": 0, "numbers": 0, "error": str(exc)}

    def _apply() -> dict[str, int]:
        conn = get_conn()
        rc = nc = 0
        ts = now_utc()
        try:
            conn.execute("BEGIN IMMEDIATE")
            # UnixSMS ranges have prefix=null: derive concrete prefixes from the pool numbers.
            derived: list[dict[str, Any]] = []
            if LAMIX_UNIX_MODE:
                by_ext: dict[str, set[str]] = {}
                names: dict[str, str] = {}
                for n in numbers_data:
                    ext = str(first(n, "range_id", default="") or "")
                    num = canonical_number(first(n, "msisdn", "number", "phone", default=""))
                    if ext and len(num) >= 7:
                        by_ext.setdefault(ext, set()).add(num[:3])
                for item in ranges_data:
                    ext = str(first(item, "id", "range_id", default="") or "")
                    name = str(first(item, "range_name", "name", default="") or f"Range {ext}")
                    names[ext] = name
                    for p in sorted(by_ext.get(ext, set())):
                        derived.append({"id": ext, "prefix": p, "sub_prefix": "", "name": f"{name} ({p})"})
            for item in ranges_data + derived:
                prefix = phone_digits(first(item, "prefix", "range_prefix", "range", "code", default=""))
                if not prefix:
                    continue
                sub = phone_digits(first(item, "sub_prefix", "subprefix", "sub", default=""))
                name = str(first(item, "name", "label", "title", default="") or "").strip() or f"+{prefix}"
                ext = str(first(item, "id", "range_id", default="") or "")
                cur = conn.execute(
                    """INSERT INTO ranges(prefix, sub_prefix, name, lamix_range_id, active, updated_at)
                       VALUES (?, ?, ?, ?, 1, ?)
                       ON CONFLICT(prefix, IFNULL(sub_prefix, '')) DO UPDATE SET
                           name=excluded.name, lamix_range_id=excluded.lamix_range_id,
                           active=1, updated_at=excluded.updated_at""",
                    (prefix, sub, name, ext, ts),
                )
                rc += 1
                range_id = cur.lastrowid or conn.execute(
                    "SELECT id FROM ranges WHERE prefix=? AND IFNULL(sub_prefix,'')=?", (prefix, sub)
                ).fetchone()["id"]
                # Link existing pool rows to this range when possible
                if sub:
                    conn.execute(
                        "UPDATE number_pool SET range_id=? WHERE range_id IS NULL AND prefix=? AND sub_prefix=?",
                        (range_id, prefix, sub),
                    )
                else:
                    conn.execute(
                        "UPDATE number_pool SET range_id=? WHERE range_id IS NULL AND prefix=? AND (sub_prefix IS NULL OR sub_prefix='')",
                        (range_id, prefix),
                    )
            for item in numbers_data:
                raw = first(item, "number", "phone", "msisdn", "mobile", default=None)
                num = canonical_number(raw)
                if len(num) < 7:
                    continue
                sub = phone_digits(first(item, "sub_prefix", "subprefix", "sub", default=""))
                r = find_range(conn, num, sub)
                if r is None and LAMIX_UNIX_MODE:
                    ext = str(first(item, "range_id", default="") or "")
                    if ext:
                        r = conn.execute(
                            "SELECT id, prefix, sub_prefix FROM ranges WHERE lamix_range_id=? AND prefix=?",
                            (ext, num[:3]),
                        ).fetchone()
                prefix = r["prefix"] if r else num[:3]
                cur = conn.execute(
                    """INSERT OR IGNORE INTO number_pool
                       (number, range_id, prefix, sub_prefix, status, source, updated_at)
                       VALUES (?, ?, ?, ?, 'unassigned', 'lamix', ?)""",
                    (num, r["id"] if r else None, prefix, (r["sub_prefix"] if r else "") or "", ts),
                )
                nc += cur.rowcount
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return {"ranges": rc, "numbers": nc}

    try:
        return await asyncio.to_thread(_apply)
    except Exception as exc:
        return {"ranges": 0, "numbers": 0, "error": str(exc)}


async def _sync_loop() -> None:
    """Background 60s sync of ranges and unassigned pool."""
    while True:
        await sync_lamix_once()
        await asyncio.sleep(SYNC_INTERVAL)


def seed_demo_data() -> None:
    if not LAMIX_DEMO_MODE:
        return
    conn = get_conn()
    try:
        if conn.execute("SELECT COUNT(*) FROM ranges").fetchone()[0] == 0:
            ts = now_utc()
            ranges = [
                ("300", "", "Jazz"),
                ("301", "", "Jazz"),
                ("302", "11", "Jazz / Zone 11"),
                ("302", "22", "Jazz / Zone 22"),
                ("303", "", "Zong"),
                ("334", "", "Telenor"),
            ]
            range_ids: dict[tuple[str, str], int] = {}
            for prefix, sub, name in ranges:
                cur = conn.execute(
                    "INSERT INTO ranges(prefix, sub_prefix, name, active, updated_at) VALUES (?,?,?,1,?)",
                    (prefix, sub, name, ts),
                )
                range_ids[(prefix, sub)] = cur.lastrowid
            for (prefix, sub), rid in range_ids.items():
                for seq in range(100, 130):
                    num = f"{prefix}{sub}{seq:05d}" if sub else f"{prefix}{seq:07d}"
                    conn.execute(
                        """INSERT OR IGNORE INTO number_pool
                           (number, range_id, prefix, sub_prefix, status, source, updated_at)
                           VALUES (?, ?, ?, ?, 'unassigned', 'lamix', ?)""",
                        (num, rid, prefix, sub, ts),
                    )
            # Demo approved client for immediate testing
            if not conn.execute("SELECT id FROM users WHERE username='demo'").fetchone():
                cur = conn.execute(
                    """INSERT INTO users(username, password_hash, role, status, panel_username,
                       panel_link_status, daily_limit, created_at, updated_at)
                       VALUES ('demo', ?, 'client', 'approved', 'safi_demo', 'approved', 3, ?, ?)""",
                    (hash_password("Demo@12345"), ts, ts),
                )
                demo_id = cur.lastrowid
                for num in ("3000000100", "3000000101", "3010000100"):
                    conn.execute(
                        "UPDATE number_pool SET status='assigned', assigned_to=?, assigned_at=? WHERE number=?",
                        (demo_id, ts, num),
                    )
                    conn.execute(
                        """INSERT INTO allocations(number, user_id, range_id, prefix, action, created_at, note)
                           VALUES (?, ?, (SELECT id FROM ranges WHERE prefix=? AND IFNULL(sub_prefix,'')='' LIMIT 1),
                                   ?, 'assign', ?, 'Demo seed')""",
                        (num, demo_id, num[1:4], num[1:4], ts),
                    )
            # Pending demo client to showcase approval workflow
            if not conn.execute("SELECT id FROM users WHERE username='client'").fetchone():
                conn.execute(
                    """INSERT INTO users(username, password_hash, role, status, created_at, updated_at)
                       VALUES ('client', ?, 'client', 'pending', ?, ?)""",
                    (hash_password("Client@12345"), ts, ts),
                )
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------


class SignupIn(BaseModel):
    username: str = Field(..., min_length=3, max_length=40)
    password: str = Field(..., min_length=6, max_length=128)


class LoginIn(BaseModel):
    username: str
    password: str


class PanelLinkIn(BaseModel):
    panel_username: str = Field(..., min_length=2, max_length=60)


class AssignIn(BaseModel):
    number: str | None = None
    range_id: int | None = None
    prefix: str | None = None
    sub_prefix: str | None = None


class StatusIn(BaseModel):
    status: str


class LimitIn(BaseModel):
    daily_limit: int | None = Field(default=None, ge=1, le=10000)


class ConflictDecisionIn(BaseModel):
    approve: bool


class BulkReturnIn(BaseModel):
    user_id: int | None = None
    range_id: int | None = None
    numbers: list[str] | None = None
    note: str | None = None


class InventoryIn(BaseModel):
    numbers: list[str] | None = None
    prefix: str | None = None
    sub_prefix: str | None = None
    start: int | None = None
    count: int | None = Field(default=None, ge=1, le=5000)
    note: str | None = None


def apk_info(conn: sqlite3.Connection) -> dict[str, Any]:
    return {
        "version": get_setting(conn, "apk_version"),
        "filename": get_setting(conn, "apk_filename"),
        "size": int(get_setting(conn, "apk_size", "0") or "0"),
        "uploaded_at": get_setting(conn, "apk_uploaded_at"),
        "notes": get_setting(conn, "apk_notes"),
        "download_url": "/downloads/" + get_setting(conn, "apk_filename") if get_setting(conn, "apk_filename") else "",
    }


def effective_limit(conn: sqlite3.Connection, user: dict[str, Any]) -> int:
    if user.get("daily_limit") is not None:
        return int(user["daily_limit"])
    return int(get_setting(conn, "global_daily_limit", str(DEFAULT_DAILY_LIMIT)))


def range_usage(conn: sqlite3.Connection, user_id: int) -> dict[str, Any]:
    """Rolling 24h count of numbers currently held by this user, grouped by range.
    Returning a number frees its quota immediately; history remains in allocations."""
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    rows = conn.execute(
        """SELECT range_id, COUNT(*) AS used
           FROM number_pool
           WHERE assigned_to=? AND status='assigned' AND assigned_at >= ?
           GROUP BY range_id""",
        (user_id, cutoff),
    ).fetchall()
    return {(r["range_id"] or 0): r["used"] for r in rows}


# ---------------------------------------------------------------------------
# FastAPI app & lifespan
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_demo_data()
    otp_task = asyncio.create_task(_fast_otp_poll_loop(), name="safi-fast-otp-poll")
    sync_task = asyncio.create_task(_sync_loop(), name="safi-lamix-sync")
    try:
        yield
    finally:
        otp_task.cancel()
        sync_task.cancel()
        for t in (otp_task, sync_task):
            try:
                await t
            except asyncio.CancelledError:
                pass


app = FastAPI(title="SAFI Business Manager", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials="*" not in CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# ---------------------------------------------------------------------------
# Public / PWA routes
# ---------------------------------------------------------------------------


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/manifest.json", include_in_schema=False)
async def manifest():
    return FileResponse(STATIC_DIR / "manifest.json", media_type="application/manifest+json")


@app.get("/sw.js", include_in_schema=False)
async def service_worker():
    return FileResponse(STATIC_DIR / "sw.js", media_type="application/javascript")


@app.get("/icon.svg", include_in_schema=False)
async def icon():
    return FileResponse(STATIC_DIR / "icon.svg", media_type="image/svg+xml")


@app.get("/api/health")
async def health():
    def _db():
        conn = get_conn()
        try:
            return {"db": "ok", "users": conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]}
        finally:
            conn.close()

    data = await asyncio.to_thread(_db)
    return {
        "status": "ok",
        "time": now_utc(),
        "lamix_mode": "demo" if LAMIX_DEMO_MODE else "live",
        "otp_poll_interval": OTP_POLL_INTERVAL,
        "sync_interval": SYNC_INTERVAL,
        **data,
    }


# ---------------------------------------------------------------------------
# Auth endpoints
# ---------------------------------------------------------------------------


@app.post("/api/auth/signup")
async def signup(body: SignupIn):
    username = clean_username(body.username)
    if len(username) < 3:
        raise HTTPException(400, "Username must be at least 3 letters/numbers")

    def _create():
        conn = get_conn()
        try:
            if conn.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone():
                raise HTTPException(409, "Username already taken")
            ts = now_utc()
            cur = conn.execute(
                """INSERT INTO users(username, password_hash, role, status, created_at, updated_at)
                   VALUES (?, ?, 'client', 'pending', ?, ?)""",
                (username, hash_password(body.password), ts, ts),
            )
            conn.commit()
            return user_to_dict(conn.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone())
        finally:
            conn.close()

    user = await asyncio.to_thread(_create)
    return {"message": "Account created. Waiting for admin approval.", "user": user}


@app.post("/api/auth/login")
async def login(body: LoginIn):
    username = clean_username(body.username)

    def _fetch():
        conn = get_conn()
        try:
            row = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    row = await asyncio.to_thread(_fetch)
    if not row or not verify_password(body.password, row["password_hash"]):
        raise HTTPException(401, "Invalid username or password")
    if row["status"] == "pending":
        raise HTTPException(403, "Account pending admin approval")
    if row["status"] == "suspended":
        raise HTTPException(403, "Account suspended by admin")

    def _touch():
        conn = get_conn()
        try:
            conn.execute("UPDATE users SET last_login_at=? WHERE id=?", (now_utc(), row["id"]))
            conn.commit()
        finally:
            conn.close()

    await asyncio.to_thread(_touch)
    user = user_to_dict(row)
    user["last_login_at"] = now_utc()
    return {"access_token": create_token(user), "token_type": "bearer", "user": user}


@app.get("/api/auth/me")
async def me(user: dict[str, Any] = Depends(get_current_user)):
    def _extra():
        conn = get_conn()
        try:
            return {
                "daily_limit_quota": effective_limit(conn, user),
                "apk": apk_info(conn),
                "lamix_mode": "demo" if LAMIX_DEMO_MODE else "live",
            }
        finally:
            conn.close()

    return {"user": user, **await asyncio.to_thread(_extra)}


@app.get("/api/apk/latest")
async def latest_apk():
    def _get():
        conn = get_conn()
        try:
            return apk_info(conn)
        finally:
            conn.close()

    return await asyncio.to_thread(_get)


# ---------------------------------------------------------------------------
# Admin endpoints
# ---------------------------------------------------------------------------


@app.get("/api/admin/dashboard")
async def admin_dashboard(admin: dict[str, Any] = Depends(require_admin)):
    def _stats():
        conn = get_conn()
        try:
            today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            counts = {
                "pending_clients": conn.execute("SELECT COUNT(*) FROM users WHERE role='client' AND status='pending'").fetchone()[0],
                "approved_clients": conn.execute("SELECT COUNT(*) FROM users WHERE role='client' AND status='approved'").fetchone()[0],
                "suspended_clients": conn.execute("SELECT COUNT(*) FROM users WHERE role='client' AND status='suspended'").fetchone()[0],
                "active_ranges": conn.execute("SELECT COUNT(*) FROM ranges WHERE active=1").fetchone()[0],
                "unassigned_numbers": conn.execute("SELECT COUNT(*) FROM number_pool WHERE status='unassigned'").fetchone()[0],
                "assigned_numbers": conn.execute("SELECT COUNT(*) FROM number_pool WHERE status='assigned'").fetchone()[0],
                "inventory_numbers": conn.execute("SELECT COUNT(*) FROM inventory").fetchone()[0],
                "total_otps": conn.execute("SELECT COUNT(*) FROM otps").fetchone()[0],
                "today_otps": conn.execute("SELECT COUNT(*) FROM otps WHERE received_at >= ?", (today,)).fetchone()[0],
                "panel_conflicts": conn.execute("SELECT COUNT(*) FROM users WHERE panel_link_status='pending'").fetchone()[0],
            }
            recent_otps = [otp_to_dict(r) for r in conn.execute(
                """SELECT o.*, u.username FROM otps o LEFT JOIN users u ON u.id=o.user_id
                   ORDER BY o.received_at DESC LIMIT 8"""
            ).fetchall()]
            pending = [user_to_dict(r) for r in conn.execute(
                "SELECT * FROM users WHERE role='client' AND status='pending' ORDER BY created_at DESC LIMIT 5"
            ).fetchall()]
            conflicts = [user_to_dict(r) for r in conn.execute(
                "SELECT * FROM users WHERE panel_link_status='pending' ORDER BY updated_at DESC LIMIT 5"
            ).fetchall()]
            return {
                "stats": counts,
                "recent_otps": recent_otps,
                "pending_clients": pending,
                "panel_conflicts": conflicts,
                "apk": apk_info(conn),
                "global_daily_limit": int(get_setting(conn, "global_daily_limit", str(DEFAULT_DAILY_LIMIT))),
                "lamix": {
                    "mode": "demo" if LAMIX_DEMO_MODE else "live",
                    "provider": "demo" if LAMIX_DEMO_MODE else ("unixsms" if LAMIX_UNIX_MODE else "lamix"),
                    "base_url": LAMIX_BASE_URL or "(demo simulator)",
                    "otp_poll_interval": OTP_POLL_INTERVAL,
                    "sync_interval": SYNC_INTERVAL,
                },
            }
        finally:
            conn.close()

    return await asyncio.to_thread(_stats)


@app.get("/api/admin/users")
async def admin_users(
    status_filter: str | None = Query(default=None, alias="status"),
    q: str | None = None,
    admin: dict[str, Any] = Depends(require_admin),
):
    def _list():
        conn = get_conn()
        try:
            sql = "SELECT * FROM users WHERE role='client'"
            args: list[Any] = []
            if status_filter in ("pending", "approved", "suspended"):
                sql += " AND status=?"
                args.append(status_filter)
            if q:
                sql += " AND (username LIKE ? OR IFNULL(panel_username,'') LIKE ? OR IFNULL(requested_panel_username,'') LIKE ?)"
                like = f"%{q.strip()}%"
                args.extend([like, like, like])
            sql += " ORDER BY CASE status WHEN 'pending' THEN 0 WHEN 'approved' THEN 1 ELSE 2 END, created_at DESC"
            rows = conn.execute(sql, args).fetchall()
            out = []
            for r in rows:
                d = user_to_dict(r)
                d["assigned_count"] = conn.execute(
                    "SELECT COUNT(*) FROM number_pool WHERE assigned_to=? AND status='assigned'", (d["id"],)
                ).fetchone()[0]
                d["used_24h"] = sum(range_usage(conn, d["id"]).values())
                out.append(d)
            return {"users": out, "global_daily_limit": int(get_setting(conn, "global_daily_limit", str(DEFAULT_DAILY_LIMIT)))}
        finally:
            conn.close()

    return await asyncio.to_thread(_list)


@app.post("/api/admin/users/{user_id}/status")
async def admin_set_user_status(user_id: int, body: StatusIn, admin: dict[str, Any] = Depends(require_admin)):
    if body.status not in ("pending", "approved", "suspended"):
        raise HTTPException(400, "Invalid status")

    def _update():
        conn = get_conn()
        try:
            row = conn.execute("SELECT * FROM users WHERE id=? AND role='client'", (user_id,)).fetchone()
            if not row:
                raise HTTPException(404, "Client not found")
            conn.execute("UPDATE users SET status=?, updated_at=? WHERE id=?", (body.status, now_utc(), user_id))
            conn.commit()
            return user_to_dict(conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone())
        finally:
            conn.close()

    user = await asyncio.to_thread(_update)
    if body.status != "approved":
        hub.disconnect_user(user_id)
    return {"user": user}


@app.post("/api/admin/users/{user_id}/limit")
async def admin_set_user_limit(user_id: int, body: LimitIn, admin: dict[str, Any] = Depends(require_admin)):
    def _update():
        conn = get_conn()
        try:
            if not conn.execute("SELECT id FROM users WHERE id=? AND role='client'", (user_id,)).fetchone():
                raise HTTPException(404, "Client not found")
            conn.execute("UPDATE users SET daily_limit=?, updated_at=? WHERE id=?", (body.daily_limit, now_utc(), user_id))
            conn.commit()
            return user_to_dict(conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone())
        finally:
            conn.close()

    return {"user": await asyncio.to_thread(_update)}


@app.get("/api/admin/panel-conflicts")
async def admin_panel_conflicts(admin: dict[str, Any] = Depends(require_admin)):
    def _list():
        conn = get_conn()
        try:
            return {"conflicts": [user_to_dict(r) for r in conn.execute(
                "SELECT * FROM users WHERE panel_link_status='pending' ORDER BY updated_at DESC"
            ).fetchall()]}
        finally:
            conn.close()

    return await asyncio.to_thread(_list)


@app.post("/api/admin/panel-conflicts/{user_id}/decide")
async def admin_decide_conflict(user_id: int, body: ConflictDecisionIn, admin: dict[str, Any] = Depends(require_admin)):
    def _decide():
        conn = get_conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            req = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
            if not req:
                raise HTTPException(404, "Request not found")
            requested = clean_username(req["requested_panel_username"] or "")
            holder = conn.execute("SELECT * FROM users WHERE panel_username=? AND id!=?", (requested, user_id)).fetchone()
            if body.approve:
                if holder:
                    conn.execute(
                        "UPDATE users SET panel_username=NULL, panel_link_status='none', updated_at=? WHERE id=?",
                        (now_utc(), holder["id"]),
                    )
                conn.execute(
                    """UPDATE users SET panel_username=?, panel_link_status='approved',
                       requested_panel_username=NULL, updated_at=? WHERE id=?""",
                    (requested, now_utc(), user_id),
                )
            else:
                conn.execute(
                    """UPDATE users SET panel_link_status='rejected',
                       requested_panel_username=NULL, updated_at=? WHERE id=?""",
                    (now_utc(), user_id),
                )
            conn.commit()
            return {"approved": body.approve, "previous_holder": holder["username"] if holder else None}
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    return await asyncio.to_thread(_decide)


@app.get("/api/admin/ranges")
async def admin_ranges(admin: dict[str, Any] = Depends(require_admin)):
    def _list():
        conn = get_conn()
        try:
            rows = conn.execute(
                """SELECT r.*,
                   (SELECT COUNT(*) FROM number_pool np WHERE np.range_id=r.id AND np.status='unassigned') AS available,
                   (SELECT COUNT(*) FROM number_pool np WHERE np.range_id=r.id AND np.status='assigned') AS assigned
                   FROM ranges r ORDER BY r.prefix, IFNULL(r.sub_prefix,'')"""
            ).fetchall()
            return {"ranges": [dict(r) for r in rows]}
        finally:
            conn.close()

    return await asyncio.to_thread(_list)


@app.get("/api/admin/numbers")
async def admin_numbers(
    q: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=200, ge=1, le=1000),
    admin: dict[str, Any] = Depends(require_admin),
):
    def _list():
        conn = get_conn()
        try:
            sql = """SELECT np.*, u.username AS assigned_username
                     FROM number_pool np LEFT JOIN users u ON u.id=np.assigned_to WHERE 1=1"""
            args: list[Any] = []
            if q:
                sql += " AND (np.number LIKE ? OR IFNULL(u.username,'') LIKE ?)"
                args.extend([f"%{q.strip()}%", f"%{q.strip()}%"])
            if status_filter in ("unassigned", "assigned", "inventory"):
                sql += " AND np.status=?"
                args.append(status_filter)
            sql += " ORDER BY np.updated_at DESC LIMIT ?"
            args.append(limit)
            return {"numbers": [dict(r) for r in conn.execute(sql, args).fetchall()]}
        finally:
            conn.close()

    return await asyncio.to_thread(_list)


@app.post("/api/admin/numbers/bulk-return")
async def admin_bulk_return(body: BulkReturnIn, admin: dict[str, Any] = Depends(require_admin)):
    def _return():
        conn = get_conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            selected: list[sqlite3.Row] = []
            if body.numbers:
                nums = [canonical_number(n) for n in body.numbers if canonical_number(n)]
                if nums:
                    placeholders = ",".join("?" for _ in nums)
                    selected = conn.execute(
                        f"SELECT * FROM number_pool WHERE number IN ({placeholders}) AND status='assigned'", nums
                    ).fetchall()
            else:
                sql = "SELECT * FROM number_pool WHERE status='assigned'"
                args: list[Any] = []
                if body.user_id:
                    sql += " AND assigned_to=?"
                    args.append(body.user_id)
                if body.range_id:
                    sql += " AND range_id=?"
                    args.append(body.range_id)
                if not body.user_id and not body.range_id:
                    raise HTTPException(400, "Specify user_id, range_id or numbers for bulk return")
                selected = conn.execute(sql, args).fetchall()
            ts = now_utc()
            affected_users: set[int] = set()
            for row in selected:
                conn.execute(
                    "UPDATE number_pool SET status='unassigned', assigned_to=NULL, assigned_at=NULL, updated_at=? WHERE number=?",
                    (ts, row["number"]),
                )
                if row["assigned_to"]:
                    conn.execute(
                        """INSERT INTO allocations(number, user_id, range_id, prefix, action, created_at, note)
                           VALUES (?, ?, ?, ?, 'admin_revoke', ?, ?)""",
                        (row["number"], row["assigned_to"], row["range_id"], row["prefix"], ts,
                         body.note or "Admin bulk return"),
                    )
                    affected_users.add(row["assigned_to"])
            conn.commit()
            return {"returned": len(selected), "numbers": [r["number"] for r in selected], "affected_users": list(affected_users)}
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    result = await asyncio.to_thread(_return)
    for uid in result.pop("affected_users", []):
        hub.disconnect_user(uid)
    if result["returned"]:
        await asyncio.to_thread(sync_lamix_state_after_return, result["numbers"])
    return result


def sync_lamix_state_after_return(numbers: list[str]) -> None:
    """Best-effort notify Lamix that numbers were released (configurable endpoint)."""
    # Intentionally a no-op placeholder for installations where Lamix pulls state.
    return None


@app.get("/api/admin/inventory")
async def admin_inventory(admin: dict[str, Any] = Depends(require_admin)):
    def _list():
        conn = get_conn()
        try:
            summary = [dict(r) for r in conn.execute(
                """SELECT prefix, IFNULL(sub_prefix,'') AS sub_prefix, COUNT(*) AS total, MAX(created_at) AS last_added
                   FROM inventory GROUP BY prefix, IFNULL(sub_prefix,'') ORDER BY total DESC"""
            ).fetchall()]
            recent = [dict(r) for r in conn.execute(
                """SELECT i.*, u.username AS created_username FROM inventory i
                   LEFT JOIN users u ON u.id=i.created_by ORDER BY i.id DESC LIMIT 50"""
            ).fetchall()]
            return {"summary": summary, "recent": recent, "total": conn.execute("SELECT COUNT(*) FROM inventory").fetchone()[0]}
        finally:
            conn.close()

    return await asyncio.to_thread(_list)


@app.post("/api/admin/inventory")
async def admin_add_inventory(body: InventoryIn, admin: dict[str, Any] = Depends(require_admin)):
    def _add():
        nums: list[str] = []
        if body.numbers:
            for raw in body.numbers:
                for part in re.split(r"[\s,;]+", str(raw)):
                    n = canonical_number(part)
                    if len(n) >= 7:
                        nums.append(n)
        elif body.prefix and body.count:
            prefix = phone_digits(body.prefix)
            sub = phone_digits(body.sub_prefix or "")
            start = body.start if body.start is not None else 0
            width = max(4, 10 - len(prefix) - len(sub))
            for i in range(body.count):
                seq = start + i
                candidate = f"{prefix}{sub}{seq:0{width}d}"[:10]
                nums.append(candidate)
        if not nums:
            raise HTTPException(400, "Provide numbers list or prefix + count")

        conn = get_conn()
        added: list[str] = []
        skipped = 0
        ts = now_utc()
        try:
            conn.execute("BEGIN IMMEDIATE")
            for num in dict.fromkeys(nums):
                sub = phone_digits(body.sub_prefix)
                r = find_range(conn, num, sub)
                if not r:
                    prefix = num[:3]
                    cur = conn.execute(
                        "INSERT INTO ranges(prefix, sub_prefix, name, active, updated_at) VALUES (?,?,?,1,?)",
                        (prefix, sub, f"Prefix {prefix}" + (f" / {sub}" if sub else ""), ts),
                    )
                    rid, rprefix, rsub = cur.lastrowid, prefix, sub
                else:
                    rid, rprefix, rsub = r["id"], r["prefix"], r["sub_prefix"] or ""
                cur = conn.execute(
                    """INSERT OR IGNORE INTO number_pool
                       (number, range_id, prefix, sub_prefix, status, source, updated_at)
                       VALUES (?, ?, ?, ?, 'unassigned', 'inventory', ?)""",
                    (num, rid, rprefix, rsub, ts),
                )
                if cur.rowcount:
                    conn.execute(
                        """INSERT OR IGNORE INTO inventory(number, prefix, sub_prefix, note, created_by, created_at)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        (num, rprefix, rsub, body.note, admin["id"], ts),
                    )
                    added.append(num)
                else:
                    skipped += 1
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return {"added": len(added), "skipped": skipped, "numbers": added[:50]}

    return await asyncio.to_thread(_add)


@app.post("/api/admin/settings")
async def admin_update_settings(body: dict[str, Any], admin: dict[str, Any] = Depends(require_admin)):
    allowed = {"global_daily_limit"}
    def _update():
        conn = get_conn()
        try:
            for k, v in body.items():
                if k in allowed:
                    val = int(v)
                    if val < 1 or val > 10000:
                        raise HTTPException(400, "Limit must be between 1 and 10000")
                    set_setting(conn, k, val)
            conn.commit()
            return {"global_daily_limit": int(get_setting(conn, "global_daily_limit", str(DEFAULT_DAILY_LIMIT)))}
        finally:
            conn.close()

    return await asyncio.to_thread(_update)


@app.post("/api/admin/sync")
async def admin_trigger_sync(admin: dict[str, Any] = Depends(require_admin)):
    ranges_res, otp_res = await asyncio.gather(sync_lamix_once(), poll_otps_once())
    return {"sync": ranges_res, "new_otps": otp_res}


@app.get("/api/admin/otps")
async def admin_otps(
    limit: int = Query(default=100, ge=1, le=500),
    user_id: int | None = None,
    q: str | None = None,
    admin: dict[str, Any] = Depends(require_admin),
):
    def _list():
        conn = get_conn()
        try:
            sql = """SELECT o.*, u.username FROM otps o LEFT JOIN users u ON u.id=o.user_id WHERE 1=1"""
            args: list[Any] = []
            if user_id:
                sql += " AND o.user_id=?"
                args.append(user_id)
            if q:
                sql += " AND (o.message LIKE ? OR IFNULL(o.code,'') LIKE ? OR IFNULL(o.phone,'') LIKE ? OR IFNULL(u.username,'') LIKE ?)"
                like = f"%{q.strip()}%"
                args.extend([like] * 4)
            sql += " ORDER BY o.received_at DESC LIMIT ?"
            args.append(limit)
            return {"otps": [otp_to_dict(r) for r in conn.execute(sql, args).fetchall()]}
        finally:
            conn.close()

    return await asyncio.to_thread(_list)


@app.post("/api/admin/upload-apk")
async def admin_upload_apk(
    file: UploadFile = File(...),
    version: str = Form(default=""),
    notes: str = Form(default=""),
    admin: dict[str, Any] = Depends(require_admin),
):
    filename = Path(file.filename or "").name
    if not filename.lower().endswith(".apk"):
        raise HTTPException(400, "Only .apk files are allowed")
    base = re.sub(r"[^A-Za-z0-9._-]", "-", filename)
    ver_tag = re.sub(r"[^A-Za-z0-9._-]", "", version.strip())
    final_name = f"safi-{ver_tag}-{int(time.time())}-{base}" if ver_tag else f"safi-{int(time.time())}-{base}"
    final_path = UPLOAD_DIR / final_name
    temp_path = UPLOAD_DIR / (final_name + ".part")
    size = 0
    sha = hashlib.sha256()
    try:
        with temp_path.open("wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_APK_BYTES:
                    raise HTTPException(413, f"APK exceeds {MAX_APK_BYTES // (1024 * 1024)} MB limit")
                sha.update(chunk)
                out.write(chunk)
        temp_path.replace(final_path)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

    def _publish():
        conn = get_conn()
        try:
            set_setting(conn, "apk_latest", final_name)
            set_setting(conn, "apk_version", ver_tag or Path(final_name).stem)
            set_setting(conn, "apk_notes", notes.strip())
            set_setting(conn, "apk_size", size)
            set_setting(conn, "apk_uploaded_at", now_utc())
            set_setting(conn, "apk_filename", final_name)
            set_setting(conn, "apk_sha256", sha.hexdigest())
            conn.commit()
            return apk_info(conn)
        finally:
            conn.close()

    return {"message": "APK published successfully", "apk": await asyncio.to_thread(_publish)}


@app.get("/downloads/", response_class=HTMLResponse, include_in_schema=False)
@app.get("/downloads", response_class=HTMLResponse, include_in_schema=False)
async def downloads_page():
    files = sorted(
        [p for p in UPLOAD_DIR.glob("*.apk") if p.is_file()],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    def _meta():
        conn = get_conn()
        try:
            return {
                "version": get_setting(conn, "apk_version"),
                "notes": get_setting(conn, "apk_notes"),
                "filename": get_setting(conn, "apk_filename"),
            }
        finally:
            conn.close()
    meta = await asyncio.to_thread(_meta)
    items = []
    for p in files:
        stat = p.stat()
        items.append({
            "name": p.name,
            "size": stat.st_size,
            "date": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "latest": p.name == meta["filename"],
            "url": "/downloads/" + p.name,
        })

    rows = "".join(
        f"""<div class="card {'latest' if it['latest'] else ''}">
              <div><div class="title">{it['name']} {'<span class="badge">LATEST</span>' if it['latest'] else ''}</div>
              <div class="meta">{it['size'] / (1024*1024):.2f} MB &middot; {it['date']}</div></div>
              <a class="btn" href="{it['url']}" download>Install APK</a>
            </div>"""
        for it in items
    ) or '<div class="empty">No APK published yet. Admin can upload one from Settings.</div>'
    notes = f"<p class='notes'>{meta['notes']}</p>" if meta["notes"] else ""
    return HTMLResponse(f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>SAFI APK Downloads</title>
<style>body{{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#0b1020;color:#e8edff;margin:0;padding:24px;max-width:720px;margin:auto}}
h1{{font-size:24px;margin:0 0 4px}}p.sub{{color:#93a0c4;margin:0 0 24px}}
.card{{background:#141c31;border:1px solid #263354;border-radius:16px;padding:16px;margin:12px 0;display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap}}
.card.latest{{border-color:#6d7cff;box-shadow:0 0 0 1px #6d7cff33}}
.title{{font-weight:600;word-break:break-all}}.meta{{color:#93a0c4;font-size:13px;margin-top:4px}}
.badge{{background:#6d7cff;color:#fff;padding:2px 8px;border-radius:99px;font-size:11px;margin-left:6px}}
.btn{{background:#6d7cff;color:#fff;text-decoration:none;padding:10px 16px;border-radius:10px;font-weight:600}}
.notes{{background:#141c31;border-radius:12px;padding:12px;color:#c7d2f0}}.empty{{color:#93a0c4;padding:24px;text-align:center}}
</style></head><body><h1>SAFI Business Manager</h1><p class="sub">Android APK Downloads &middot; Version {meta['version'] or '—'}</p>
{notes}{rows}</body></html>""")


@app.get("/downloads/{filename}", include_in_schema=False)
async def download_apk(filename: str):
    safe = Path(filename).name
    path = (UPLOAD_DIR / safe).resolve()
    if not path.is_file() or UPLOAD_DIR not in path.parents or path.suffix.lower() != ".apk":
        raise HTTPException(404, "APK not found")
    return FileResponse(
        path,
        media_type="application/vnd.android.package-archive",
        filename=safe,
    )


# ---------------------------------------------------------------------------
# Client endpoints
# ---------------------------------------------------------------------------


@app.get("/api/client/overview")
async def client_overview(client: dict[str, Any] = Depends(require_client)):
    def _view():
        conn = get_conn()
        try:
            limit = effective_limit(conn, client)
            usage = range_usage(conn, client["id"])
            ranges = conn.execute(
                """SELECT r.*,
                   (SELECT COUNT(*) FROM number_pool np WHERE np.range_id=r.id AND np.status='unassigned') AS available
                   FROM ranges r WHERE r.active=1 ORDER BY r.prefix, IFNULL(r.sub_prefix,'')"""
            ).fetchall()
            my_numbers = [dict(r) for r in conn.execute(
                """SELECT np.*, r.name AS range_name FROM number_pool np
                   LEFT JOIN ranges r ON r.id=np.range_id
                   WHERE np.assigned_to=? AND np.status='assigned' ORDER BY np.assigned_at DESC""",
                (client["id"],),
            ).fetchall()]
            active_ranges = []
            for r in ranges:
                used = usage.get(r["id"], 0)
                active_ranges.append({**dict(r), "used_24h": used, "limit": limit, "remaining_24h": max(0, limit - used)})
            return {
                "ranges": active_ranges,
                "my_numbers": my_numbers,
                "daily_limit_quota": limit,
                "used_24h": sum(usage.values()),
                "remaining_24h": max(0, limit - sum(usage.values())),
                "otp_count": conn.execute("SELECT COUNT(*) FROM otps WHERE user_id=?", (client["id"],)).fetchone()[0],
                "apk": apk_info(conn),
                "lamix_mode": "demo" if LAMIX_DEMO_MODE else "live",
            }
        finally:
            conn.close()

    return await asyncio.to_thread(_view)


@app.post("/api/client/panel-link")
async def client_panel_link(body: PanelLinkIn, client: dict[str, Any] = Depends(require_client)):
    requested = clean_username(body.panel_username)
    if len(requested) < 2:
        raise HTTPException(400, "Invalid panel username")

    def _link():
        conn = get_conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            holder = conn.execute("SELECT id, username FROM users WHERE panel_username=? AND id!=?", (requested, client["id"])).fetchone()
            if holder:
                conn.execute(
                    """UPDATE users SET requested_panel_username=?, panel_link_status='pending', updated_at=? WHERE id=?""",
                    (requested, now_utc(), client["id"]),
                )
                conn.commit()
                return {"status": "pending", "message": "Link conflict sent to admin for approval", "conflicts_with": holder["username"]}
            conn.execute(
                """UPDATE users SET panel_username=?, requested_panel_username=NULL,
                   panel_link_status='approved', updated_at=? WHERE id=?""",
                (requested, now_utc(), client["id"]),
            )
            conn.commit()
            return {"status": "approved", "message": "Panel username linked", "panel_username": requested}
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    return await asyncio.to_thread(_link)


@app.delete("/api/client/panel-link")
async def client_panel_unlink(client: dict[str, Any] = Depends(require_client)):
    def _unlink():
        conn = get_conn()
        try:
            conn.execute(
                """UPDATE users SET panel_username=NULL, requested_panel_username=NULL,
                   panel_link_status='none', updated_at=? WHERE id=?""",
                (now_utc(), client["id"]),
            )
            conn.commit()
            return {"message": "Panel username unlinked"}
        finally:
            conn.close()

    return await asyncio.to_thread(_unlink)


@app.post("/api/client/numbers/assign")
async def client_assign_number(body: AssignIn, client: dict[str, Any] = Depends(require_client)):
    """Atomic assignment with rolling 24h per-range limits."""
    def _assign():
        conn = get_conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            ts = now_utc()
            cutoff = (datetime.now(timezone.utc) - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
            limit = effective_limit(conn, client)
            usage = range_usage(conn, client["id"])
            total_used = sum(usage.values())

            if body.number:
                num = canonical_number(body.number)
                if len(num) < 7:
                    raise HTTPException(400, "Invalid number")
                row = conn.execute("SELECT * FROM number_pool WHERE number=?", (num,)).fetchone()
                if not row:
                    raise HTTPException(404, "Number not found in pool")
                if row["status"] != "unassigned":
                    raise HTTPException(409, "Number is already assigned")
                rid = row["range_id"]
                used = usage.get(rid, 0)
                if used >= limit or total_used >= limit:
                    raise HTTPException(429, f"24-hour limit reached ({limit} numbers per range)")
            else:
                sql = "SELECT * FROM number_pool WHERE status='unassigned'"
                args: list[Any] = []
                if body.range_id:
                    sql += " AND range_id=?"
                    args.append(body.range_id)
                if body.prefix:
                    sql += " AND prefix=?"
                    args.append(phone_digits(body.prefix))
                if body.sub_prefix is not None:
                    sql += " AND IFNULL(sub_prefix,'')=?"
                    args.append(phone_digits(body.sub_prefix))
                sql += " ORDER BY updated_at ASC LIMIT 1"
                row = conn.execute(sql, args).fetchone()
                if not row:
                    raise HTTPException(404, "No available number matching selection")
                rid = row["range_id"]
                used = usage.get(rid, 0)
                if used >= limit or total_used >= limit:
                    raise HTTPException(429, f"24-hour limit reached ({limit} numbers per range)")
                num = row["number"]

            cur = conn.execute(
                """UPDATE number_pool SET status='assigned', assigned_to=?, assigned_at=?, updated_at=?
                   WHERE number=? AND status='unassigned'""",
                (client["id"], ts, ts, num),
            )
            if cur.rowcount != 1:
                raise HTTPException(409, "Number was just taken, please retry")
            conn.execute(
                """INSERT INTO allocations(number, user_id, range_id, prefix, action, created_at)
                   VALUES (?, ?, ?, ?, 'assign', ?)""",
                (num, client["id"], rid, row["prefix"], ts),
            )
            conn.commit()
            return {
                "number": num,
                "range_id": rid,
                "prefix": row["prefix"],
                "sub_prefix": row["sub_prefix"],
                "assigned_at": ts,
                "used_24h": used + 1,
                "limit": limit,
            }
        except sqlite3.IntegrityError as exc:
            conn.rollback()
            raise HTTPException(409, "Assignment conflict, please retry") from exc
        except HTTPException:
            conn.rollback()
            raise
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    return await asyncio.to_thread(_assign)


@app.post("/api/client/numbers/{number}/return")
async def client_return_number(number: str, client: dict[str, Any] = Depends(require_client)):
    num = canonical_number(number)

    def _return():
        conn = get_conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM number_pool WHERE number=?", (num,)).fetchone()
            if not row:
                raise HTTPException(404, "Number not found")
            if row["status"] != "assigned" or row["assigned_to"] != client["id"]:
                raise HTTPException(403, "Number is not assigned to you")
            ts = now_utc()
            conn.execute(
                "UPDATE number_pool SET status='unassigned', assigned_to=NULL, assigned_at=NULL, updated_at=? WHERE number=?",
                (ts, num),
            )
            conn.execute(
                """INSERT INTO allocations(number, user_id, range_id, prefix, action, created_at)
                   VALUES (?, ?, ?, ?, 'return', ?)""",
                (num, client["id"], row["range_id"], row["prefix"], ts),
            )
            conn.commit()
            return {"message": "Number returned", "number": num}
        except HTTPException:
            conn.rollback()
            raise
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    return await asyncio.to_thread(_return)


@app.get("/api/client/history")
async def client_history(limit: int = Query(default=100, ge=1, le=500), client: dict[str, Any] = Depends(require_client)):
    def _list():
        conn = get_conn()
        try:
            rows = conn.execute(
                """SELECT a.*, r.name AS range_name FROM allocations a
                   LEFT JOIN ranges r ON r.id=a.range_id
                   WHERE a.user_id=? ORDER BY a.created_at DESC LIMIT ?""",
                (client["id"], limit),
            ).fetchall()
            return {"history": [dict(r) for r in rows]}
        finally:
            conn.close()

    return await asyncio.to_thread(_list)


@app.get("/api/client/otps")
async def client_otps(
    limit: int = Query(default=100, ge=1, le=500),
    q: str | None = None,
    client: dict[str, Any] = Depends(require_client),
):
    """Strict privacy: always filtered by the authenticated client's user_id."""
    def _list():
        conn = get_conn()
        try:
            sql = "SELECT * FROM otps WHERE user_id=?"
            args: list[Any] = [client["id"]]
            if q:
                sql += " AND (message LIKE ? OR IFNULL(code,'') LIKE ? OR IFNULL(phone,'') LIKE ?)"
                like = f"%{q.strip()}%"
                args.extend([like] * 3)
            sql += " ORDER BY received_at DESC LIMIT ?"
            args.append(limit)
            return {"otps": [otp_to_dict(r) for r in conn.execute(sql, args).fetchall()]}
        finally:
            conn.close()

    return await asyncio.to_thread(_list)


# ---------------------------------------------------------------------------
# Real-time SSE (strict privacy)
# ---------------------------------------------------------------------------


@app.get("/api/otps/stream")
async def otp_stream(request: Request, token: str | None = None):
    auth = request.headers.get("Authorization", "")
    bearer = auth.split(" ", 1)[1].strip() if auth.lower().startswith("bearer ") else None
    payload = decode_token(token or bearer or "")
    try:
        user = load_user(int(payload["sub"]))
    except (KeyError, ValueError):
        raise HTTPException(401, "Invalid session")
    if not user:
        raise HTTPException(401, "Account not found")
    if user["status"] != "approved":
        raise HTTPException(403, f"Account is {user['status']}")

    sub = hub.add(user)
    return StreamingResponse(
        hub.events(sub),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/otps")
async def otps_legacy_redirect(request: Request, user: dict[str, Any] = Depends(get_current_user)):
    """Role-aware OTP listing: admin sees all, client sees only own."""
    if user["role"] == "admin":
        return await admin_otps(admin=user)
    return await client_otps(client=user)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("api_server:app", host="0.0.0.0", port=int(os.getenv("PORT", "8000")), reload=False)

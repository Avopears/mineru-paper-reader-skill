from __future__ import annotations

import base64
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


STATE_DIR = Path.home() / ".codex" / "state" / "mineru-paper-reader"
TOKEN_FILE = STATE_DIR / "token.json"


def _decode_base64url(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def decode_jwt_payload(token: str) -> dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        return {}
    try:
        payload_raw = _decode_base64url(parts[1])
        data = json.loads(payload_raw.decode("utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def token_expiry(token: str) -> datetime | None:
    payload = decode_jwt_payload(token)
    exp = payload.get("exp")
    if not isinstance(exp, int):
        return None
    return datetime.fromtimestamp(exp, tz=UTC)


def is_token_expired(token: str, skew_seconds: int = 60) -> bool:
    expiry = token_expiry(token)
    if expiry is None:
        return False
    now = datetime.now(UTC)
    return now.timestamp() >= (expiry.timestamp() - skew_seconds)


def save_token(token: str, source: str = "manual") -> Path:
    expiry = token_expiry(token)
    payload = {
        "token": token,
        "saved_at": datetime.now(UTC).isoformat(),
        "source": source,
        "expires_at": expiry.isoformat() if expiry else None,
    }
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(json.dumps(payload, ensure_ascii=True, indent=2), encoding="utf-8")
    return TOKEN_FILE


def load_saved_token() -> dict[str, Any] | None:
    if not TOKEN_FILE.exists():
        return None
    try:
        data = json.loads(TOKEN_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def get_valid_saved_token() -> str | None:
    data = load_saved_token()
    if not data:
        return None
    token = data.get("token")
    if not isinstance(token, str) or not token:
        return None
    if is_token_expired(token):
        try:
            TOKEN_FILE.unlink()
        except OSError:
            pass
        return None
    return token


def clear_saved_token() -> bool:
    if TOKEN_FILE.exists():
        TOKEN_FILE.unlink()
        return True
    return False


def format_token_status() -> str:
    data = load_saved_token()
    if not data:
        return "No saved MinerU token."

    token = data.get("token", "")
    source = data.get("source", "unknown")
    saved_at = data.get("saved_at", "unknown")
    expires_at = data.get("expires_at")
    expired = is_token_expired(token) if token else True
    short_token = f"{token[:10]}...{token[-6:]}" if isinstance(token, str) and len(token) > 20 else "<invalid>"

    lines = [
        f"Saved token: {short_token}",
        f"Source: {source}",
        f"Saved at: {saved_at}",
        f"Expires at: {expires_at or 'unknown'}",
        f"Expired: {'yes' if expired else 'no'}",
        f"Storage: {TOKEN_FILE}",
    ]
    return "\n".join(lines)

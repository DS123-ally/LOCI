import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request, Response, status

from .config import Settings, get_settings


@dataclass
class AuthUser:
    username: str


def authenticate_credentials(
    username: str,
    password: str,
    settings: Settings,
) -> bool:
    configured_user_matches = hmac.compare_digest(
        username,
        settings.auth_username,
    ) and hmac.compare_digest(
        password,
        settings.auth_password,
    )
    if configured_user_matches:
        return True

    user_record = _read_users(settings).get(username)
    if not isinstance(user_record, dict):
        return False
    password_hash = user_record.get("password_hash")
    salt = user_record.get("salt")
    if not isinstance(password_hash, str) or not isinstance(salt, str):
        return False
    return hmac.compare_digest(password_hash, _hash_password(password, salt))


def create_user(username: str, password: str, settings: Settings) -> None:
    if username == settings.auth_username:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists.")

    users = _read_users(settings)
    if username in users:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username already exists.")

    salt = secrets.token_urlsafe(24)
    users[username] = {
        "created_at": int(time.time()),
        "password_hash": _hash_password(password, salt),
        "salt": salt,
    }
    _write_users(settings, users)


def issue_auth_cookie(response: Response, username: str, settings: Settings) -> None:
    expires_at = int(time.time()) + settings.auth_session_seconds
    payload = _encode_payload({"sub": username, "exp": expires_at}, settings)
    response.set_cookie(
        settings.auth_cookie_name,
        payload,
        httponly=True,
        max_age=settings.auth_session_seconds,
        path="/",
        samesite=settings.auth_cookie_samesite,
        secure=settings.auth_cookie_secure,
    )


def clear_auth_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        settings.auth_cookie_name,
        path="/",
        samesite=settings.auth_cookie_samesite,
        secure=settings.auth_cookie_secure,
    )


def get_current_user(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> AuthUser:
    token = request.cookies.get(settings.auth_cookie_name)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    payload = _decode_payload(token, settings)
    username = payload.get("sub")
    expires_at = payload.get("exp")
    if not isinstance(username, str) or not isinstance(expires_at, int):
        raise _invalid_auth()
    if expires_at < int(time.time()):
        raise _invalid_auth()

    return AuthUser(username=username)


def current_user_or_none(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> AuthUser | None:
    try:
        return get_current_user(request, settings)
    except HTTPException:
        return None


def _encode_payload(payload: dict[str, object], settings: Settings) -> str:
    body = _base64url(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signature = _sign(body, settings)
    return f"{body}.{signature}"


def _decode_payload(token: str, settings: Settings) -> dict[str, object]:
    try:
        body, signature = token.split(".", maxsplit=1)
    except ValueError as exc:
        raise _invalid_auth() from exc

    expected_signature = _sign(body, settings)
    if not hmac.compare_digest(signature, expected_signature):
        raise _invalid_auth()

    try:
        decoded = base64.urlsafe_b64decode(_pad_base64(body)).decode("utf-8")
        payload = json.loads(decoded)
    except (ValueError, json.JSONDecodeError) as exc:
        raise _invalid_auth() from exc

    if not isinstance(payload, dict):
        raise _invalid_auth()
    return payload


def _sign(value: str, settings: Settings) -> str:
    digest = hmac.new(
        settings.auth_secret.encode("utf-8"),
        value.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return _base64url(digest)


def _base64url(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _pad_base64(value: str) -> bytes:
    return (value + "=" * (-len(value) % 4)).encode("ascii")


def _invalid_auth() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication.",
    )


def _read_users(settings: Settings) -> dict[str, object]:
    if not settings.auth_users_path.is_file():
        return {}
    try:
        payload = json.loads(settings.auth_users_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    if not isinstance(payload, dict):
        return {}
    return payload


def _write_users(settings: Settings, users: dict[str, object]) -> None:
    settings.auth_users_path.parent.mkdir(parents=True, exist_ok=True)
    settings.auth_users_path.write_text(json.dumps(users, indent=2), encoding="utf-8")


def _hash_password(password: str, salt: str) -> str:
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        120_000,
    )
    return _base64url(digest)

from app.auth import (
    _decode_payload,
    authenticate_credentials,
    clear_auth_cookie,
    create_user,
    issue_auth_cookie,
)
from app.config import Settings


def test_credentials_are_checked_with_configured_values(settings: Settings) -> None:
    auth_settings = settings.model_copy(
        update={"auth_username": "dinesh", "auth_password": "secret"},
    )

    assert authenticate_credentials("dinesh", "secret", auth_settings) is True
    assert authenticate_credentials("dinesh", "wrong", auth_settings) is False


def test_signup_user_can_authenticate(settings: Settings) -> None:
    create_user("localuser", "strong-password", settings)

    assert authenticate_credentials("localuser", "strong-password", settings) is True
    assert authenticate_credentials("localuser", "wrong-password", settings) is False


def test_auth_cookie_round_trips_configured_user(settings: Settings) -> None:
    from fastapi import Response

    auth_settings = settings.model_copy(
        update={"auth_secret": "test-secret", "auth_session_seconds": 60},
    )
    response = Response()

    issue_auth_cookie(response, "admin", auth_settings)

    cookie_header = response.headers["set-cookie"]
    token = cookie_header.split("loci_auth=", maxsplit=1)[1].split(";", maxsplit=1)[0]
    payload = _decode_payload(token, auth_settings)
    assert payload["sub"] == "admin"


def test_logout_clears_auth_cookie(settings: Settings) -> None:
    from fastapi import Response

    response = Response()

    clear_auth_cookie(response, settings)

    assert "loci_auth=" in response.headers["set-cookie"]
    assert "Max-Age=0" in response.headers["set-cookie"]

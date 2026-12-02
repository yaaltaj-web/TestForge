from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import User
from app.core.config import Settings, get_settings
from app.core.security import create_access_token
from app.main import create_app

VALID_PASSWORD = "Password123!"
NEW_PASSWORD = "NewPassword456@"


def _register_user(
    client: TestClient,
    name: str = "Alice Tester",
    email: str = "alice@example.com",
    password: str = VALID_PASSWORD,
):
    return client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": password},
    )


def test_register_success_fr1(client: TestClient, db_session: Session):
    response = _register_user(client)
    assert response.status_code == 201
    data = response.json()

    assert "token" in data and isinstance(data["token"], str) and len(data["token"]) > 20
    assert data["token_type"] == "bearer"
    assert data["user"]["name"] == "Alice Tester"
    assert data["user"]["email"] == "alice@example.com"
    assert data["user"]["role"] == "user"
    assert "password" not in data["user"]
    assert "password_hash" not in data["user"]

    stored = db_session.scalar(select(User).where(User.email == "alice@example.com"))
    assert stored is not None
    assert stored.password_hash != VALID_PASSWORD


def test_register_duplicate_email_returns_409_fr1(client: TestClient):
    first = _register_user(client, email="Alice@Example.com")
    assert first.status_code == 201

    duplicate = _register_user(client, name="Alice Two", email="alice@example.com")
    assert duplicate.status_code == 409
    assert "already in use" in duplicate.json()["detail"].lower()


@pytest.mark.parametrize(
    "email,password",
    [
        ("not-an-email", VALID_PASSWORD),
        ("alice@example.com", "short1!"),
        ("alice@example.com", "alllowercase1!"),
        ("alice@example.com", "ALLUPPERCASE1!"),
        ("alice@example.com", "NoDigitsHere!"),
        ("alice@example.com", "NoSpecialChar123"),
    ],
)
def test_register_validation_rules_fr1(client: TestClient, email: str, password: str):
    response = _register_user(client, email=email, password=password)
    assert response.status_code == 422


def test_bcrypt_cost_at_least_10_nfr1(client: TestClient, db_session: Session):
    _register_user(client)
    stored = db_session.scalar(select(User).where(User.email == "alice@example.com"))
    assert stored is not None
    # Format: $2b$12$<salt+hash>
    parts = stored.password_hash.split("$")
    assert parts[1] in {"2a", "2b", "2y"}
    cost = int(parts[2])
    assert cost >= 10

    with pytest.raises(ValidationError):
        Settings(bcrypt_cost=9)


def test_login_and_no_user_enumeration_fr2(client: TestClient):
    _register_user(client)

    ok_res = client.post(
        "/auth/login",
        json={"email": "ALICE@example.com", "password": VALID_PASSWORD},
    )
    assert ok_res.status_code == 200
    body = ok_res.json()
    assert body["user"]["email"] == "alice@example.com"
    assert body["token"]

    wrong_pw = client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword1!"},
    )
    unknown_email = client.post(
        "/auth/login",
        json={"email": "nobody@example.com", "password": VALID_PASSWORD},
    )
    assert wrong_pw.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_pw.json()["detail"] == unknown_email.json()["detail"]


def test_logout_revokes_token_fr2(client: TestClient):
    reg = _register_user(client).json()
    headers = {"Authorization": f"Bearer {reg['token']}"}

    me_before = client.get("/auth/me", headers=headers)
    assert me_before.status_code == 200

    logout_res = client.post("/auth/logout", headers=headers)
    assert logout_res.status_code == 200

    me_after = client.get("/auth/me", headers=headers)
    assert me_after.status_code == 401


def test_profile_and_password_management_fr3(client: TestClient):
    reg = _register_user(client).json()
    headers = {"Authorization": f"Bearer {reg['token']}"}

    profile_res = client.put(
        "/auth/profile",
        headers=headers,
        json={"name": "Alice Updated"},
    )
    assert profile_res.status_code == 200
    assert profile_res.json()["name"] == "Alice Updated"

    me_res = client.get("/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["name"] == "Alice Updated"

    bad_pw_res = client.put(
        "/auth/password",
        headers=headers,
        json={"current_password": "WrongPassword1!", "new_password": NEW_PASSWORD},
    )
    assert bad_pw_res.status_code == 400

    ok_pw_res = client.put(
        "/auth/password",
        headers=headers,
        json={"current_password": VALID_PASSWORD, "new_password": NEW_PASSWORD},
    )
    assert ok_pw_res.status_code == 200

    old_login = client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": VALID_PASSWORD},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": NEW_PASSWORD},
    )
    assert new_login.status_code == 200


def test_jwt_30_minute_inactivity_expiry_and_sliding_refresh_nfr2(client: TestClient):
    reg = _register_user(client).json()
    token = reg["token"]
    settings = get_settings()

    decoded = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
    )
    assert decoded["exp"] - decoded["iat"] == 30 * 60

    # Active request returns a refreshed X-Access-Token header
    me_res = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert "X-Access-Token" in me_res.headers

    # Token expired after > 30 min inactivity must be rejected with 401
    expired_token = create_access_token(
        user_id=reg["user"]["id"],
        role="user",
        expires_delta=timedelta(seconds=-1),
    )
    expired_res = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert expired_res.status_code == 401


def test_unauthenticated_profile_endpoints_return_401(client: TestClient):
    assert client.get("/auth/me").status_code == 401
    assert client.put("/auth/profile", json={"name": "Hacker"}).status_code == 401
    assert (
        client.put(
            "/auth/password",
            json={"current_password": VALID_PASSWORD, "new_password": NEW_PASSWORD},
        ).status_code
        == 401
    )


def test_https_enforcement_headers_nfr1(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ENFORCE_HTTPS", "true")
    get_settings.cache_clear()
    try:
        app = create_app()
        with TestClient(app, base_url="http://testserver") as http_client:
            res = http_client.get("/health", follow_redirects=False)
            assert res.status_code == 307
            assert res.headers["location"].startswith("https://")

        with TestClient(app, base_url="https://testserver") as https_client:
            res = https_client.get("/health")
            assert res.status_code == 200
            assert "strict-transport-security" in res.headers
            assert res.headers["x-content-type-options"] == "nosniff"
    finally:
        get_settings.cache_clear()

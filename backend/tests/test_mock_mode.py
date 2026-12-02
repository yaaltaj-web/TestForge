import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth.models import User
from app.core import database
from app.core.config import Settings, get_settings
from app.core.security import revocation_store
from app.main import create_app


def test_mock_db_mode_seeds_default_user_and_supports_f1_f2(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("USE_MOCK_DB", "true")
    monkeypatch.setenv("DEV_DEFAULT_EMAIL", "y@gmail.com")
    monkeypatch.setenv("DEV_DEFAULT_PASSWORD", "Abc@1234")
    get_settings.cache_clear()
    revocation_store.clear()

    settings = get_settings()
    database.configure_database(settings)

    try:
        app = create_app()
        with TestClient(app) as client:
            # Verify default user is seeded with bcrypt cost >= 10
            with database.SessionLocal() as db:
                user = db.scalar(select(User).where(User.email == "y@gmail.com"))
                assert user is not None
                assert user.password_hash != "Abc@1234"
                parts = user.password_hash.split("$")
                assert parts[1] in {"2a", "2b", "2y"}
                assert int(parts[2]) >= 10

            # Wrong password still fails with 401
            bad_login = client.post(
                "/auth/login",
                json={"email": "y@gmail.com", "password": "WrongPassword1!"},
            )
            assert bad_login.status_code == 401

            # Default user login succeeds
            login_res = client.post(
                "/auth/login",
                json={"email": "y@gmail.com", "password": "Abc@1234"},
            )
            assert login_res.status_code == 200
            token = login_res.json()["token"]
            headers = {"Authorization": f"Bearer {token}"}

            me_res = client.get("/auth/me", headers=headers)
            assert me_res.status_code == 200
            assert me_res.json()["email"] == "y@gmail.com"

            # F2 endpoints also work smoothly in mock DB mode
            suite_res = client.post(
                "/api/v1/suites",
                headers=headers,
                json={"title": "Local Mock Suite", "tags": ["dev"]},
            )
            assert suite_res.status_code == 201
            suite_id = suite_res.json()["id"]

            case_res = client.post(
                f"/api/v1/suites/{suite_id}/test-cases",
                headers=headers,
                json={
                    "title": "Verify local mock run",
                    "steps": "1. Sign in with default user",
                    "expected_result": "Suite and case persist in mock DB",
                    "priority": "high",
                    "status": "passed",
                },
            )
            assert case_res.status_code == 201

            list_res = client.get("/api/v1/suites", headers=headers)
            assert list_res.status_code == 200
            assert len(list_res.json()) == 1
            assert list_res.json()[0]["test_case_count"] == 1
    finally:
        get_settings.cache_clear()
        database.configure_database(get_settings())
        revocation_store.clear()


def test_use_mock_db_false_uses_configured_database_url():
    settings = Settings(
        use_mock_db=False,
        database_url="sqlite:///./unused_test_placeholder.db",
    )
    engine = database.build_engine(settings)
    try:
        assert "unused_test_placeholder.db" in str(engine.url)
    finally:
        engine.dispose()

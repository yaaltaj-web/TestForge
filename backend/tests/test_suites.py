from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.suites.models import TestCase as TestCaseModel


def _auth_headers(client: TestClient, email: str, name: str = "Test User") -> dict[str, str]:
    res = client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": "Password123!"},
    )
    assert res.status_code == 201
    token = res.json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_unauthenticated_f2_endpoints_return_401(client: TestClient):
    assert client.get("/api/v1/suites").status_code == 401
    assert client.post("/api/v1/suites", json={"title": "Auth Suite"}).status_code == 401
    assert client.get("/api/v1/suites/1").status_code == 401
    assert client.put("/api/v1/suites/1", json={"title": "Updated"}).status_code == 401
    assert client.delete("/api/v1/suites/1").status_code == 401
    assert client.get("/api/v1/suites/1/test-cases").status_code == 401
    assert (
        client.post(
            "/api/v1/suites/1/test-cases",
            json={
                "title": "Case 1",
                "steps": "1. Open app",
                "expected_result": "Loads",
            },
        ).status_code
        == 401
    )
    assert client.patch("/api/v1/test-cases/1", json={"status": "passed"}).status_code == 401
    assert client.delete("/api/v1/test-cases/1").status_code == 401


def test_suites_crud_and_cascade_delete_fr_f2_1(client: TestClient, db_session: Session):
    headers = _auth_headers(client, "owner@example.com", "Owner One")

    create_res = client.post(
        "/api/v1/suites",
        headers=headers,
        json={
            "title": "  Authentication Suite  ",
            "description": "Covers login and registration flows",
            "tags": ["auth", "smoke", "Auth", "  regression  "],
        },
    )
    assert create_res.status_code == 201
    suite = create_res.json()
    assert suite["title"] == "Authentication Suite"
    assert suite["tags"] == ["auth", "smoke", "regression"]
    assert suite["test_case_count"] == 0
    suite_id = suite["id"]

    # Add a nested test case so we verify count + cascade delete
    case_res = client.post(
        f"/api/v1/suites/{suite_id}/test-cases",
        headers=headers,
        json={
            "title": "Valid login",
            "steps": "1. Enter email\n2. Click Sign In",
            "expected_result": "User redirected to dashboard",
            "priority": "high",
            "status": "ready",
        },
    )
    assert case_res.status_code == 201

    case_id = case_res.json()["id"]

    list_res = client.get("/api/v1/suites", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1
    assert list_res.json()[0]["test_case_count"] == 1

    detail_res = client.get(f"/api/v1/suites/{suite_id}", headers=headers)
    assert detail_res.status_code == 200
    assert len(detail_res.json()["test_cases"]) == 1

    update_res = client.put(
        f"/api/v1/suites/{suite_id}",
        headers=headers,
        json={"title": "Auth & Profile Suite", "tags": ["auth", "p0"]},
    )
    assert update_res.status_code == 200
    assert update_res.json()["title"] == "Auth & Profile Suite"
    assert update_res.json()["tags"] == ["auth", "p0"]
    assert update_res.json()["test_case_count"] == 1

    delete_res = client.delete(f"/api/v1/suites/{suite_id}", headers=headers)
    assert delete_res.status_code == 204
    assert client.get(f"/api/v1/suites/{suite_id}", headers=headers).status_code == 404
    assert client.get(f"/api/v1/test-cases/{case_id}", headers=headers).status_code == 404
    assert db_session.scalars(select(TestCaseModel)).all() == []


def test_test_cases_crud_and_quick_updates_fr_f2_2(client: TestClient):
    headers = _auth_headers(client, "qa@example.com", "QA Engineer")
    suite_id = client.post(
        "/api/v1/suites",
        headers=headers,
        json={"title": "Checkout Flow"},
    ).json()["id"]

    create_res = client.post(
        f"/api/v1/suites/{suite_id}/test-cases",
        headers=headers,
        json={
            "title": "Apply discount coupon",
            "steps": "1. Add item to cart\n2. Enter SAVE20",
            "expected_result": "Total reduced by 20%",
            "priority": "medium",
            "status": "draft",
        },
    )
    assert create_res.status_code == 201
    case_id = create_res.json()["id"]

    # Quick PATCH for status & priority
    quick_res = client.patch(
        f"/api/v1/test-cases/{case_id}",
        headers=headers,
        json={"priority": "high", "status": "passed"},
    )
    assert quick_res.status_code == 200
    assert quick_res.json()["priority"] == "high"
    assert quick_res.json()["status"] == "passed"
    assert quick_res.json()["title"] == "Apply discount coupon"

    # Full PUT edit
    full_res = client.put(
        f"/api/v1/test-cases/{case_id}",
        headers=headers,
        json={
            "title": "Apply expired discount coupon",
            "steps": "1. Enter EXPIRED10",
            "expected_result": "Validation error displayed",
            "priority": "low",
            "status": "failed",
        },
    )
    assert full_res.status_code == 200
    assert full_res.json()["title"] == "Apply expired discount coupon"
    assert full_res.json()["status"] == "failed"

    # Invalid status/priority rejected by Pydantic (422)
    invalid_res = client.patch(
        f"/api/v1/test-cases/{case_id}",
        headers=headers,
        json={"status": "unknown_status"},
    )
    assert invalid_res.status_code == 422

    del_res = client.delete(f"/api/v1/test-cases/{case_id}", headers=headers)
    assert del_res.status_code == 204
    assert client.get(f"/api/v1/test-cases/{case_id}", headers=headers).status_code == 404


def test_search_filtering_and_sorting_fr_f2_3(client: TestClient):
    headers = _auth_headers(client, "filter@example.com", "Filter Tester")
    suite_id = client.post(
        "/api/v1/suites",
        headers=headers,
        json={"title": "Search Suite"},
    ).json()["id"]

    cases = [
        {
            "title": "Alpha login test",
            "steps": "Submit valid credentials",
            "expected_result": "Dashboard loads",
            "priority": "low",
            "status": "passed",
        },
        {
            "title": "Beta payment timeout",
            "steps": "Simulate gateway 504 error",
            "expected_result": "Retry banner shown",
            "priority": "high",
            "status": "failed",
        },
        {
            "title": "Gamma profile edit",
            "steps": "Update display name and save",
            "expected_result": "Updated token profile saved",
            "priority": "medium",
            "status": "ready",
        },
    ]
    for payload in cases:
        res = client.post(
            f"/api/v1/suites/{suite_id}/test-cases",
            headers=headers,
            json=payload,
        )
        assert res.status_code == 201

    # Filter by status
    failed_res = client.get(
        f"/api/v1/suites/{suite_id}/test-cases",
        headers=headers,
        params={"status": "failed"},
    )
    assert failed_res.status_code == 200
    assert [c["title"] for c in failed_res.json()] == ["Beta payment timeout"]

    # Filter by priority
    high_res = client.get(
        f"/api/v1/suites/{suite_id}/test-cases",
        headers=headers,
        params={"priority": "high"},
    )
    assert [c["title"] for c in high_res.json()] == ["Beta payment timeout"]

    # Search q matching steps
    q_steps = client.get(
        f"/api/v1/suites/{suite_id}/test-cases",
        headers=headers,
        params={"q": "GATEWAY"},
    )
    assert [c["title"] for c in q_steps.json()] == ["Beta payment timeout"]

    # Search q matching expected_result
    q_expected = client.get(
        f"/api/v1/suites/{suite_id}/test-cases",
        headers=headers,
        params={"q": "dashboard"},
    )
    assert [c["title"] for c in q_expected.json()] == ["Alpha login test"]

    # Semantic sort by priority descending (high -> medium -> low)
    sorted_res = client.get(
        f"/api/v1/suites/{suite_id}/test-cases",
        headers=headers,
        params={"sort_by": "priority", "sort_order": "desc"},
    )
    assert [c["priority"] for c in sorted_res.json()] == ["high", "medium", "low"]


def test_ownership_isolation_fr_f2_4(client: TestClient):
    user_a = _auth_headers(client, "usera@example.com", "User A")
    user_b = _auth_headers(client, "userb@example.com", "User B")

    suite_a = client.post(
        "/api/v1/suites",
        headers=user_a,
        json={"title": "User A Private Suite"},
    ).json()
    suite_a_id = suite_a["id"]

    case_a = client.post(
        f"/api/v1/suites/{suite_a_id}/test-cases",
        headers=user_a,
        json={
            "title": "Private case",
            "steps": "Step 1",
            "expected_result": "Result 1",
        },
    ).json()
    case_a_id = case_a["id"]

    # User B list only sees their own suites (empty)
    list_b = client.get("/api/v1/suites", headers=user_b)
    assert list_b.status_code == 200
    assert list_b.json() == []

    # User B receives 403 Forbidden on User A's suite and test case
    assert client.get(f"/api/v1/suites/{suite_a_id}", headers=user_b).status_code == 403
    assert (
        client.put(
            f"/api/v1/suites/{suite_a_id}",
            headers=user_b,
            json={"title": "Hijacked"},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/suites/{suite_a_id}", headers=user_b).status_code == 403
    assert (
        client.get(f"/api/v1/suites/{suite_a_id}/test-cases", headers=user_b).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/suites/{suite_a_id}/test-cases",
            headers=user_b,
            json={"title": "Injected", "steps": "x", "expected_result": "y"},
        ).status_code
        == 403
    )
    assert client.get(f"/api/v1/test-cases/{case_a_id}", headers=user_b).status_code == 403
    assert (
        client.patch(
            f"/api/v1/test-cases/{case_a_id}",
            headers=user_b,
            json={"status": "failed"},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/v1/test-cases/{case_a_id}", headers=user_b).status_code == 403

    # Nonexistent IDs return 404 Not Found
    assert client.get("/api/v1/suites/99999", headers=user_b).status_code == 404
    assert client.get("/api/v1/test-cases/99999", headers=user_b).status_code == 404

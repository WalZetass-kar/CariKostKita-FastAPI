from fastapi.testclient import TestClient

from main import app


def test_health_is_public_and_safe() -> None:
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "carikostkita-api"}


def test_unknown_route_does_not_return_a_stack_trace() -> None:
    response = TestClient(app).get("/not-a-route")

    assert response.status_code == 404
    assert "traceback" not in response.text.lower()


def test_me_rejects_missing_access_token() -> None:
    response = TestClient(app).get("/api/v1/me")

    assert response.status_code == 401
    assert response.json()["detail"] == "Authentication required."


def test_developer_portal_shows_live_routes_and_migration_scope() -> None:
    response = TestClient(app).get("/")

    assert response.status_code == 200
    assert "DEVELOPER PORTAL" in response.text
    assert "/api/v1/me" in response.text
    assert "Cakupan tiga aplikasi" in response.text
    assert "BELUM TERSEDIA" in response.text

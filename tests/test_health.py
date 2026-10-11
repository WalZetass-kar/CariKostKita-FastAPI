from fastapi.testclient import TestClient

import app.kosts as kost_routes
from app.auth import AuthenticatedContext, get_authenticated_context
from main import app


def test_health_is_public_and_safe() -> None:
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "carikostkita-api"}


def test_landing_page_public_configuration_contract() -> None:
    client = TestClient(app)

    settings = client.get("/settings")
    release = client.get("/latest-release")

    assert settings.status_code == 200
    assert settings.json()["success"] is True
    assert settings.json()["data"]["contact_whatsapp"].startswith("62")
    assert release.status_code == 200
    assert release.json()["success"] is True
    assert release.json()["data"]["apk_url"].startswith("https://")
    assert release.headers["access-control-allow-origin"] == "*"


def test_public_config_preflight_does_not_apply_to_authenticated_api() -> None:
    client = TestClient(app)

    allowed = client.options(
        "/settings", headers={"Origin": "https://example.test", "Access-Control-Request-Method": "GET"}
    )
    not_allowed = client.options(
        "/api/v1/me", headers={"Origin": "https://example.test", "Access-Control-Request-Method": "GET"}
    )

    assert allowed.status_code == 204
    assert allowed.headers["access-control-allow-origin"] == "*"
    assert "access-control-allow-origin" not in not_allowed.headers


def test_public_kost_catalog_filters_and_bounds_results(monkeypatch) -> None:
    class Query:
        def __init__(self):
            self.calls = []

        def __getattr__(self, method):
            def record(*args, **kwargs):
                self.calls.append((method, args, kwargs))
                return self
            return record

        def execute(self):
            return type("Result", (), {"data": [{"id": "one"}, {"id": "two"}]})()

    query = Query()
    class Client:
        def table(self, name):
            assert name == "kosts"
            return query

    monkeypatch.setattr(kost_routes, "get_database_client", lambda: Client())
    response = TestClient(app).get("/api/v1/kost?q=Melati&kota=Pekanbaru&page_size=1")

    assert response.status_code == 200
    assert response.json() == {
        "data": [{"id": "one"}],
        "pagination": {"page": 1, "page_size": 1, "has_more": True},
    }
    assert ("eq", ("verification_status", "APPROVED"), {}) in query.calls
    assert ("neq", ("status", "TIDAK_AKTIF"), {}) in query.calls
    assert ("range", (0, 1), {}) in query.calls


def test_public_kost_detail_does_not_expose_unapproved_listing(monkeypatch) -> None:
    class Query:
        def __getattr__(self, _method):
            return lambda *_args, **_kwargs: self

        def execute(self):
            return type("Result", (), {"data": []})()

    class Client:
        def table(self, _name):
            return Query()

    monkeypatch.setattr(kost_routes, "get_database_client", lambda: Client())
    response = TestClient(app).get("/api/v1/kost/pending-id")

    assert response.status_code == 404
    assert response.json()["detail"] == "Kost not found."


def test_public_kost_database_failure_is_sanitized(monkeypatch) -> None:
    class Query:
        def __getattr__(self, _method):
            return lambda *_args, **_kwargs: self

        def execute(self):
            raise RuntimeError("private database connection details")

    class Client:
        def table(self, _name):
            return Query()

    monkeypatch.setattr(kost_routes, "get_database_client", lambda: Client())
    response = TestClient(app).get("/api/v1/kost")

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Kost data is temporarily unavailable.",
        "code": "DATA_UNAVAILABLE",
    }
    assert "private database connection details" not in response.text


def test_favorites_are_always_scoped_to_verified_user() -> None:
    calls = []

    class Query:
        def __init__(self, table):
            self.table = table
            self.inserted = None

        def __getattr__(self, method):
            def record(*args, **kwargs):
                calls.append((self.table, method, args, kwargs))
                if method == "insert":
                    self.inserted = args[0]
                return self
            return record

        def execute(self):
            rows = [{"id": "fav-1", "user_id": "verified-user", "kost_id": "kost-1"}]
            return type("Result", (), {"data": rows})()

    class Database:
        def table(self, name):
            return Query(name)

    context = AuthenticatedContext(
        user={"id": "verified-user", "email": "person@example.test", "email_confirmed_at": None},
        database=Database(),
    )
    app.dependency_overrides[get_authenticated_context] = lambda: context
    try:
        response = TestClient(app).get("/api/v1/favorites")
    finally:
        app.dependency_overrides.pop(get_authenticated_context, None)

    assert response.status_code == 200
    assert response.json()["data"][0]["user_id"] == "verified-user"
    assert ("favorites", "eq", ("user_id", "verified-user"), {}) in calls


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

from fastapi.testclient import TestClient
import pytest
from pydantic import ValidationError

import app.kosts as kost_routes
import app.auth_routes as auth_routes
import app.admin_auth as admin_auth_routes
import app.admin_kosts as admin_kost_routes
import app.admin_users as admin_user_routes
import app.profiles as profile_routes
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
        detail_response = TestClient(app).get("/api/v1/favorites/kost-1")
    finally:
        app.dependency_overrides.pop(get_authenticated_context, None)

    assert response.status_code == 200
    assert detail_response.status_code == 200
    assert response.json()["data"][0]["user_id"] == "verified-user"
    assert ("favorites", "eq", ("user_id", "verified-user"), {}) in calls
    assert ("favorites", "eq", ("kost_id", "kost-1"), {}) in calls


def test_adding_favorite_uses_verified_user_not_request_body() -> None:
    inserted = []

    class Query:
        def __init__(self, table):
            self.table = table
            self.payload = None
            self.filters = {}
        def __getattr__(self, method):
            def apply(*args, **_kwargs):
                if method == "insert": self.payload = args[0]
                if method == "eq": self.filters[args[0]] = args[1]
                return self
            return apply
        def execute(self):
            if self.table == "kosts":
                return type("Result", (), {"data": [{"id": "kost-1"}]})()
            if self.payload is not None:
                inserted.append(self.payload)
                return type("Result", (), {"data": [{
                    **self.payload, "id": "fav-1", "created_at": "now",
                }]})()
            if self.filters.get("kost_id"):
                return type("Result", (), {"data": []})()
            return type("Result", (), {"data": []})()

    context = AuthenticatedContext(
        user={"id": "verified-user"},
        database=type("Database", (), {"table": lambda _self, table: Query(table)})(),
    )
    app.dependency_overrides[get_authenticated_context] = lambda: context
    try:
        response = TestClient(app).post(
            "/api/v1/favorites/kost-1", json={"user_id": "attacker"}
        )
    finally:
        app.dependency_overrides.pop(get_authenticated_context, None)

    assert response.status_code == 201
    assert inserted == [{"user_id": "verified-user", "kost_id": "kost-1"}]


def test_auth_login_uses_explicit_fastapi_route(monkeypatch) -> None:
    calls = []

    async def provider_request(method, path, **kwargs):
        calls.append((method, path, kwargs))
        from fastapi.responses import JSONResponse
        return JSONResponse({"access_token": "test-token", "refresh_token": "test-refresh"})

    monkeypatch.setattr(auth_routes, "_provider_request", provider_request)
    response = TestClient(app).post(
        "/api/v1/auth/login", json={"email": "user@example.test", "password": "password123"}
    )

    assert response.status_code == 200
    assert response.json()["access_token"] == "test-token"
    assert calls[0][0:2] == ("POST", "token")
    assert calls[0][2]["params"] == {"grant_type": "password"}


def test_signup_never_forwards_client_role_metadata(monkeypatch) -> None:
    calls = []

    async def provider_request(method, path, **kwargs):
        calls.append(kwargs["body"])
        from fastapi.responses import JSONResponse
        return JSONResponse({"user": {"id": "new-user"}})

    monkeypatch.setattr(auth_routes, "_provider_request", provider_request)
    response = TestClient(app).post(
        "/api/v1/auth/signup",
        json={
            "email": "user@example.test",
            "password": "password123",
            "data": {"nama": "Pengguna", "role": "admin", "is_active": "true"},
        },
    )

    assert response.status_code == 200
    assert calls[0]["data"] == {"nama": "Pengguna"}


def test_recovery_redirect_is_allowlisted(monkeypatch) -> None:
    async def provider_request(*_args, **_kwargs):
        raise AssertionError("untrusted redirect must not reach the provider")

    monkeypatch.setattr(auth_routes, "_provider_request", provider_request)
    response = TestClient(app).post(
        "/api/v1/auth/recover?redirect_to=https%3A%2F%2Fevil.example",
        json={"email": "user@example.test"},
    )

    assert response.status_code == 422


def test_google_authorization_redirect_uses_configured_supabase_project(monkeypatch) -> None:
    from app.config import Settings, get_settings

    monkeypatch.setattr(
        auth_routes,
        "get_settings",
        lambda: Settings(
            supabase_db_url="https://example.supabase.co", supabase_db_key="anon-test-key"
        ),
    )
    response = TestClient(app).get("/api/v1/auth/authorize", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"].startswith("https://example.supabase.co/auth/v1/authorize?")
    assert "redirect_to=carikostkita%3A%2F%2Flogin-callback" in response.headers["location"]


def test_admin_role_mapping_uses_only_trusted_database_role() -> None:
    class Query:
        def select(self, *_args):
            return self

        def eq(self, *_args):
            return self

        def limit(self, *_args):
            return self

        def execute(self):
            return type("Result", (), {"data": [{
                "id": "admin-1", "email": "admin@example.test", "name": "Admin",
                "role": "developer", "is_active": True,
            }]})()

    context = AuthenticatedContext(
        user={"id": "admin-1", "email": "admin@example.test"},
        database=type("Database", (), {"table": lambda _self, _name: Query()})(),
    )

    assert admin_auth_routes._admin_profile(context)["role"] == "super_admin"


def test_admin_marketing_role_is_rejected_and_session_revoked(monkeypatch) -> None:
    calls = []
    class Query:
        def select(self, *_args): return self
        def eq(self, *_args): return self
        def limit(self, *_args): return self
        def execute(self):
            return type("Result", (), {"data": [{
                "id": "marketing-1", "email": "m@example.test", "name": "M",
                "role": "marketing", "is_active": True,
            }]})()
    context = AuthenticatedContext(
        user={"id": "marketing-1", "email": "m@example.test"},
        database=type("Database", (), {"table": lambda _self, _name: Query()})(),
        access_token="test-session",
    )

    async def provider_request(method, path, **kwargs):
        calls.append((method, path, kwargs.get("access_token")))
        from fastapi.responses import JSONResponse
        return JSONResponse({"access_token": "test-session", "refresh_token": "refresh"})

    monkeypatch.setattr(admin_auth_routes, "_provider_request", provider_request)
    monkeypatch.setattr(admin_auth_routes, "verify_access_token", lambda _token: context)
    response = TestClient(app).post(
        "/api/v1/admin/auth/login",
        json={"email": "m@example.test", "password": "password123"},
    )

    assert response.status_code == 403
    assert response.json()["code"] == "ADMIN_FORBIDDEN"
    assert calls[-1] == ("POST", "logout", "test-session")


def test_admin_kost_listing_requires_admin_role_and_keeps_rls_context() -> None:
    calls = []

    class Query:
        def __init__(self, table):
            self.table = table
            self.filters = []
        def select(self, _columns): return self
        def eq(self, column, value):
            self.filters.append((column, value))
            calls.append((self.table, "eq", column, value))
            return self
        def ilike(self, column, value):
            self.filters.append((column, value))
            calls.append((self.table, "ilike", column, value))
            return self
        def order(self, *_args, **_kwargs): return self
        def range(self, *_args): return self
        def limit(self, *_args): return self
        def execute(self):
            if self.table == "users":
                return type("Result", (), {"data": [{
                    "id": "admin-1", "email": "a@example.test", "name": "A",
                    "role": "admin", "is_active": True,
                }]})()
            return type("Result", (), {"data": [{"id": "kost-1"}, {"id": "kost-2"}]})()

    context = AuthenticatedContext(
        user={"id": "admin-1"},
        database=type("Database", (), {"table": lambda _self, name: Query(name)})(),
    )
    app.dependency_overrides[get_authenticated_context] = lambda: context
    try:
        response = TestClient(app).get(
            "/api/v1/admin/kosts?verification_status=PENDING&q=Melati&page_size=1"
        )
    finally:
        app.dependency_overrides.pop(get_authenticated_context, None)

    assert response.status_code == 200
    assert response.json()["pagination"]["has_more"] is True
    assert ("users", "eq", "id", "admin-1") in calls
    assert ("kosts", "eq", "verification_status", "PENDING") in calls
    assert any(call[0:3] == ("kosts", "ilike", "name") for call in calls)


def test_admin_kost_listing_rejects_non_admin_role() -> None:
    class Query:
        def select(self, *_args): return self
        def eq(self, *_args): return self
        def limit(self, *_args): return self
        def execute(self):
            return type("Result", (), {"data": [{
                "id": "user-1", "email": "u@example.test", "name": "U",
                "role": "user", "is_active": True,
            }]})()

    context = AuthenticatedContext(
        user={"id": "user-1"},
        database=type("Database", (), {"table": lambda _self, _name: Query()})(),
    )
    app.dependency_overrides[get_authenticated_context] = lambda: context
    try:
        response = TestClient(app).get("/api/v1/admin/kosts")
    finally:
        app.dependency_overrides.pop(get_authenticated_context, None)

    assert response.status_code == 403


def test_admin_user_listing_uses_staff_identity_and_allowlisted_filters() -> None:
    calls = []

    class Query:
        def __init__(self, columns):
            self.columns = columns
        def select(self, columns):
            self.columns = columns
            return self
        def eq(self, column, value):
            calls.append((self.columns, column, value))
            return self
        def ilike(self, column, value):
            calls.append((self.columns, column, value))
            return self
        def order(self, *_args, **_kwargs): return self
        def range(self, *_args): return self
        def limit(self, *_args): return self
        def execute(self):
            if self.columns == "id,email,name,role,is_active":
                return type("Result", (), {"data": [{
                    "id": "admin-1", "email": "a@example.test", "name": "A",
                    "role": "moderator", "is_active": True,
                }]})()
            return type("Result", (), {"data": [{
                "id": "owner-1", "email": "o@example.test", "name": "Owner",
                "role": "owner", "no_hp": "0812", "avatar_url": None,
                "is_active": True, "verification_status": "PENDING", "created_at": None,
            }]})()

    context = AuthenticatedContext(
        user={"id": "admin-1"},
        database=type("Database", (), {"table": lambda _self, _name: Query("")})(),
    )
    app.dependency_overrides[get_authenticated_context] = lambda: context
    try:
        response = TestClient(app).get(
            "/api/v1/admin/users?role=owner&verification_status=PENDING&q=Own"
        )
    finally:
        app.dependency_overrides.pop(get_authenticated_context, None)

    assert response.status_code == 200
    assert response.json()["data"][0]["id"] == "owner-1"
    assert ("id,email,name,role,is_active", "id", "admin-1") in calls
    assert (admin_user_routes.ADMIN_USER_COLUMNS, "role", "owner") in calls
    assert (admin_user_routes.ADMIN_USER_COLUMNS, "verification_status", "PENDING") in calls


def test_self_profile_uses_verified_identity_and_maps_real_schema_columns() -> None:
    calls = []

    class Query:
        def __init__(self):
            self.filters = []

        def select(self, columns):
            calls.append(("select", columns))
            return self

        def eq(self, column, value):
            self.filters.append((column, value))
            return self

        def limit(self, _value):
            return self

        def execute(self):
            calls.append(("filters", self.filters))
            return type("Result", (), {"data": [{
                "id": "user-1", "email": "u@example.test", "name": "U",
                "role": "user", "no_hp": "0812", "phone": None,
                "avatar_url": None, "bio": None, "is_active": True,
                "verification_status": None, "auth_provider": "EMAIL", "created_at": None,
            }]})()

    context = AuthenticatedContext(
        user={"id": "user-1", "email": "u@example.test"},
        database=type("Database", (), {"table": lambda _self, _name: Query()})(),
    )

    result = profile_routes.read_my_profile(context)

    assert result["data"]["nama"] == "U"
    assert result["data"]["no_hp"] == "0812"
    assert ("filters", [("id", "user-1")]) in calls


def test_self_profile_update_allowlist_cannot_change_role() -> None:
    calls = []

    class Query:
        def update(self, payload):
            calls.append(payload)
            return self
        def eq(self, column, value):
            calls.append((column, value))
            return self
        def select(self, _columns): return self
        def limit(self, _value): return self
        def execute(self):
            return type("Result", (), {"data": [{
                "id": "user-1", "email": "u@example.test", "name": "New",
                "role": "user", "no_hp": None, "phone": None,
            }]})()

    context = AuthenticatedContext(
        user={"id": "user-1"},
        database=type("Database", (), {"table": lambda _self, _name: Query()})(),
    )
    result = profile_routes.update_my_profile(profile_routes.ProfileUpdate(nama="New"), context)

    assert calls == [{"name": "New"}, ("id", "user-1")]
    assert result["data"]["role"] == "user"


def test_profile_provision_uses_auth_identity_and_least_privilege() -> None:
    calls = []

    class Query:
        def __init__(self):
            self.payload = None
        def select(self, _columns): return self
        def eq(self, column, value):
            calls.append(("filter", column, value))
            return self
        def limit(self, _value): return self
        def insert(self, payload):
            self.payload = payload
            calls.append(("insert", payload))
            return self
        def execute(self):
            data = [] if self.payload is None else [{
                **self.payload, "phone": None, "verification_status": None, "created_at": None,
            }]
            return type("Result", (), {"data": data})()

    query = Query()
    context = AuthenticatedContext(
        user={"id": "auth-user-7", "email": "person@example.test", "app_metadata": {"provider": "google"}},
        database=type("Database", (), {"table": lambda _self, _name: query})(),
    )

    result = profile_routes.provision_my_profile(profile_routes.ProfileUpdate(nama="Person"), context)

    insert = next(args[0] for kind, *args in calls if kind == "insert")
    assert insert["id"] == "auth-user-7"
    assert insert["email"] == "person@example.test"
    assert insert["role"] == "user"
    assert insert["is_active"] is True
    assert insert["auth_provider"] == "GOOGLE"
    assert "verification_status" not in insert
    assert result["data"]["nama"] == "Person"


def test_profile_payload_rejects_role_and_identity_claims() -> None:
    with pytest.raises(ValidationError):
        profile_routes.ProfileUpdate.model_validate({
            "nama": "Person", "id": "someone-else", "role": "admin", "is_active": True,
        })


def test_unknown_route_does_not_return_a_stack_trace() -> None:
    response = TestClient(app).get("/not-a-route")

    assert response.status_code == 404
    assert "traceback" not in response.text.lower()


def test_me_rejects_missing_access_token() -> None:
    response = TestClient(app).get("/api/v1/me")

    assert response.status_code == 401
    assert response.json()["detail"] == "Authentication required."


def test_self_profile_requires_bearer_for_read_provision_and_update() -> None:
    client = TestClient(app)

    assert client.get("/api/v1/me/profile").status_code == 401
    assert client.put("/api/v1/me/profile", json={"nama": "A"}).status_code == 401
    assert client.patch("/api/v1/me/profile", json={"nama": "A"}).status_code == 401


def test_favorite_detail_requires_bearer() -> None:
    assert TestClient(app).get("/api/v1/favorites/kost-1").status_code == 401


def test_chat_reads_require_bearer() -> None:
    client = TestClient(app)
    assert client.get("/api/v1/chats").status_code == 401
    assert client.get("/api/v1/chats/00000000-0000-0000-0000-000000000001/messages").status_code == 401


def test_chat_reads_scope_to_authenticated_participant_and_adapt_production_schema() -> None:
    calls = []
    chat_row = {
        "id": "00000000-0000-0000-0000-000000000001",
        "kost_id": "kost-1",
        "user_id": "tenant-1",
        "owner_id": "owner-1",
        "last_message": "Halo",
        "last_message_at": "2026-10-12T00:00:00Z",
        "created_at": "2026-10-11T00:00:00Z",
    }
    message_row = {
        "id": "message-1", "chat_id": chat_row["id"], "sender_id": "tenant-1",
        "message": "Halo", "is_read": False, "created_at": "2026-10-12T00:00:00Z",
    }

    class Query:
        def __init__(self, table):
            self.table = table
        def select(self, columns):
            calls.append((self.table, "select", columns))
            return self
        def eq(self, column, value):
            calls.append((self.table, "eq", column, value))
            return self
        def or_(self, expression):
            calls.append((self.table, "or", expression))
            return self
        def order(self, column, **kwargs):
            calls.append((self.table, "order", column, kwargs))
            return self
        def range(self, start, end):
            calls.append((self.table, "range", start, end))
            return self
        def limit(self, value):
            calls.append((self.table, "limit", value))
            return self
        def execute(self):
            data = [chat_row] if self.table == "chats" else [message_row]
            return type("Result", (), {"data": data})()

    context = AuthenticatedContext(
        user={"id": "tenant-1"},
        database=type("Database", (), {"table": lambda _self, table: Query(table)})(),
    )
    app.dependency_overrides[get_authenticated_context] = lambda: context
    try:
        client = TestClient(app)
        conversations = client.get("/api/v1/chats")
        messages = client.get(f"/api/v1/chats/{chat_row['id']}/messages")
    finally:
        app.dependency_overrides.pop(get_authenticated_context, None)

    assert conversations.status_code == 200
    assert conversations.json()["data"][0]["user_id"] == "tenant-1"
    assert conversations.json()["data"][0]["pencari_id"] == "tenant-1"
    assert "unread_pencari" not in conversations.json()["data"][0]
    assert messages.status_code == 200
    assert messages.json()["data"] == [message_row]
    assert ("chats", "or", "user_id.eq.tenant-1,owner_id.eq.tenant-1") in calls
    assert ("messages", "eq", "chat_id", chat_row["id"]) in calls


def test_chat_message_read_does_not_query_messages_for_nonparticipant() -> None:
    queried_tables = []

    class Query:
        def __init__(self, table):
            self.table = table
            queried_tables.append(table)
        def select(self, *_args): return self
        def eq(self, *_args): return self
        def or_(self, *_args): return self
        def limit(self, *_args): return self
        def execute(self): return type("Result", (), {"data": []})()

    context = AuthenticatedContext(
        user={"id": "unrelated-user"},
        database=type("Database", (), {"table": lambda _self, table: Query(table)})(),
    )
    app.dependency_overrides[get_authenticated_context] = lambda: context
    try:
        response = TestClient(app).get("/api/v1/chats/00000000-0000-0000-0000-000000000001/messages")
    finally:
        app.dependency_overrides.pop(get_authenticated_context, None)

    assert response.status_code == 404
    assert queried_tables == ["chats"]


def test_developer_portal_shows_live_routes_and_migration_scope() -> None:
    response = TestClient(app).get("/")

    assert response.status_code == 200
    assert "DEVELOPER PORTAL" in response.text
    assert "/api/v1/me" in response.text
    assert "Cakupan tiga aplikasi" in response.text
    assert "API PARSIAL" in response.text


def test_openapi_exposes_explicit_admin_auth_routes_only() -> None:
    paths = TestClient(app).get("/openapi.json").json()["paths"]

    assert paths["/api/v1/admin/auth/login"].keys() == {"post"}
    assert paths["/api/v1/admin/auth/user"].keys() == {"get"}
    assert paths["/api/v1/admin/auth/logout"].keys() == {"post"}
    assert paths["/api/v1/me/profile"].keys() == {"get", "put", "patch"}
    assert paths["/api/v1/favorites/{kost_id}"].keys() == {"get", "post", "delete"}
    assert paths["/api/v1/admin/kosts"].keys() == {"get"}
    assert paths["/api/v1/admin/kosts/{kost_id}"].keys() == {"get"}
    assert paths["/api/v1/admin/users"].keys() == {"get"}
    assert paths["/api/v1/admin/users/{user_id}"].keys() == {"get"}
    assert paths["/api/v1/chats"].keys() == {"get"}
    assert paths["/api/v1/chats/{chat_id}"].keys() == {"get"}
    assert paths["/api/v1/chats/{chat_id}/messages"].keys() == {"get"}

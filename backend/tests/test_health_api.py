from app.main import _get_allowed_origins


def test_health_check_confirms_database_connection(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "aura-backend",
        "database": "connected",
    }


def test_tauri_desktop_origin_can_complete_login_preflight(client):
    response = client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": "http://tauri.localhost",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == (
        "http://tauri.localhost"
    )


def test_default_cors_origins_include_tauri_when_unset(monkeypatch):
    monkeypatch.delenv("CORS_ORIGINS", raising=False)

    assert "http://tauri.localhost" in _get_allowed_origins()


def test_production_cors_origins_allow_vite_desktop_dev(monkeypatch):
    from app import main

    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    monkeypatch.setattr(main, "is_production", True)

    origins = _get_allowed_origins()
    assert "http://tauri.localhost" in origins
    assert "http://localhost:5173" in origins


def test_empty_cors_origins_does_not_enable_fallback(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "")

    assert _get_allowed_origins() == []

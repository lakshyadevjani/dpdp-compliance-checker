from fastapi.testclient import TestClient
from main import app


def test_health():
    with TestClient(app) as client:
        assert client.get("/").json() == {"message": "DPDP Compliance API Running"}


def test_requires_session_and_valid_origin():
    with TestClient(app) as client:
        assert client.get("/reports-history").status_code == 401
        assert client.post("/auth/login", json={"demo": True}, headers={"Origin": "http://evil.example"}).status_code == 403
        result = client.post("/auth/login", json={"demo": True})
        assert result.status_code == 200
        assert "httponly" in result.headers["set-cookie"].lower()
        assert client.get("/auth/me").status_code == 200
        assert client.get("/reports-history").status_code == 200
        assert client.post("/auth/logout").status_code == 200
        assert client.get("/reports-history").status_code == 401


def test_cors_preflight():
    with TestClient(app) as client:
        response = client.options("/analyze-url", headers={
            "Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"
        })
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == "http://localhost:5173"

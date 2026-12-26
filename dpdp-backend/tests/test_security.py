import socket
from io import BytesIO
import numpy as np
import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas
from main import app
from api.auth import password_hash, verify_password
from core.config import settings
from services import crawler, scoring_engine
from services.documents import extract_policy, MAX_UPLOAD_BYTES, DocumentError


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/", "http://169.254.169.254/", "http://10.0.0.1/",
    "http://[::1]/", "http://[::ffff:127.0.0.1]/", "http://100.64.0.1/",
    "file:///etc/passwd", "http://user:password@example.com/", "http://example.com:8080/"
])
def test_crawler_blocks_nonpublic_targets(url):
    with pytest.raises(crawler.PolicyFetchError):
        crawler.validate_target(url)


def test_dns_mixed_answers_fail(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("1.1.1.1", 80)),
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 80)),
    ])
    with pytest.raises(crawler.PolicyFetchError):
        crawler.validate_target("http://test.example/")


def test_pins_validated_address_and_revalidates_redirect(monkeypatch):
    calls = []
    monkeypatch.setattr(socket, "getaddrinfo", lambda host, port, **k: [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1" if host == "private.example" else "1.1.1.1", port)),
    ])
    class Response:
        status = 302
        def getheader(self, name, default=None):
            return "http://private.example/" if name == "Location" else default
    class Connection:
        def __init__(self, host, port, ip, timeout):
            calls.append((host, ip))
        def request(self, *a, **k): pass
        def getresponse(self): return Response()
        def close(self): pass
    monkeypatch.setattr(crawler, "PinnedHTTPConnection", Connection)
    with pytest.raises(crawler.PolicyFetchError):
        crawler.fetch_privacy_policy("http://public.example/")
    assert calls == [("public.example", "1.1.1.1")]


def test_pdf_and_txt_extraction():
    policy = "We describe our processing purposes and allow review of personal data."
    pdf = BytesIO()
    c = canvas.Canvas(pdf)
    c.drawString(30, 740, policy)
    c.save()
    assert policy in extract_policy("policy.pdf", pdf.getvalue())
    assert extract_policy("policy.txt", policy.encode()) == policy
    for filename, content, status in [
        ("fake.pdf", policy.encode(), 415), ("bad.doc", policy.encode(), 415),
        ("large.txt", b"x" * (MAX_UPLOAD_BYTES + 1), 413),
    ]:
        with pytest.raises(DocumentError) as exc:
            extract_policy(filename, content)
        assert exc.value.status == status


def test_production_operator_cookie(monkeypatch):
    password = "test-only-strong-password"
    hashed = password_hash(password)
    assert verify_password(password, hashed) and not verify_password("incorrect", hashed)
    monkeypatch.setattr(settings, "MODE", "production")
    monkeypatch.setattr(settings, "ADMIN_USERNAME", "test-admin")
    monkeypatch.setattr(settings, "ADMIN_PASSWORD_HASH", hashed)
    with TestClient(app, base_url="https://testserver") as c:
        assert c.post("/auth/login", json={"demo": True}).status_code == 401
        response = c.post("/auth/login", json={"username": "test-admin", "password": password})
        assert response.status_code == 200
        assert "secure" in response.headers["set-cookie"].lower()
        assert c.get("/auth/me").status_code == 200
        c.post("/auth/logout")


class TestModel:
    def encode(self, items):
        return np.array([[1.0, 0.25] for _ in items])


def test_full_report_workflow(monkeypatch):
    monkeypatch.setattr(scoring_engine, "get_model", lambda: TestModel())
    policy = b"We explain personal data collection, consent, security safeguards and how to contact us."
    with TestClient(app) as client:
        assert client.post("/auth/login", json={"demo": True}).status_code == 200
        assert client.post("/analyze-url", json={"url": "http://127.0.0.1/"}).status_code == 400
        assert client.post("/analyze-policy", files={"file": ("bad.pdf", b"no pdf")}).status_code == 415
        assert client.post("/analyze-policy", files={"file": ("big.txt", b"x" * (MAX_UPLOAD_BYTES + 1))}).status_code == 413
        one = client.post("/analyze-policy", files={"file": ("=policy.txt", policy, "text/plain")})
        assert one.status_code == 200, one.text
        data = one.json()
        assert 0 <= data["overall_score"] <= 100
        assert data["checklist_count"] == 16 and len(data["explanations"]) == 16
        assert data["scored_count"] == 13
        assert sum(x["contextual"] for x in data["explanations"]) == 3
        assert "not a legal compliance determination" in data["disclaimer"]
        assert client.get(data["report_download_endpoint"]).content.startswith(b"%PDF")
        assert client.get("/" + data["graph_path"]).headers["content-type"] == "image/png"
        two = client.post("/analyze-policy", files={"file": ("another.txt", policy, "text/plain")})
        assert two.status_code == 200
        assert two.json()["report_id"] != data["report_id"]
        assert len(client.get("/history/").json()) >= 2
        assert "'=policy.txt" in client.get("/export-csv/").json()["content"]
        assert client.post("/auth/logout").status_code == 200
        assert client.get(data["report_download_endpoint"]).status_code == 401

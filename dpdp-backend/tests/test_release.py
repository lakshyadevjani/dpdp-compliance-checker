from datetime import datetime, timedelta, timezone
from pathlib import Path
import numpy as np
from fastapi.testclient import TestClient
from api import routes
from core.config import settings
from main import app
from database.db import SessionLocal
from models.compliance_model import ComplianceResult
from services.scoring_engine import analyze_compliance, load_clauses


def test_checklist_metadata():
    clauses = load_clauses()
    assert len(clauses) == 16
    assert len({x["title"] for x in clauses}) == len(clauses)
    assert sum(x["contextual"] for x in clauses) == 3


def test_production_disables_url_fetch(monkeypatch):
    monkeypatch.setattr(settings, "URL_FETCH_ENABLED", False)
    with TestClient(app) as c:
        assert c.post("/auth/login", json={"demo": True}).status_code == 200
        assert c.get("/auth/mode").json()["url_fetch_enabled"] is False
        assert c.post("/analyze-url", json={"url": "https://example.org/policy"}).status_code == 403


def test_expired_reports_and_clear(monkeypatch):
    from uuid import uuid4
    identifier = str(uuid4())
    folder = Path(settings.REPORT_DIR) / identifier
    folder.mkdir(parents=True)
    (folder/"report.pdf").write_bytes(b"test")
    with SessionLocal() as db:
        db.add(ComplianceResult(report_id=identifier, website_url="synthetic",
                                created_at=datetime.now(timezone.utc)-timedelta(hours=25)))
        db.commit()
    with TestClient(app) as c:
        assert c.post("/auth/login", json={"demo": True}).status_code == 200
        rows = c.get("/history/").json()
        assert all(r["report_id"] != identifier for r in rows)
        assert not folder.exists()
        assert c.post("/history/clear", json={}).status_code == 200
        assert c.get("/history/").json() == []


def test_analysis_concurrency():
    assert routes._analysis_lock.acquire(blocking=False)
    try:
        with TestClient(app) as c:
            assert c.post("/auth/login", json={"demo": True}).status_code == 200
            assert c.post("/analyze-policy", files={"file": ("policy.txt", b"A synthetic policy describes collection and processing of personal data.")}).status_code == 429
    finally:
        routes._analysis_lock.release()

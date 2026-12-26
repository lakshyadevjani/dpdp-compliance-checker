"""Authenticated, single-operator policy analysis and report access."""
import csv
import json
import shutil
from io import StringIO
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID, uuid4
from datetime import datetime, timedelta, timezone
from threading import Lock

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel

from api.auth import require_operator
from core.config import settings
from database.db import get_db
from models.compliance_model import ComplianceResult
from services.crawler import fetch_privacy_policy, PolicyFetchError
from services.documents import extract_policy, DocumentError, MAX_UPLOAD_BYTES
from services.scoring_engine import analyze_compliance
from services.report_generator import generate_pdf_report

router = APIRouter(dependencies=[Depends(require_operator)])
_analysis_lock = Lock()


def public_label(url):
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.hostname or "", p.path, "", ""))[:300]


def prune_reports(db, reserve=0):
    cutoff = datetime.now(timezone.utc) - timedelta(hours=settings.REPORT_RETENTION_HOURS)
    old = db.query(ComplianceResult).order_by(ComplianceResult.id.desc()).all()
    removed = []
    for i, row in enumerate(old):
        created = row.created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        if created < cutoff or i >= settings.MAX_REPORTS - reserve:
            removed.append(row.report_id)
            db.delete(row)
    if removed:
        db.commit()
        for report_id in removed:
            try:
                folder = Path(settings.REPORT_DIR) / str(UUID(report_id))
            except (ValueError, TypeError):
                continue
            shutil.rmtree(folder, ignore_errors=True)


def analyze_and_save(text, source, db):
    if not _analysis_lock.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="An analysis is already running. Try again shortly.")
    try:
        prune_reports(db, reserve=1)
        return _analyze_and_save(text, source, db)
    finally:
        _analysis_lock.release()


def _analyze_and_save(text, source, db):
    report_id = str(uuid4())
    folder = Path(settings.REPORT_DIR) / report_id
    folder.mkdir(parents=True, exist_ok=False)
    try:
        result = analyze_compliance(text, folder / "chart.png")
        generate_pdf_report(result, source, folder / "report.pdf")
        record = ComplianceResult(
            report_id=report_id, website_url=source,
            compliance_percentage=result["overall_score"], risk_level=result["risk_level"],
            section_analysis=json.dumps(result["section_analysis"]),
            missing_clauses=json.dumps(result["missing_clauses"]),
        )
        db.add(record)
        db.commit()
    except ValueError as exc:
        db.rollback()
        shutil.rmtree(folder, ignore_errors=True)
        raise HTTPException(status_code=400, detail=str(exc)) from None
    except Exception:
        db.rollback()
        shutil.rmtree(folder, ignore_errors=True)
        raise HTTPException(status_code=503, detail="Analysis or report generation is unavailable.") from None
    result["graph_path"] = f"reports/{report_id}/chart"
    result["report_download_endpoint"] = f"/reports/{report_id}/pdf"
    result["report_id"] = report_id
    result["compliance_score"] = result["overall_score"]
    return result


@router.post("/analyze-policy")
async def analyze_policy(file: UploadFile = File(...), db: Session = Depends(get_db)):
    try:
        content = await file.read(MAX_UPLOAD_BYTES + 1)
        source = Path((file.filename or "policy.txt").replace("\\", "/")).name[:200]
        text = extract_policy(source, content)
    except DocumentError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from None
    finally:
        await file.close()
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(analyze_and_save, text, source, db)


def url_analysis(url, db):
    if not settings.URL_FETCH_ENABLED:
        raise HTTPException(status_code=403, detail="URL retrieval is disabled on this hosted instance; upload a TXT or PDF instead.")
    try:
        text = fetch_privacy_policy(url)
        label = public_label(url)
    except (PolicyFetchError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from None
    return analyze_and_save(text, label, db)


class URLRequest(BaseModel):
    url: str


@router.post("/analyze-url")
def analyze_url(data: URLRequest, db: Session = Depends(get_db)):
    return url_analysis(data.url, db)


@router.post("/check-compliance/")
def check_compliance(website_url: str = Form(...), db: Session = Depends(get_db)):
    return url_analysis(website_url, db)


def history_records(db):
    with _analysis_lock:
        prune_reports(db)
    records = db.query(ComplianceResult).order_by(ComplianceResult.id.desc()).limit(200).all()
    return [
        {"report_id": r.report_id, "filename": r.website_url, "url": r.website_url, "score": r.compliance_percentage,
         "compliance_score": r.compliance_percentage, "risk": r.risk_level, "risk_level": r.risk_level,
         "date": r.created_at.isoformat(), "report_download_endpoint": f"/reports/{r.report_id}/pdf"}
        for r in records
    ]


@router.get("/reports-history")
@router.get("/history/")
def history(db: Session = Depends(get_db)):
    return history_records(db)


def protect_csv(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


@router.get("/export-csv/")
def export_csv(db: Session = Depends(get_db)):
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["Source", "Policy alignment score", "Risk indicator", "Date"])
    for row in history_records(db):
        writer.writerow([protect_csv(row["filename"]), row["score"], row["risk"], row["date"]])
    return {"filename": "compliance-history.csv", "content": output.getvalue()}


def report_file(report_id, filename, media_type, db):
    with _analysis_lock:
        prune_reports(db)
    if db.query(ComplianceResult).filter_by(report_id=str(report_id)).first() is None:
        raise HTTPException(status_code=404, detail="Report not found.")
    path = Path(settings.REPORT_DIR) / str(report_id) / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Report not found.")
    return FileResponse(path, media_type=media_type, filename=filename if media_type == "application/pdf" else None,
                        headers={"Cache-Control": "private, no-store"})


@router.get("/reports/{report_id}/pdf")
def download_report(report_id: UUID, db: Session = Depends(get_db)):
    return report_file(report_id, "report.pdf", "application/pdf", db)


@router.get("/reports/{report_id}/chart")
def download_chart(report_id: UUID, db: Session = Depends(get_db)):
    return report_file(report_id, "chart.png", "image/png", db)


@router.get("/download-report")
def legacy_download(report_id: UUID, db: Session = Depends(get_db)):
    return download_report(report_id, db)

@router.post("/history/clear")
def clear_history(db: Session = Depends(get_db)):
    with _analysis_lock:
        rows = db.query(ComplianceResult).all()
        ids = [row.report_id for row in rows]
        for row in rows:
            db.delete(row)
        db.commit()
        for report_id in ids:
            try:
                shutil.rmtree(Path(settings.REPORT_DIR) / str(UUID(report_id)), ignore_errors=True)
            except (ValueError, TypeError):
                continue
    return {"deleted": len(ids)}

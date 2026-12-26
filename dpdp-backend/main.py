from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from api.auth import router as auth_router, require_operator, validate_auth_config
from api.routes import router as compliance_router
from core.config import settings
from database.db import engine, Base
from models.compliance_model import ComplianceResult
from services.documents import MAX_UPLOAD_BYTES

validate_auth_config()
Base.metadata.create_all(bind=engine)
app = FastAPI(title="DPDP Policy Review API", version="2.0",
              docs_url="/docs" if settings.MODE == "local" else None,
              redoc_url=None, openapi_url="/openapi.json" if settings.MODE == "local" else None)
prefix = "/api" if settings.FRONTEND_DIR else ""


@app.middleware("http")
async def request_limits(request: Request, call_next):
    length = request.headers.get("content-length")
    if length and (not length.isdecimal() or int(length) > MAX_UPLOAD_BYTES + 256 * 1024):
        return JSONResponse({"detail": "Request exceeds the upload limit."}, status_code=413)
    if settings.MODE == "production" and request.method == "POST" and length is None:
        return JSONResponse({"detail": "Content-Length required."}, status_code=411)
    # Reject anonymous scans before FastAPI parses or spools uploads.
    protected_posts = {prefix + p for p in ("/analyze-policy", "/analyze-url", "/check-compliance/")}
    if request.method == "POST" and request.url.path in protected_posts:
        try:
            require_operator(request)
        except HTTPException as exc:
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    if settings.MODE == "production":
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; connect-src 'self'; frame-ancestors 'none'; "
            "object-src 'none'; base-uri 'self'; form-action 'self'"
        )
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


app.add_middleware(CORSMiddleware, allow_origins=settings.ALLOWED_ORIGINS,
                   allow_credentials=True, allow_methods=["GET", "POST", "OPTIONS"],
                   allow_headers=["Content-Type"])
app.include_router(auth_router, prefix=prefix)
app.include_router(compliance_router, prefix=prefix)


@app.get(prefix + "/health")
def ready():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok"}


if settings.FRONTEND_DIR:
    root = Path(settings.FRONTEND_DIR).resolve()
    if not (root / "index.html").is_file():
        raise RuntimeError("Production frontend build is missing.")
    app.mount("/assets", StaticFiles(directory=root / "assets"), name="frontend-assets")

    @app.get("/")
    @app.get("/dashboard")
    @app.get("/upload")
    @app.get("/reports")
    @app.get("/history")
    def frontend():
        return FileResponse(root / "index.html")
else:
    @app.get("/")
    def health():
        return {"message": "DPDP Compliance API Running"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000)

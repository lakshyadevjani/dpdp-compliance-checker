from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.auth import router as auth_router, validate_auth_config
from api.routes import router as compliance_router
from core.config import settings
from database.db import engine, Base
from models.compliance_model import ComplianceResult
from services.documents import MAX_UPLOAD_BYTES

validate_auth_config()
Base.metadata.create_all(bind=engine)
app = FastAPI(title="DPDP Policy Review API", version="1.0",
              docs_url="/docs" if settings.MODE == "local" else None,
              redoc_url=None, openapi_url="/openapi.json" if settings.MODE == "local" else None)


@app.middleware("http")
async def request_limits(request: Request, call_next):
    length = request.headers.get("content-length")
    if length and (not length.isdecimal() or int(length) > MAX_UPLOAD_BYTES + 256 * 1024):
        return JSONResponse({"detail": "Request exceeds the upload limit."}, status_code=413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


app.add_middleware(CORSMiddleware, allow_origins=settings.ALLOWED_ORIGINS,
                   allow_credentials=True, allow_methods=["GET", "POST", "OPTIONS"],
                   allow_headers=["Content-Type"])
app.include_router(auth_router)
app.include_router(compliance_router)


@app.get("/")
def health():
    return {"message": "DPDP Compliance API Running"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000)

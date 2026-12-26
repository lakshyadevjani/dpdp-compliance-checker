import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    SIMILARITY_THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "35"))
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./dpdp_compliance.db")
    REPORT_DIR = os.getenv("REPORT_DIR", "reports")
    MODE = os.getenv("DPDP_MODE", "local").lower()
    FRONTEND_DIR = os.getenv("DPDP_FRONTEND_DIR", "")
    URL_FETCH_ENABLED = os.getenv("DPDP_ENABLE_URL_FETCH", "true" if MODE == "local" else "false").lower() == "true"
    REPORT_RETENTION_HOURS = 24
    MAX_REPORTS = 100
    ADMIN_USERNAME = os.getenv("DPDP_ADMIN_USERNAME", "")
    ADMIN_PASSWORD_HASH = os.getenv("DPDP_ADMIN_PASSWORD_HASH", "")
    ALLOWED_ORIGINS = [
        origin.strip() for origin in os.getenv(
            "DPDP_ALLOWED_ORIGINS",
            os.getenv("RENDER_EXTERNAL_URL", "http://localhost:5173,http://127.0.0.1:5173"),
        ).split(",") if origin.strip()
    ]


settings = Settings()

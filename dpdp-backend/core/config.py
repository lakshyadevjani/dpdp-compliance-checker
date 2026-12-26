import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    MODEL_NAME = os.getenv("MODEL_NAME", "all-MiniLM-L6-v2")
    SIMILARITY_THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", "35"))
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./dpdp_compliance.db")
    REPORT_DIR = os.getenv("REPORT_DIR", "reports")
    MODE = os.getenv("DPDP_MODE", "local").lower()
    ADMIN_USERNAME = os.getenv("DPDP_ADMIN_USERNAME", "")
    ADMIN_PASSWORD_HASH = os.getenv("DPDP_ADMIN_PASSWORD_HASH", "")
    ALLOWED_ORIGINS = [
        origin.strip() for origin in os.getenv(
            "DPDP_ALLOWED_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173",
        ).split(",") if origin.strip()
    ]


settings = Settings()

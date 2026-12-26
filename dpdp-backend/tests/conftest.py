import os
import tempfile
from pathlib import Path

_test_dir = tempfile.TemporaryDirectory(prefix="dpdp-test-")
os.environ["DPDP_MODE"] = "local"
os.environ["DATABASE_URL"] = "sqlite:///" + str(Path(_test_dir.name) / "tests.db")
os.environ["REPORT_DIR"] = str(Path(_test_dir.name) / "reports")
os.environ["DPDP_ALLOWED_ORIGINS"] = "http://localhost:5173"

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent


from pathlib import Path
import os


ONLYOFFICE_URL = os.getenv(
    "ONLYOFFICE_URL",
    "http://127.0.0.1:8000"
)


TEMP_DIR = Path(
    os.getenv(
        "TEMP_DIR",
        "/app/temp"
    )
)

UPLOAD_DIR = Path(
    os.getenv(
        "UPLOAD_DIR",
        "/app/files/uploads"
    )
)

OUTPUT_DIR = Path(
    os.getenv(
        "OUTPUT_DIR",
        "/app/files/output"
    )
)

MAX_UPLOAD_SIZE_MB = int(
    os.getenv(
        "MAX_UPLOAD_SIZE_MB",
        "200"
    )
)

CONVERT_TIMEOUT_CONNECT = int(
    os.getenv(
        "CONVERT_TIMEOUT_CONNECT",
        "60"
    )
)

CONVERT_TIMEOUT_READ = int(
    os.getenv(
        "CONVERT_TIMEOUT_READ",
        "1800"
    )
)

CONVERT_TIMEOUT_WRITE = int(
    os.getenv(
        "CONVERT_TIMEOUT_WRITE",
        "1800"
    )
)

CONVERT_TIMEOUT_POOL = int(
    os.getenv(
        "CONVERT_TIMEOUT_POOL",
        "1800"
    )
)

ENABLE_DOCX_NORMALIZATION = (
    os.getenv(
        "ENABLE_DOCX_NORMALIZATION",
        "true"
    ).lower() == "true"
)

ENABLE_XLSX_NORMALIZATION = (
    os.getenv(
        "ENABLE_XLSX_NORMALIZATION",
        "true"
    ).lower() == "true"
)

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
TEMP_DIR.mkdir(parents=True, exist_ok=True)
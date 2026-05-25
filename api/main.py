from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from api.routes.convert import router as convert_router
from api.config import (
    UPLOAD_DIR,
    OUTPUT_DIR,
    TEMP_DIR,
)
from fastapi.responses import FileResponse


app = FastAPI(
    title="PDF Converter API",
    version="1.0.0",
)


@app.get("/health")
async def health():
    return {
        "status": "ok"
    }

@app.get("/")
async def index():
    return FileResponse("/app/web/index.html")

app.mount(
    "/files/uploads",
    StaticFiles(directory=UPLOAD_DIR),
    name="uploads",
)

app.mount(
    "/files",
    StaticFiles(directory=TEMP_DIR),
    name="files",
)

app.include_router(convert_router)
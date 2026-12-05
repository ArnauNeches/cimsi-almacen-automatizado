import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from prometheus_client import make_asgi_app

from app.producer.routes import router

logging.getLogger("pika").setLevel(logging.WARNING)

WEB_DIR = Path(__file__).resolve().parent / "web"
app = FastAPI(title="Control del almacén automatizado")
app.include_router(router)
app.mount("/assets", StaticFiles(directory=WEB_DIR))
app.mount("/metrics", make_asgi_app())


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .repository import read_snapshot
from .routes import router
from .service import ExplorerService


@asynccontextmanager
async def lifespan(app):
    app.state.service = ExplorerService(*read_snapshot())
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=4)
app.include_router(router)
public = Path(__file__).resolve().parents[1] / "frontend" / "public"
app.mount("/", StaticFiles(directory=public, html=True))

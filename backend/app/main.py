from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.db.database import create_db_and_tables
from app.core.config import settings
from app.api.routes import (
    approvals,
    catalog,
    data,
    eval as eval_routes,
    knowledge,
    prompts,
    providers,
    runs,
    tasks,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_db_and_tables()
    yield


class APIKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if not settings.demo_api_key:
            return await call_next(request)
        if request.url.path == "/health":
            return await call_next(request)
        key = request.headers.get("X-Demo-Key") or request.query_params.get("key")
        if key != settings.demo_api_key:
            return JSONResponse(status_code=401, content={"detail": "Invalid or missing API key"})
        return await call_next(request)


app = FastAPI(
    title="Investment Research Copilot API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(APIKeyMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(tasks.router, prefix="/tasks", tags=["tasks"])
app.include_router(runs.router, prefix="/runs", tags=["runs"])
app.include_router(approvals.router, prefix="/approvals", tags=["approvals"])
app.include_router(prompts.router, prefix="/prompts", tags=["prompts"])
app.include_router(data.router, prefix="/data", tags=["data"])
app.include_router(catalog.router, prefix="/catalog", tags=["catalog"])
app.include_router(providers.router, prefix="/providers", tags=["providers"])
app.include_router(knowledge.router, prefix="/knowledge", tags=["knowledge"])
app.include_router(eval_routes.router, prefix="/eval", tags=["eval"])


@app.get("/health")
async def health():
    return {"status": "ok"}

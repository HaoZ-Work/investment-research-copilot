from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.db.database import create_db_and_tables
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


app = FastAPI(
    title="Investment Research Copilot API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
        "http://100.104.253.32:3001",
        "http://100.104.253.32:3002",
    ],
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

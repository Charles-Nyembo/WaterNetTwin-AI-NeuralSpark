"""WaterNetTwin-AI — API FastAPI (documentation Swagger : /docs)."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from backend.app.api import analysis, network, operations, simulation
from backend.app.core.config import CORS_ORIGINS, setup_logging
from backend.app.database.session import Base, SessionLocal, engine
from backend.app.services.ai_service import get_ai
from backend.app.services.network_service import seed_network

setup_logging()
log = logging.getLogger("api")


def init_db():
    from backend.app.models import models  # noqa: F401 - enregistre les tables
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_network(db)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    get_ai()
    yield


app = FastAPI(title="WaterNetTwin-AI API", version="1.0.0", lifespan=lifespan,
              description="Jumeau numérique d'un réseau municipal de distribution d'eau SIMULÉ (WNTR) : "
                          "surveillance, détection d'anomalies, localisation de fuites, risque, "
                          "priorisation et validation des interventions par l'opérateur.")
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])

for r in (network.router, simulation.router, analysis.monitoring, analysis.anomalies, analysis.leaks,
          analysis.maintenance, analysis.evaluation, operations.interventions, operations.twin_router):
    app.include_router(r)


@app.exception_handler(ValueError)
async def value_error(_: Request, exc: ValueError):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.get("/api/health", tags=["Santé"])
def health():
    with engine.connect() as c:
        c.execute(text("select 1"))
    return {"status": "ok", "database": "ok", "models": get_ai().clf_name}

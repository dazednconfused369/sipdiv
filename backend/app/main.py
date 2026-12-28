from contextlib import asynccontextmanager
import logging
from pathlib import Path

import joblib

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth, diversification, funds, market, portfolio, sip
from app.core.config import settings
from app.db.mongodb import close_mongo_connection, connect_to_mongo
from app.db.postgres import close_postgres_connection, init_postgres_models

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Primary location: app/ml/artifacts/; fallback: project root (where the file
    # may live during early development before being moved into the package).
    candidate_paths = [
        Path(__file__).resolve().parent / "ml" / "artifacts" / "sip_buy_date_model.joblib",
        Path(__file__).resolve().parent.parent.parent / "sip_buy_date_model.joblib",
    ]
    model_path = next((p for p in candidate_paths if p.is_file()), None)
    if model_path:
        app.state.sip_buy_date_model = joblib.load(model_path)
    else:
        # Graceful degradation: server starts, but /api/sip/date-recommendation returns 503
        app.state.sip_buy_date_model = None
    await connect_to_mongo()
    try:
        await init_postgres_models()
        app.state.postgres_available = True
    except Exception as exc:
        # Graceful degradation: server starts, but /api/funds endpoints return 503
        app.state.postgres_available = False
        logger.warning(
            "PostgreSQL unavailable (%s). Continuing startup; /api/funds endpoints will return 503 until PostgreSQL is running.",
            exc,
        )
    yield
    await close_postgres_connection()
    await close_mongo_connection()


app = FastAPI(
    title="Diversifi — Portfolio Diversification & Smart SIP Optimization Platform",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(portfolio.router)
app.include_router(diversification.router)
app.include_router(sip.router)
app.include_router(market.router)
app.include_router(funds.router)


@app.get("/api/health")
async def health_check():
    return {"status": "ok"}

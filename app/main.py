"""
CarbonWise AI — FastAPI Application Entry Point
"""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.api.routes import assessment, agents, research, evaluation, health
from app.evaluation.langsmith_client import configure_langsmith

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("CarbonWise AI starting up...")
    configure_langsmith()
    if settings.is_mock_mode:
        logger.warning("Running in MOCK MODE — LLM calls will return mock responses.")
    yield
    # Shutdown
    logger.info("CarbonWise AI shutting down.")


app = FastAPI(
    title="CarbonWise AI",
    description=(
        "Multi-Agent Carbon Footprint Estimator & Intelligent Sustainability Advisor. "
        "Demonstrates genuine Agentic AI: autonomous agents, LangGraph orchestration, "
        "Tavily research, LangSmith evaluation, and evidence-based recommendations."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s", request.url)
    return JSONResponse(
        status_code=500,
        content={"detail": str(exc), "path": str(request.url)},
    )


# Register routers
app.include_router(health.router, tags=["Health"])
app.include_router(assessment.router, tags=["Assessment"])
app.include_router(agents.router, tags=["Agents"])
app.include_router(research.router, tags=["Research"])
app.include_router(evaluation.router, tags=["Evaluation"])

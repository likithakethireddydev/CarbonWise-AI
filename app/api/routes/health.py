from fastapi import APIRouter
from app.config import settings

router = APIRouter()


@router.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "CarbonWise AI",
        "mock_mode": settings.is_mock_mode,
        "tavily_available": settings.tavily_available,
        "langsmith_available": settings.langsmith_available,
    }

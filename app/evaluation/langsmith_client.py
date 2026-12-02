"""LangSmith client setup and tracing helpers."""
import os
import logging
from app.config import settings

logger = logging.getLogger(__name__)


def configure_langsmith() -> bool:
    """Set LangSmith environment variables. Returns True if tracing is active."""
    if settings.langsmith_available:
        os.environ["LANGCHAIN_API_KEY"] = settings.langchain_api_key
        os.environ["LANGCHAIN_TRACING_V2"] = "true"
        os.environ["LANGCHAIN_PROJECT"] = settings.langchain_project
        logger.info("LangSmith tracing enabled for project: %s", settings.langchain_project)
        return True
    logger.info("LangSmith not configured — LOCAL_EVALUATION mode active.")
    return False

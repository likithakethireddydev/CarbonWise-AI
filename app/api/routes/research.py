"""Research / Tavily search endpoint."""
from fastapi import APIRouter
from pydantic import BaseModel
from app.tools.tavily_tool import search_sustainability_strategies

router = APIRouter(prefix="/api/v1/research")


class SearchRequest(BaseModel):
    query: str
    max_results: int = 3


@router.post("/search")
def research_search(req: SearchRequest):
    results = search_sustainability_strategies(req.query, max_results=req.max_results)
    return {"query": req.query, "results": results}

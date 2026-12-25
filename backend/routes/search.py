import time

from fastapi import APIRouter, HTTPException

from backend.models.record import SearchRequest, SearchResponse
from backend.services.knowledge_base import knowledge_base

router = APIRouter(prefix="/api", tags=["search"])


@router.post("/search", response_model=SearchResponse)
def search(request: SearchRequest):
    question = request.question.strip()
    if not question:
        knowledge_base.record_failure("empty_query")
        raise HTTPException(status_code=422, detail="Question cannot be empty.")
    started = time.perf_counter()
    try:
        sources = knowledge_base.search(question, request.top_k)
        answer, used_llm = knowledge_base.draft_answer(question, sources)
        latency_ms = (time.perf_counter() - started) * 1000
        knowledge_base.record_query(latency_ms)
        return SearchResponse(answer=answer, sources=sources, latency_ms=round(latency_ms, 2), used_llm=used_llm)
    except LookupError as error:
        knowledge_base.record_failure("no_results")
        raise HTTPException(status_code=404, detail=str(error)) from error
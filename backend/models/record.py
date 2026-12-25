from datetime import datetime
from pydantic import BaseModel, Field


class Source(BaseModel):
    document_id: str
    file_name: str
    section: str
    snippet: str
    score: float


class SearchRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=3, ge=1, le=10)


class SearchResponse(BaseModel):
    answer: str
    sources: list[Source]
    latency_ms: float
    used_llm: bool


class DocumentSummary(BaseModel):
    id: str
    file_name: str
    chunks: int
    updated_at: datetime


class DocumentContent(BaseModel):
    file_name: str
    content: str


class DocumentEditRequest(BaseModel):
    content: str = Field(min_length=1)


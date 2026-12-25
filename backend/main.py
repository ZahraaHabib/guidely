import logging

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.routes.documents import router as documents_router
from backend.routes.search import router as search_router
from backend.services.knowledge_base import knowledge_base

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(title="Guidely API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(documents_router)
app.include_router(search_router)


@app.get("/health")
def health():
    return {"status": "ok", "indexed_documents": len(knowledge_base.documents())}


@app.get("/metrics")
def metrics():
    return knowledge_base.metrics()

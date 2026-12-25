import hashlib
import json
import logging
import math
import os
import re
import time
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from backend.models.record import Source

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
SAMPLE_DOCS_DIR = DATA_DIR / "sample-docs"
INDEX_PATH = DATA_DIR / "index.json"
SUPPORTED_EXTENSIONS = {".txt", ".md"}


class KnowledgeBase:
    def __init__(self) -> None:
        self.records: list[dict] = []
        self.embedding_cache: dict[str, list[float]] = {}
        self.answer_cache: dict[str, str] = {}
        self.document_hashes: dict[str, str] = {}
        self.stats = {
            "queries_served": 0,
            "embedding_cache_hits": 0,
            "embeddings_generated": 0,
            "answer_cache_hits": 0,
            "failures": {},
            "latencies_ms": [],
        }
        self._load()

    def _load(self) -> None:
        if not INDEX_PATH.exists():
            return
        try:
            data = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
            self.records = data.get("records", [])
            self.embedding_cache = data.get("embedding_cache", {})
            self.document_hashes = data.get("document_hashes", {})
        except (OSError, json.JSONDecodeError) as error:
            logger.warning("Could not load index: %s", error)

    def _save(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        INDEX_PATH.write_text(
            json.dumps(
                {
                    "records": self.records,
                    "embedding_cache": self.embedding_cache,
                    "document_hashes": self.document_hashes,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    @staticmethod
    def _content_hash(content: str) -> str:
        return hashlib.sha256(content.encode("utf-8")).hexdigest()

    @staticmethod
    def _chunk_text(text: str, max_words: int = 180, overlap_words: int = 35) -> list[tuple[str, str]]:
        sections = re.split(r"(?m)^(#{1,3}\s+.+|[A-Z][A-Z &/-]{3,})\s*$", text)
        chunks: list[tuple[str, str]] = []
        heading = "Document"
        for section in sections:
            section = section.strip()
            if not section:
                continue
            if re.fullmatch(r"#{1,3}\s+.+|[A-Z][A-Z &/-]{3,}", section):
                heading = section.lstrip("#").strip().title()
                continue
            words = section.split()
            for start in range(0, len(words), max_words - overlap_words):
                content = " ".join(words[start : start + max_words])
                if content:
                    chunks.append((heading, content))
                if start + max_words >= len(words):
                    break
        return chunks

    def _embed(self, text: str) -> list[float]:
        text_hash = self._content_hash(text)
        if text_hash in self.embedding_cache:
            self.stats["embedding_cache_hits"] += 1
            return self.embedding_cache[text_hash]

        # A hashed bag-of-words embedding keeps local development functional without credentials.
        vector = np.zeros(384, dtype=np.float32)
        for token in re.findall(r"[a-z0-9]+", text.lower()):
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest, "big") % len(vector)
            vector[index] += 1
        norm = np.linalg.norm(vector)
        if norm:
            vector /= norm
        embedding = vector.tolist()
        self.embedding_cache[text_hash] = embedding
        self.stats["embeddings_generated"] += 1
        return embedding

    def index_document(self, file_name: str, content: str) -> dict:
        if not content.strip():
            raise ValueError("Document is empty.")
        document_hash = self._content_hash(content)
        if self.document_hashes.get(file_name) == document_hash:
            existing = [record for record in self.records if record["file_name"] == file_name]
            return {"file_name": file_name, "chunks": len(existing), "skipped": True}

        document_id = str(uuid.uuid5(uuid.NAMESPACE_URL, file_name))
        self.records = [record for record in self.records if record["file_name"] != file_name]
        self.answer_cache.clear()
        now = datetime.now(timezone.utc).isoformat()
        new_records = []
        for chunk_index, (section, chunk) in enumerate(self._chunk_text(content)):
            new_records.append(
                {
                    "id": f"{document_id}:{chunk_index}",
                    "document_id": document_id,
                    "file_name": file_name,
                    "section": section,
                    "text": chunk,
                    "embedding": self._embed(chunk),
                    "updated_at": now,
                }
            )
        if not new_records:
            raise ValueError("Document did not contain indexable text.")
        self.records.extend(new_records)
        self.document_hashes[file_name] = document_hash
        self._save()
        return {"file_name": file_name, "chunks": len(new_records), "skipped": False}

    def index_sample_documents(self) -> list[dict]:
        results = []
        for path in sorted(SAMPLE_DOCS_DIR.glob("*")):
            if path.suffix.lower() in SUPPORTED_EXTENSIONS:
                results.append(self.index_document(path.name, path.read_text(encoding="utf-8")))
        return results

    def get_document_text(self, file_name: str) -> str:
        chunks = [record["text"] for record in self.records if record["file_name"] == file_name]
        if not chunks:
            raise LookupError(f"No document named '{file_name}' is indexed.")
        return "\n\n".join(chunks)

    def update_document(self, file_name: str, content: str) -> dict:
        if not any(record["file_name"] == file_name for record in self.records):
            raise LookupError(f"No document named '{file_name}' is indexed.")
        # Force reindexing even if content is unchanged, since this is an explicit edit.
        self.document_hashes.pop(file_name, None)
        return self.index_document(file_name, content)

    def delete_document(self, file_name: str) -> None:
        if not any(record["file_name"] == file_name for record in self.records):
            raise LookupError(f"No document named '{file_name}' is indexed.")
        self.records = [record for record in self.records if record["file_name"] != file_name]
        self.document_hashes.pop(file_name, None)
        self.answer_cache.clear()
        self._save()

    def search(self, question: str, top_k: int) -> list[Source]:
        if not self.records:
            raise LookupError("No documents are indexed. Upload a document or index the sample corpus first.")
        query = np.array(self._embed(question), dtype=np.float32)
        scored = sorted(
            self.records,
            key=lambda record: float(np.dot(query, np.array(record["embedding"], dtype=np.float32))),
            reverse=True,
        )
        ranked = scored[:top_k]
        best_score = float(np.dot(query, np.array(ranked[0]["embedding"], dtype=np.float32))) if ranked else 0.0
        if not ranked or best_score <= 0:
            raise LookupError("No relevant results were found for this question.")
        return [
            Source(
                document_id=record["document_id"],
                file_name=record["file_name"],
                section=record["section"],
                snippet=record["text"][:500],
                score=round(float(np.dot(query, np.array(record["embedding"], dtype=np.float32))), 3),
            )
            for record in ranked
        ]

    def draft_answer(self, question: str, sources: list[Source]) -> tuple[str, bool]:
        answer_key = self._content_hash(
            question.strip().lower()
            + "\n"
            + "\n".join(f"{source.document_id}:{source.section}:{source.snippet}" for source in sources)
        )
        cached_answer = self.answer_cache.get(answer_key)
        if cached_answer:
            self.stats["answer_cache_hits"] += 1
            return cached_answer, True

        context = "\n\n".join(
            f"[{source.file_name} | {source.section}]\n{source.snippet}" for source in sources
        )

        openrouter_key = os.getenv("OPENROUTER_API_KEY")
        if openrouter_key:
            try:
                from openai import OpenAI

                response = OpenAI(
                    api_key=openrouter_key,
                    base_url="https://openrouter.ai/api/v1",
                ).chat.completions.create(
                    model=os.getenv("OPENROUTER_MODEL", "openrouter/free"),
                    messages=[
                        {"role": "system", "content": "Answer only from the supplied context. Be concise and cite source file names in brackets."},
                        {"role": "user", "content": f"Question: {question}\n\nContext:\n{context}"},
                    ],
                    max_tokens=180,
                    timeout=10,
                )
                answer = response.choices[0].message.content or ""
                if answer.strip():
                    if not any(source.file_name in answer for source in sources):
                        source = sources[0]
                        answer = f"{answer.strip()}\n\nSource: [{source.file_name} | {source.section}]"
                    answer = answer.strip()
                    self.answer_cache[answer_key] = answer
                    self.answer_cache = dict(list(self.answer_cache.items())[-200:])
                    return answer, True
            except Exception as error:
                logger.warning("OpenRouter answer generation failed; trying other fallbacks: %s", error)
                self.record_failure("openrouter_error")

        source = sources[0]
        return f"Based on {source.file_name}, {source.snippet} [{source.file_name}]", False

    def documents(self) -> list[dict]:
        grouped: dict[str, list[dict]] = {}
        for record in self.records:
            grouped.setdefault(record["file_name"], []).append(record)
        return [
            {"id": values[0]["document_id"], "file_name": name, "chunks": len(values), "updated_at": values[0]["updated_at"]}
            for name, values in sorted(grouped.items())
        ]

    def record_query(self, latency_ms: float) -> None:
        self.stats["queries_served"] += 1
        self.stats["latencies_ms"].append(latency_ms)
        self.stats["latencies_ms"] = self.stats["latencies_ms"][-200:]

    def record_failure(self, error_type: str) -> None:
        self.stats["failures"][error_type] = self.stats["failures"].get(error_type, 0) + 1

    def metrics(self) -> dict:
        latencies = sorted(self.stats["latencies_ms"])
        percentile_index = max(0, math.ceil(len(latencies) * 0.95) - 1)
        return {
            "documents": len(self.documents()),
            "chunks": len(self.records),
            "queries_served": self.stats["queries_served"],
            "embedding_cache_hits": self.stats["embedding_cache_hits"],
            "embeddings_generated": self.stats["embeddings_generated"],
            "answer_cache_hits": self.stats["answer_cache_hits"],
            "failure_counts": self.stats["failures"],
            "median_latency_ms": round(float(np.median(latencies)), 2) if latencies else None,
            "p95_latency_ms": round(latencies[percentile_index], 2) if latencies else None,
        }


knowledge_base = KnowledgeBase()
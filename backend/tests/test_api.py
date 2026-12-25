from fastapi.testclient import TestClient

from backend.main import app
from backend.services.knowledge_base import knowledge_base

client = TestClient(app)


def setup_module():
    knowledge_base.records.clear()
    knowledge_base.embedding_cache.clear()
    knowledge_base.document_hashes.clear()
    knowledge_base.index_document("leave-policy.txt", "LEAVE POLICY\nEmployees receive 20 paid vacation days each calendar year.")


def test_search_returns_cited_source():
    response = client.post("/api/search", json={"question": "How many vacation days do employees receive?"})
    assert response.status_code == 200
    body = response.json()
    assert body["sources"][0]["file_name"] == "leave-policy.txt"
    assert "leave-policy.txt" in body["answer"]


def test_empty_question_is_rejected():
    response = client.post("/api/search", json={"question": "   "})
    assert response.status_code == 422
    assert "empty" in response.json()["detail"].lower()


def test_document_can_be_read_edited_and_deleted():
    get_response = client.get("/api/documents/leave-policy.txt")
    assert get_response.status_code == 200
    assert "vacation" in get_response.json()["content"].lower()

    edit_response = client.put(
        "/api/documents/leave-policy.txt",
        json={"content": "LEAVE POLICY\nEmployees receive 25 paid vacation days each calendar year."},
    )
    assert edit_response.status_code == 200

    search_response = client.post("/api/search", json={"question": "How many vacation days do employees receive?"})
    assert "25" in search_response.json()["sources"][0]["snippet"]

    delete_response = client.delete("/api/documents/leave-policy.txt")
    assert delete_response.status_code == 204
    assert client.get("/api/documents/leave-policy.txt").status_code == 404


def test_missing_document_edit_returns_404():
    response = client.put("/api/documents/does-not-exist.txt", json={"content": "text"})
    assert response.status_code == 404


def test_unrelated_question_returns_no_results():
    knowledge_base.index_document("leave-policy.txt", "LEAVE POLICY\nEmployees receive 20 paid vacation days each calendar year.")
    response = client.post("/api/search", json={"question": "### %%% !!! ??? +++"})
    assert response.status_code == 404
    assert "no relevant results" in response.json()["detail"].lower()


def test_missing_openrouter_key_falls_back_to_extractive_answer(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    response = client.post("/api/search", json={"question": "How many vacation days do employees receive?"})
    assert response.status_code == 200
    assert response.json()["used_llm"] is False


def test_openrouter_answer_generation(monkeypatch):
    class FakeMessage:
        content = "Employees receive 20 vacation days."

    class FakeChoice:
        message = FakeMessage()

    class FakeCompletions:
        def create(self, **kwargs):
            assert kwargs["model"] == "test/model:free"
            return type("FakeResponse", (), {"choices": [FakeChoice()]})()

    class FakeClient:
        def __init__(self, **kwargs):
            assert kwargs["base_url"] == "https://openrouter.ai/api/v1"

        chat = type("FakeChat", (), {"completions": FakeCompletions()})()

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("OPENROUTER_MODEL", "test/model:free")
    monkeypatch.setattr("openai.OpenAI", FakeClient)
    response = client.post("/api/search", json={"question": "How many vacation days do employees receive?"})
    assert response.status_code == 200
    assert response.json()["used_llm"] is True
    assert "20 vacation days" in response.json()["answer"]


def test_repeated_openrouter_question_uses_answer_cache(monkeypatch):
    calls = 0

    class FakeMessage:
        content = "Employees receive 20 vacation days. [leave-policy.txt]"

    class FakeChoice:
        message = FakeMessage()

    class FakeCompletions:
        def create(self, **kwargs):
            nonlocal calls
            calls += 1
            return type("FakeResponse", (), {"choices": [FakeChoice()]})()

    class FakeClient:
        def __init__(self, **kwargs):
            self.chat = type("FakeChat", (), {"completions": FakeCompletions()})()

    knowledge_base.answer_cache.clear()
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setenv("OPENROUTER_MODEL", "test/model:free")
    monkeypatch.setattr("openai.OpenAI", FakeClient)
    first = client.post("/api/search", json={"question": "How many vacation days do employees receive?"})
    second = client.post("/api/search", json={"question": "How many vacation days do employees receive?"})
    assert first.status_code == 200
    assert second.status_code == 200
    assert calls == 1
    assert second.json()["used_llm"] is True
    assert "leave-policy.txt" in second.json()["answer"]
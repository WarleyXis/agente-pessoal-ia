from unittest.mock import Mock

import pytest
import requests
from fastapi.testclient import TestClient

from backend.api.app import app
from backend.core.config import settings
from backend.core.tool_router import relevant_domains
from backend.memory import store
from backend.rag import embeddings, ingest, vector_store
from backend.rag.chunking import split_into_chunks
from backend.tools import knowledge_tools
from backend.tools.knowledge_tools import SearchDocumentsTool

WORDS = ["reunião", "orçamento", "prazo"]


def fake_embed(texts):
    """Vetor simples: quantas vezes cada palavra conhecida aparece."""
    return [[1e-3 + text.lower().count(word) for word in WORDS] for text in texts]


@pytest.fixture
def base(tmp_path, monkeypatch):
    # Uma pasta chamada "data" reproduz o caminho padrão data/documentos.
    documents = tmp_path / "data" / "documentos"
    documents.mkdir(parents=True)
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "atlas.db")
    monkeypatch.setattr(vector_store, "DB_PATH", tmp_path / "knowledge.db")
    monkeypatch.setattr(settings, "documents_directory", str(documents))
    monkeypatch.setattr(settings, "notes_directory", str(tmp_path / "data" / "notas"))
    monkeypatch.setattr(ingest, "embed_texts", Mock(side_effect=fake_embed))
    monkeypatch.setattr(knowledge_tools, "embed_texts", fake_embed)
    return documents


def test_chunks_overlap_and_cover_the_text():
    text = "".join(str(i % 10) for i in range(1000))
    chunks = split_into_chunks(text, chunk_size=400, overlap=100)
    assert len(chunks) == 3
    assert chunks[0][-100:] == chunks[1][:100]
    assert chunks[0] + chunks[1][100:] + chunks[2][100:] == text
    assert split_into_chunks("   ") == []
    with pytest.raises(ValueError):
        split_into_chunks("abc", chunk_size=100, overlap=100)


def test_search_finds_the_relevant_document_and_note(base, tmp_path):
    (base / "equipe.txt").write_text("A reunião é na quarta-feira, às 14h.", encoding="utf-8")
    (base / "antigo.txt").write_bytes("O orçamento é do Carlos.".encode("cp1252"))
    notes = tmp_path / "data" / "notas"
    notes.mkdir()
    (notes / "Agenda.md").write_text("O prazo termina em 15 de dezembro.", encoding="utf-8")
    assert "Nenhum documento" in SearchDocumentsTool().execute("reunião")

    summary = ingest.ingest_configured_folders()
    assert sorted(summary["indexed"]) == ["Agenda.md", "antigo.txt", "equipe.txt"]
    first = SearchDocumentsTool().execute("quando é a reunião?").split("\n\n")[1]
    assert first == "[equipe.txt]\nA reunião é na quarta-feira, às 14h."
    assert "O orçamento é do Carlos." in SearchDocumentsTool().execute("orçamento").split("\n\n")[1]
    assert "15 de dezembro" in SearchDocumentsTool().execute("prazo").split("\n\n")[1]


def test_update_processes_only_changes_and_forgets_deleted_files(base):
    (base / "a.txt").write_text("prazo", encoding="utf-8")
    (base / "b.txt").write_text("reunião", encoding="utf-8")
    ingest.ingest_configured_folders()
    ingest.embed_texts.reset_mock()

    assert ingest.ingest_configured_folders()["unchanged"] == 2
    ingest.embed_texts.assert_not_called()

    (base / "a.txt").write_text("orçamento", encoding="utf-8")
    (base / "b.txt").unlink()
    summary = ingest.ingest_configured_folders()
    assert summary["indexed"] == ["a.txt"]
    assert summary["removed"] == ["b.txt"]
    result = SearchDocumentsTool().execute("reunião")
    assert "orçamento" in result
    assert "b.txt" not in result


def test_failed_embedding_keeps_the_previous_version(base):
    (base / "a.txt").write_text("prazo", encoding="utf-8")
    ingest.ingest_configured_folders()
    (base / "a.txt").write_text("orçamento", encoding="utf-8")
    ingest.embed_texts.side_effect = requests.ConnectionError
    with pytest.raises(requests.ConnectionError):
        ingest.ingest_configured_folders()
    assert "prazo" in SearchDocumentsTool().execute("prazo")


def test_changed_embedding_model_requires_new_index(base, monkeypatch):
    (base / "a.txt").write_text("prazo", encoding="utf-8")
    ingest.ingest_configured_folders()
    monkeypatch.setattr(settings, "ollama_embedding_model", "outro")
    assert "Nenhum documento" in SearchDocumentsTool().execute("prazo")
    assert ingest.ingest_configured_folders()["indexed"] == ["a.txt"]
    assert "prazo" in SearchDocumentsTool().execute("prazo")


def test_api_indexes_and_reports_unreadable_files(base):
    (base / "a.txt").write_text("prazo", encoding="utf-8")
    (base / "quebrado.pdf").write_bytes(b"isto nao e um PDF")
    (base / "vazio.txt").write_text(" ", encoding="utf-8")
    with TestClient(app) as client:
        assert client.get("/api/documents").json()["documents"] == []
        summary = client.post("/api/documents/index").json()
        assert summary["indexed"] == ["a.txt"]
        assert {item["name"] for item in summary["failed"]} == {"quebrado.pdf", "vazio.txt"}
        assert [item["name"] for item in client.get("/api/documents").json()["documents"]] == ["a.txt"]


def test_api_names_the_missing_embedding_model(base, monkeypatch):
    (base / "a.txt").write_text("prazo", encoding="utf-8")
    monkeypatch.setattr(ingest, "embed_texts", embeddings.embed_texts)
    response = requests.Response()
    response.status_code = 404
    response._content = b'{"error": "model \\"bge-m3\\" not found, try pulling it first"}'
    monkeypatch.setattr(embeddings.requests, "post", Mock(return_value=response))
    with TestClient(app) as client:
        result = client.post("/api/documents/index")
    assert result.status_code == 502
    assert "ollama pull bge-m3" in result.json()["detail"]


def test_router_offers_document_search():
    assert "knowledge" in relevant_domains("procure nos meus documentos quando é a reunião")
    assert "knowledge" in relevant_domains("o que dizem minhas anotações?")
    assert "knowledge" not in relevant_domains("abra a calculadora")

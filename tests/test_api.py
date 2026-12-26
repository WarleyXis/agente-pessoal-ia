# Testamos a API sem precisar realmente subir um servidor na porta
# 8000 — o TestClient do FastAPI simula as requisições diretamente.

from fastapi.testclient import TestClient

from backend.api.app import app
from backend.memory import store


def test_status_endpoint(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "atlas.db")
    with TestClient(app) as client:
        response = client.get("/api/status")
        assert response.status_code == 200
        assert response.json()["status"] == "online"
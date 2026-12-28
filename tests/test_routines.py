from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from backend.api import routines
from backend.api.app import app
from backend.memory import store

ARRIVAL = {
    "name": "Chegada em casa", "phrases": ["Cheguei", "tô em casa"],
    "steps": [{"type": "say", "text": "Bem-vindo de volta, senhor."}],
}
MONDAY = datetime(2026, 12, 28, 7, 5)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "atlas.db")
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def clock(monkeypatch):
    def set_now(moment):
        class Fixed(datetime):
            @classmethod
            def now(cls, tz=None):
                return moment
        monkeypatch.setattr(routines, "datetime", Fixed)
    return set_now


def match(client, text):
    found = client.post("/api/routines/match", json={"text": text}).json()["routine"]
    return found and found["name"]


@pytest.mark.parametrize("text", ["cheguei", "Atlas, cheguei!", "Ei Atlas, tô em casa.", "TO EM CASA", "Cheguei, Atlas"])
def test_phrase_starts_routine(client, text):
    assert client.post("/api/routines", json=ARRIVAL).status_code == 200
    assert match(client, text) == "Chegada em casa"


@pytest.mark.parametrize("text", ["cheguei a pensar que não", "atlas", "", "ainda não cheguei"])
def test_other_sentences_go_to_chat(client, text):
    client.post("/api/routines", json=ARRIVAL)
    assert match(client, text) is None


def test_disabled_routine_and_period_are_respected(client, clock):
    routine = client.post("/api/routines", json={**ARRIVAL, "days": [0], "start": "22:00", "end": "06:00"}).json()
    for moment, expected in [
        (datetime(2026, 12, 28, 23, 0), "Chegada em casa"),
        (datetime(2026, 12, 29, 5, 59), "Chegada em casa"),
        (datetime(2026, 12, 29, 6, 0), None),
        (datetime(2026, 12, 28, 5, 0), None),
        (datetime(2026, 12, 29, 23, 0), None),
    ]:
        clock(moment)
        assert match(client, "cheguei") == expected
    client.put(f"/api/routines/{routine['id']}", json={**ARRIVAL, "enabled": False})
    assert match(client, "cheguei") is None


def test_scheduled_routine_is_claimed_once_a_day(client, clock):
    client.post("/api/routines", json={**ARRIVAL, "at": "07:00", "days": [0, 1]})
    clock(MONDAY.replace(hour=6, minute=59))
    assert client.post("/api/routines/due", json={}).json() == []
    clock(MONDAY)
    assert len(client.post("/api/routines/due", json={}).json()) == 1
    assert client.post("/api/routines/due", json={}).json() == []
    clock(MONDAY.replace(day=29))
    assert len(client.post("/api/routines/due", json={}).json()) == 1
    clock(MONDAY.replace(day=30))
    assert client.post("/api/routines/due", json={}).json() == []


def test_late_opening_skips_schedule_and_runs_opening_routine(client, clock):
    client.post("/api/routines", json={**ARRIVAL, "at": "07:00"})
    client.post("/api/routines", json={**ARRIVAL, "name": "Abertura", "phrases": [], "on_open": True})
    clock(MONDAY.replace(hour=9))
    assert client.post("/api/routines/due", json={}).json() == []
    assert [item["name"] for item in client.post("/api/routines/due", json={"opened": True}).json()] == ["Abertura"]


def test_edit_keeps_history_and_delete_removes(client):
    key = client.post("/api/routines", json=ARRIVAL).json()["id"]
    assert client.post(f"/api/routines/{key}/ran").json()["last_run"]
    edited = client.put(f"/api/routines/{key}", json={**ARRIVAL, "name": "Voltei"}).json()
    assert edited["name"] == "Voltei" and edited["last_run"]
    assert client.delete(f"/api/routines/{key}").status_code == 200
    assert client.get("/api/routines").json() == []
    assert client.post(f"/api/routines/{key}/ran").status_code == 404


@pytest.mark.parametrize("change, status", [
    ({"steps": []}, 422),
    ({"phrases": ["!!!"]}, 422),
    ({"start": "08:00"}, 422),
    ({"at": "25:00"}, 422),
    ({"steps": [{"type": "app", "name": "cmd.exe"}]}, 422),
    ({"steps": [{"type": "wait", "seconds": 0}]}, 422),
    ({"phrases": ["chegueí"]}, 409),
])
def test_invalid_routines_are_refused(client, change, status):
    client.post("/api/routines", json=ARRIVAL)
    response = client.post("/api/routines", json={**ARRIVAL, "phrases": [], **change})
    assert response.status_code == status


def test_app_step_still_needs_approval(client):
    result = client.post("/api/actions", json={"tool": "open_application", "arguments": {"app_name": "paint"}}).json()
    assert result["approval"]["tool"] == "open_application"

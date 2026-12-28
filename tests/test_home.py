from unittest.mock import Mock

import pytest
import requests
from fastapi.testclient import TestClient

from backend.api.app import app
from backend.memory import store
from backend.tools.home_tools import ControlDeviceTool, HomeError

STATES = [
    {"entity_id": "light.escritorio", "state": "off", "attributes": {"friendly_name": "Escritório"}},
    {"entity_id": "switch.sala", "state": "on", "attributes": {"friendly_name": "Sala"}},
    {"entity_id": "lock.porta", "state": "locked", "attributes": {"friendly_name": "Porta"}},
]
LOGIN = {"url": "http://casa.local:8123/lovelace", "token": "segredo"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "atlas.db")
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def house(monkeypatch):
    call = Mock(return_value=Mock(status_code=200, json=lambda: STATES))
    monkeypatch.setattr("backend.tools.home_tools.requests.request", call)
    return call


def test_atlas_works_without_a_smart_home(client, house):
    assert client.get("/api/devices").json() == {"connected": False, "url": "", "devices": [], "error": ""}
    assert client.post("/api/devices/light.sala", json={"on": True}).status_code == 502
    house.assert_not_called()


def test_connects_lists_and_switches_devices(client, house):
    assert client.put("/api/home", json=LOGIN).json() == {"devices": 2}
    listing = client.get("/api/devices")
    assert [item["name"] for item in listing.json()["devices"]] == ["Escritório", "Sala"]
    assert "segredo" not in listing.text + client.get("/api/connections").text
    assert client.post("/api/devices/light.escritorio", json={"on": True}).status_code == 200
    method, url = house.call_args.args
    assert (method, url) == ("POST", "http://casa.local:8123/api/services/homeassistant/turn_on")
    assert house.call_args.kwargs["json"] == {"entity_id": "light.escritorio"}
    assert house.call_args.kwargs["allow_redirects"] is False
    assert client.post("/api/devices/lock.porta", json={"on": True}).status_code == 502
    client.delete("/api/home")
    assert client.get("/api/devices").json()["connected"] is False


@pytest.mark.parametrize("reply", [Mock(status_code=401), Mock(status_code=404), requests.ConnectionError()])
def test_failed_connection_is_not_saved(client, house, reply):
    house.side_effect = [reply]
    assert client.put("/api/home", json=LOGIN).status_code == 422
    assert client.get("/api/devices").json()["connected"] is False


def test_invalid_address_is_refused(client, house):
    for url in ["homeassistant.local", "ftp://casa", "http://", "http://casa:porta"]:
        assert client.put("/api/home", json={**LOGIN, "url": url}).status_code == 422
    house.assert_not_called()


def test_chat_tool_resolves_the_device_before_approval(client, house):
    tool = ControlDeviceTool()
    with pytest.raises(HomeError, match="não está conectado"):
        tool.approval_details({"device": "sala", "action": "ligar"})
    client.put("/api/home", json=LOGIN)
    assert tool.approval_details({"device": "escri", "action": "ligar"})["device"] == "Escritório"
    with pytest.raises(HomeError, match="Escritório, Sala"):
        tool.approval_details({"device": "varanda", "action": "ligar"})
    assert "Sala" in tool.execute("sala", "desligar")

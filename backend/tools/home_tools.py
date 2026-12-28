"""Optional smart home control through a local Home Assistant."""

import json
from contextlib import closing
from urllib.parse import urlsplit

import requests

from backend.memory import store
from backend.tools.base import RiskLevel, Tool

DEVICE_KINDS = {"light": "Luz", "switch": "Interruptor ou tomada", "fan": "Ventilador"}


class HomeError(ValueError):
    """A smart home failure whose message can be shown to the user."""


def init_home() -> None:
    with closing(store._get_connection()) as conn, conn:
        conn.execute("CREATE TABLE IF NOT EXISTS integrations (name TEXT PRIMARY KEY, document TEXT NOT NULL)")


def load_connection() -> dict | None:
    with closing(store._get_connection()) as conn:
        row = conn.execute("SELECT document FROM integrations WHERE name = 'home_assistant'").fetchone()
    return json.loads(row[0]) if row else None


def forget_connection() -> None:
    with closing(store._get_connection()) as conn, conn:
        conn.execute("DELETE FROM integrations WHERE name = 'home_assistant'")


def clean_url(url: str) -> str:
    try:
        parts = urlsplit(url.strip())
        valid = parts.scheme in {"http", "https"} and parts.hostname and parts.username is None
        _ = parts.port
    except ValueError:
        valid = False
    if not valid:
        raise HomeError("Use o endereço completo do Home Assistant, como http://homeassistant.local:8123.")
    return f"{parts.scheme}://{parts.netloc}"


def _request(connection: dict | None, method: str, path: str, body: dict | None = None):
    if connection is None:
        raise HomeError("O Home Assistant ainda não está conectado ao Atlas.")
    try:
        # Redirects stay off so the token only reaches the configured address.
        response = requests.request(
            method, connection["url"] + path, json=body, timeout=8, allow_redirects=False,
            headers={"Authorization": f"Bearer {connection['token']}"},
        )
    except (requests.RequestException, UnicodeError) as error:
        raise HomeError(f"Não consegui falar com o Home Assistant em {connection['url']}.") from error
    if response.status_code in {401, 403}:
        raise HomeError("O Home Assistant recusou o token. Gere outro e conecte novamente.")
    if response.status_code != 200:
        raise HomeError(f"O Home Assistant respondeu com o código {response.status_code}.")
    try:
        return response.json()
    except ValueError as error:
        raise HomeError("A resposta não parece ser do Home Assistant. Confira o endereço.") from error


def list_devices(connection: dict | None = None) -> list[dict]:
    states = _request(connection or load_connection(), "GET", "/api/states")
    if not isinstance(states, list):
        raise HomeError("A resposta não parece ser do Home Assistant. Confira o endereço.")
    devices = []
    for item in states:
        kind = item["entity_id"].split(".")[0]
        if kind in DEVICE_KINDS:
            devices.append({
                "id": item["entity_id"],
                "name": item.get("attributes", {}).get("friendly_name") or item["entity_id"],
                "kind": DEVICE_KINDS[kind],
                "state": item["state"],
            })
    return sorted(devices, key=lambda device: device["name"].casefold())


def save_connection(url: str, token: str) -> list[dict]:
    """Store the connection only after it answers."""
    connection = {"url": clean_url(url), "token": token.strip()}
    devices = list_devices(connection)
    with closing(store._get_connection()) as conn, conn:
        conn.execute(
            "INSERT OR REPLACE INTO integrations (name, document) VALUES ('home_assistant', ?)",
            (json.dumps(connection),),
        )
    return devices


def switch_device(entity_id: str, on: bool) -> None:
    if entity_id.split(".")[0] not in DEVICE_KINDS:
        raise HomeError("O Atlas controla apenas luzes, interruptores, tomadas e ventiladores.")
    _request(
        load_connection(), "POST", f"/api/services/homeassistant/turn_{'on' if on else 'off'}",
        {"entity_id": entity_id},
    )


class ControlDeviceTool(Tool):
    name = "control_device"
    domain = "home"
    risk_level = RiskLevel.MEDIUM
    description = "Liga ou desliga uma luz, tomada, interruptor ou ventilador da casa pelo nome."

    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "device": {"type": "string", "minLength": 1, "description": "Nome do aparelho, como 'Escritório'."},
                "action": {"enum": ["ligar", "desligar"]},
            },
            "required": ["device", "action"],
        }

    @staticmethod
    def find(name: str) -> dict:
        devices = list_devices()
        wanted = name.strip().casefold()
        found = [item for item in devices if wanted in {item["name"].casefold(), item["id"]}]
        found = found or [item for item in devices if wanted in item["name"].casefold()]
        if len(found) != 1:
            names = ", ".join(item["name"] for item in found or devices) or "nenhum"
            problem = "Há mais de um aparelho parecido" if found else "Aparelho não encontrado"
            raise HomeError(f"{problem}. Opções: {names}.")
        return found[0]

    def approval_details(self, arguments: dict) -> dict:
        return {**arguments, "device": self.find(arguments["device"])["name"]}

    def execute(self, device: str, action: str) -> str:
        try:
            found = self.find(device)
            switch_device(found["id"], action == "ligar")
        except HomeError as error:
            return str(error)
        return f"Comando de {action} enviado para {found['name']}."

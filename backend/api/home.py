from importlib.util import find_spec
from pathlib import Path
from typing import Annotated

import requests
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StrictBool, StringConstraints

from backend.core.config import settings
from backend.tools import home_tools

router = APIRouter(prefix="/api")


class HomeConnection(BaseModel):
    url: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    token: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class DeviceState(BaseModel):
    on: StrictBool


@router.get("/devices")
def get_devices() -> dict:
    connection = home_tools.load_connection()
    if connection is None:
        return {"connected": False, "url": "", "devices": [], "error": ""}
    try:
        return {"connected": True, "url": connection["url"], "devices": home_tools.list_devices(connection), "error": ""}
    except home_tools.HomeError as error:
        return {"connected": True, "url": connection["url"], "devices": [], "error": str(error)}


@router.put("/home")
def connect_home(body: HomeConnection) -> dict:
    try:
        return {"devices": len(home_tools.save_connection(body.url, body.token))}
    except home_tools.HomeError as error:
        raise HTTPException(422, str(error)) from error


@router.delete("/home")
def disconnect_home() -> dict:
    home_tools.forget_connection()
    return {"connected": False}


@router.post("/devices/{entity_id}")
def set_device(entity_id: str, body: DeviceState) -> dict:
    try:
        home_tools.switch_device(entity_id, body.on)
    except home_tools.HomeError as error:
        raise HTTPException(502, str(error)) from error
    return {"id": entity_id, "on": body.on}


def ollama_status() -> tuple[bool, str]:
    try:
        response = requests.get(f"{settings.ollama_base_url}/api/tags", timeout=3)
        response.raise_for_status()
        installed = {item["name"] for item in response.json()["models"]}
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return False, "Abra o Ollama para conversar com o Atlas"
    model = settings.ollama_model
    if model not in installed and f"{model}:latest" not in installed:
        return False, f"Falta o modelo: ollama pull {model}"
    return True, model


@router.get("/connections")
def get_connections() -> list[dict]:
    ollama, ollama_detail = ollama_status()
    voice = Path(settings.piper_voice).expanduser()
    speaking = find_spec("piper") is not None and voice.is_file()
    hearing = find_spec("faster_whisper") is not None
    home = home_tools.load_connection()
    return [
        {"id": "ollama", "name": "Ollama", "connected": ollama, "detail": ollama_detail},
        {"id": "voice", "name": "Voz do Atlas", "connected": speaking,
         "detail": voice.stem if speaking else "Execute InstalarAtlasDesktop.cmd para instalar a voz"},
        {"id": "hearing", "name": "Transcrição da fala", "connected": hearing,
         "detail": "Whisper local" if hearing else "Instale as dependências do requirements.txt"},
        {"id": "home", "name": "Home Assistant", "connected": home is not None,
         "detail": home["url"] if home else "Luzes, tomadas, interruptores e ventiladores"},
    ]

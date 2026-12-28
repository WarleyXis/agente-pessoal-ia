from importlib.util import find_spec
from pathlib import Path
from typing import Annotated, Literal

import requests
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StringConstraints

from backend.core import integrations
from backend.core.config import settings
from backend.core.integrations import IntegrationError
from backend.tools import calendar_tools, chrome_tools, file_tools, github_tools, home_tools

router = APIRouter(prefix="/api/connections")

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class CalendarAddress(BaseModel):
    url: Text


class GithubToken(BaseModel):
    token: Text


class Folders(BaseModel):
    folders: Annotated[list[Text], Field(max_length=20)]


def attempt(operation) -> dict:
    try:
        return {"detail": operation()}
    except IntegrationError as error:
        raise HTTPException(422, str(error)) from error


@router.put("/calendar")
def connect_calendar(body: CalendarAddress) -> dict:
    return attempt(lambda: calendar_tools.connect(body.url))


@router.put("/github")
def connect_github(body: GithubToken) -> dict:
    return attempt(lambda: github_tools.connect(body.token))


@router.put("/chrome")
def connect_chrome() -> dict:
    return attempt(lambda: f"Abas abertas: {chrome_tools.connect()}")


@router.get("/files")
def get_folders() -> dict:
    connection = integrations.load("files") or {"folders": []}
    return {**connection, "suggestions": file_tools.suggested_folders()}


@router.put("/files")
def choose_folders(body: Folders) -> dict:
    return {"folders": attempt(lambda: file_tools.save_folders(body.folders))["detail"]}


@router.delete("/{name}")
def disconnect(name: Literal["calendar", "github", "chrome", "files"]) -> dict:
    if name == "chrome":
        chrome_tools.forget()
    else:
        integrations.forget(name)
    return {"connected": False}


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


@router.get("")
def get_connections() -> list[dict]:
    ollama, ollama_detail = ollama_status()
    voice = Path(settings.piper_voice).expanduser()
    speaking = find_spec("piper") is not None and voice.is_file()
    hearing = find_spec("faster_whisper") is not None
    home = home_tools.load_connection()
    calendar = integrations.load("calendar")
    github = integrations.load("github")
    chrome = integrations.load("chrome")
    files = integrations.load("files")
    if chrome_tools.chrome.connected:
        chrome_detail = "Abas abertas e leitura de páginas"
    else:
        chrome_detail = "Liberado. O Chrome confirma no próximo pedido"
    return [
        {"id": "calendar", "name": "Agenda", "connected": calendar is not None,
         "detail": calendar["name"] if calendar else "Consultar e preparar compromissos"},
        {"id": "github", "name": "GitHub", "connected": github is not None,
         "detail": github["login"] if github else "Repositórios, pull requests, issues e commits"},
        {"id": "chrome", "name": "Chrome", "connected": chrome is not None,
         "detail": chrome_detail if chrome is not None else "Ver suas abas, ler páginas e abrir sites"},
        {"id": "files", "name": "Arquivos", "connected": files is not None,
         "detail": ", ".join(Path(item).name for item in files["folders"]) if files
         else "Procurar, ler e abrir arquivos das pastas que você escolher"},
        {"id": "ollama", "name": "Ollama", "connected": ollama, "detail": ollama_detail},
        {"id": "voice", "name": "Voz do Atlas", "connected": speaking,
         "detail": voice.stem if speaking else "Execute InstalarAtlasDesktop.cmd para instalar a voz"},
        {"id": "hearing", "name": "Transcrição da fala", "connected": hearing,
         "detail": "Whisper local" if hearing else "Instale as dependências do requirements.txt"},
        {"id": "home", "name": "Home Assistant", "connected": home is not None,
         "detail": home["url"] if home else "Luzes, tomadas, interruptores e ventiladores"},
    ]

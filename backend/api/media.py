import logging
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated

import requests
from fastapi import APIRouter, HTTPException, Query, Request, Response
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, StringConstraints
from starlette.concurrency import run_in_threadpool

from backend.core.config import settings
from backend.core.response_text import speech_text
from backend.memory.store import save_turn
from backend.tools.vision_tools import describe_image
from backend.voice.tts import synthesize_wav
from backend.voice.wake import addressed

router = APIRouter(prefix="/api")
logger = logging.getLogger(__name__)
MAX_MEDIA_BYTES = 5 * 1024 * 1024


async def read_media(request: Request, supported: set[str]) -> tuple[str, bytes]:
    media_type = request.headers.get("content-type", "").split(";")[0].strip()
    if media_type not in supported:
        raise HTTPException(415, "Formato de mídia indisponível.")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_MEDIA_BYTES:
            raise HTTPException(413, "A mídia excede 5 MB.")
        data.extend(chunk)
    if not data:
        raise HTTPException(422, "O arquivo de mídia está vazio.")
    return media_type, bytes(data)


def transcribe(audio: bytes, suffix: str, name: str = "") -> str:
    from backend.voice.stt import transcribe_audio

    with TemporaryDirectory(prefix="atlas-voice-") as directory:
        path = Path(directory) / f"recording.{suffix}"
        path.write_bytes(audio)
        return transcribe_audio(str(path), name)


@router.post("/transcribe")
async def post_transcription(request: Request) -> dict:
    formats = {"audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "mp4"}
    kind, audio = await read_media(request, set(formats))
    try:
        text = await run_in_threadpool(transcribe, audio, formats[kind])
    except (OSError, ValueError, TypeError, ImportError, RuntimeError) as error:
        raise HTTPException(502, "Não foi possível transcrever. Confira a gravação e o modelo Whisper local.") from error
    if not text:
        raise HTTPException(422, "Nenhuma fala foi reconhecida.")
    return {"text": text}


@router.post("/wake")
async def post_wake(request: Request, called: bool = False) -> dict:
    """Check a sentence from the open microphone.

    Speech that is not meant for the assistant is dropped here: it is not
    returned, logged or saved. After the name alone, `called` accepts the next
    sentence without it.
    """
    _, audio = await read_media(request, {"audio/wav"})
    try:
        text = await run_in_threadpool(transcribe, audio, "wav", settings.agent_name)
    except (OSError, ValueError, TypeError, ImportError, RuntimeError) as error:
        raise HTTPException(502, "Não foi possível transcrever. Confira o microfone e o modelo Whisper local.") from error
    command = addressed(text)
    if command is None and called and text:
        command = text
    return {"called": command is not None, "command": command or ""}


def inspect_image(image: bytes, question: str) -> str:
    try:
        with Image.open(BytesIO(image), formats=["PNG"]) as frame:
            if frame.width * frame.height > 1920 * 1080:
                raise ValueError
            frame.verify()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as error:
        raise HTTPException(422, "A captura PNG não é válida.") from error
    try:
        output = describe_image(image, question)
    except requests.Timeout as error:
        raise HTTPException(504, "O modelo visual local demorou demais.") from error
    except (requests.RequestException, KeyError, ValueError) as error:
        raise HTTPException(502, "Confira se o Ollama e o modelo visual configurado estão disponíveis.") from error
    save_turn(question, output)
    return output


@router.post("/vision")
async def post_vision(request: Request, question: str = Query(min_length=1, max_length=1000)) -> dict:
    _, image = await read_media(request, {"image/png"})
    return {"response": await run_in_threadpool(inspect_image, image, question)}


class SpeechRequest(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=3000)]


@router.post("/speak")
def speak(request: SpeechRequest) -> Response:
    try:
        audio = synthesize_wav(speech_text(request.text))
    except (FileNotFoundError, ImportError) as error:
        raise HTTPException(503, "Instale a voz local com InstalarAtlasDesktop.cmd e reinicie o Atlas.") from error
    except Exception as error:
        logger.exception("Falha na síntese Piper")
        raise HTTPException(502, "O Atlas não conseguiu gerar a resposta em áudio.") from error
    return Response(audio, media_type="audio/wav", headers={"Cache-Control": "no-store"})

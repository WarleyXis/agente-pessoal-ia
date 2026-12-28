"""Routines started by an exact phrase, a time of day or the panel opening.

The panel runs the steps, because speech and approvals happen there.
"""

import json
import re
import unicodedata
from contextlib import closing
from datetime import datetime, timedelta
from threading import Lock
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, StrictBool, StringConstraints

from backend.core.config import settings
from backend.memory import store

router = APIRouter(prefix="/api/routines")
# A scheduled routine is skipped if the panel opens long after its time.
SCHEDULE_GRACE = timedelta(minutes=10)
_lock = Lock()

Clock = Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]


def text(limit: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=limit)]


class DeviceStep(BaseModel):
    type: Literal["device"]
    entity_id: text(255)
    name: text(255)
    on: StrictBool


class WaitStep(BaseModel):
    type: Literal["wait"]
    seconds: int = Field(ge=1, le=600)


class SayStep(BaseModel):
    type: Literal["say"]
    text: text(500)


class AppStep(BaseModel):
    type: Literal["app"]
    name: Literal["bloco de notas", "calculadora", "paint"]


class CommandStep(BaseModel):
    type: Literal["command"]
    text: text(1000)


Step = Annotated[DeviceStep | WaitStep | SayStep | AppStep | CommandStep, Field(discriminator="type")]


class Routine(BaseModel):
    name: text(60)
    enabled: StrictBool = True
    phrases: list[text(120)] = Field(default=[], max_length=12)
    on_open: StrictBool = False
    at: Clock | None = None
    # Monday is 0, as in datetime.weekday().
    days: list[Annotated[int, Field(ge=0, le=6)]] = Field(default=[0, 1, 2, 3, 4, 5, 6], min_length=1, max_length=7)
    start: Clock | None = None
    end: Clock | None = None
    steps: list[Step] = Field(min_length=1, max_length=20)


class Spoken(BaseModel):
    text: Annotated[str, StringConstraints(max_length=12000)]


class DueRequest(BaseModel):
    opened: StrictBool = False


def init_routines() -> None:
    with closing(store._get_connection()) as conn, conn:
        conn.execute("CREATE TABLE IF NOT EXISTS routines (id TEXT PRIMARY KEY, document TEXT NOT NULL)")


def load_all() -> list[dict]:
    with closing(store._get_connection()) as conn:
        rows = conn.execute("SELECT id, document FROM routines ORDER BY rowid").fetchall()
    return [{"id": key, **json.loads(document)} for key, document in rows]


def find(key: str) -> dict:
    routine = next((item for item in load_all() if item["id"] == key), None)
    if routine is None:
        raise HTTPException(404, "Rotina não encontrada.")
    return routine


def write(routine: dict) -> dict:
    document = json.dumps({name: value for name, value in routine.items() if name != "id"})
    with closing(store._get_connection()) as conn, conn:
        conn.execute(
            "INSERT INTO routines (id, document) VALUES (?, ?) "
            "ON CONFLICT(id) DO UPDATE SET document = excluded.document",
            (routine["id"], document),
        )
    return routine


def plain(phrase: str) -> str:
    letters = unicodedata.normalize("NFKD", phrase.casefold())
    letters = "".join(char for char in letters if not unicodedata.combining(char))
    return " ".join(re.findall(r"\w+", letters))


def spoken_command(phrase: str) -> str:
    """Drop the assistant's name around a phrase, as in "Atlas, cheguei"."""
    command = plain(phrase)
    name = re.escape(plain(settings.agent_name))
    if not name:
        return command
    return re.sub(rf"^(?:(?:oi|ei|ola|ok) )?{name} (?=\w)|(?<=\w) {name}$", "", command)


def in_period(routine: dict, now: datetime) -> bool:
    start, end = routine["start"], routine["end"]
    clock = now.strftime("%H:%M")
    day = now.weekday()
    if start and end and start > end:
        # Overnight periods belong to the day on which they start.
        if clock < end:
            return (day - 1) % 7 in routine["days"]
        return clock >= start and day in routine["days"]
    return day in routine["days"] and (not start or clock >= start) and (not end or clock < end)


def is_due(routine: dict, now: datetime) -> bool:
    if not routine["at"] or now.weekday() not in routine["days"]:
        return False
    hour, minute = map(int, routine["at"].split(":"))
    scheduled = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return scheduled <= now < scheduled + SCHEDULE_GRACE and routine.get("fired") != now.date().isoformat()


def checked(body: Routine, key: str) -> dict:
    routine = body.model_dump()
    if bool(routine["start"]) != bool(routine["end"]) or (routine["start"] and routine["start"] == routine["end"]):
        raise HTTPException(422, "Informe dois horários diferentes para o início e o fim do período.")
    phrases = {spoken_command(phrase) for phrase in routine["phrases"]}
    if "" in phrases:
        raise HTTPException(422, "Cada frase precisa ter pelo menos uma palavra.")
    for other in load_all():
        repeated = phrases & {spoken_command(phrase) for phrase in other["phrases"]}
        if other["id"] != key and repeated:
            raise HTTPException(409, f"A frase \"{repeated.pop()}\" já é usada na rotina {other['name']}.")
    return routine


@router.get("")
def list_routines() -> list[dict]:
    return load_all()


@router.post("")
def create_routine(body: Routine) -> dict:
    with _lock:
        key = uuid4().hex
        return write({"id": key, **checked(body, key), "last_run": None})


@router.post("/match")
def match_routine(body: Spoken) -> dict:
    command = spoken_command(body.text)
    now = datetime.now()
    for routine in load_all():
        if routine["enabled"] and in_period(routine, now):
            if command in {spoken_command(phrase) for phrase in routine["phrases"]}:
                return {"routine": routine}
    return {"routine": None}


@router.post("/due")
def claim_due(body: DueRequest) -> list[dict]:
    """Return the routines to start now, each scheduled one only once a day."""
    now = datetime.now()
    claimed = []
    with _lock:
        for routine in load_all():
            if not routine["enabled"]:
                continue
            if is_due(routine, now):
                claimed.append(write({**routine, "fired": now.date().isoformat()}))
            elif body.opened and routine["on_open"] and in_period(routine, now):
                claimed.append(routine)
    return claimed


@router.put("/{key}")
def update_routine(key: str, body: Routine) -> dict:
    with _lock:
        previous = find(key)
        routine = {"id": key, **checked(body, key), "last_run": previous["last_run"]}
        if routine["at"] == previous["at"] and "fired" in previous:
            routine["fired"] = previous["fired"]
        return write(routine)


@router.post("/{key}/ran")
def record_run(key: str) -> dict:
    with _lock:
        return write({**find(key), "last_run": datetime.now().astimezone().isoformat(timespec="seconds")})


@router.delete("/{key}")
def delete_routine(key: str) -> dict:
    with _lock:
        find(key)
        with closing(store._get_connection()) as conn, conn:
            conn.execute("DELETE FROM routines WHERE id = ?", (key,))
    return {"deleted": key}

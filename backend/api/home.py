from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StrictBool, StringConstraints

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

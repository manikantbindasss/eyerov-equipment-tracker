"""FastAPI application for the EyeROV Equipment Tracker.

Serves:
- REST API endpoints under /api/* (auth + equipment CRUD)
- Live WebSocket stream at /ws/equipment
- Static frontend files at /
- Interactive API docs automatically generated at /docs
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import database
from .auth import create_access_token, decode_access_token, get_current_user, verify_password
from .schemas import (
    EquipmentCreate,
    EquipmentItem,
    EquipmentStatusUpdate,
    EquipmentUpdate,
    LoginRequest,
    LoginResponse,
    UserInfo,
)
from .ws_manager import ConnectionManager

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
ws_manager = ConnectionManager()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    database.init_db()
    yield


app = FastAPI(
    title="EyeROV Equipment Tracker API",
    description="Simple full-stack API to track ROV equipment with SQLite persistence, login, and live WebSocket updates.",
    version="1.0.0",
    lifespan=lifespan,
)


# --- Health Check ---
@app.get("/api/health", tags=["System"])
def health_check() -> dict:
    return {"status": "ok", "live_tabs": ws_manager.count}


# --- Authentication (Bonus) ---
@app.post("/api/login", response_model=LoginResponse, tags=["Auth"])
def login(payload: LoginRequest) -> LoginResponse:
    user = database.get_user_by_username(payload.username)
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )

    token = create_access_token(username=user["username"], role=user["role"])
    return LoginResponse(
        token=token,
        user=UserInfo(username=user["username"], role=user["role"]),
    )


@app.get("/api/me", response_model=UserInfo, tags=["Auth"])
def read_current_user(user: dict = Depends(get_current_user)) -> UserInfo:
    return UserInfo(username=user["username"], role=user["role"])


# --- Equipment CRUD API ---
@app.get("/api/equipment", response_model=list[EquipmentItem], tags=["Equipment"])
def list_items(
    status_filter: str | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
    _user: dict = Depends(get_current_user),
) -> list[dict]:
    return database.list_equipment(status_filter=status_filter, search=search)


@app.get("/api/equipment/{item_id}", response_model=EquipmentItem, tags=["Equipment"])
def get_item(item_id: int, _user: dict = Depends(get_current_user)) -> dict:
    item = database.get_equipment(item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Equipment item not found.")
    return item


@app.post("/api/equipment", response_model=EquipmentItem, status_code=201, tags=["Equipment"])
async def create_item(
    payload: EquipmentCreate,
    user: dict = Depends(get_current_user),
) -> dict:
    item = database.create_equipment(payload.name, payload.type, payload.status)
    await ws_manager.broadcast(
        {
            "event": "created",
            "item": item,
            "by": user["username"],
        }
    )
    return item


@app.put("/api/equipment/{item_id}", response_model=EquipmentItem, tags=["Equipment"])
async def edit_item(
    item_id: int,
    payload: EquipmentUpdate,
    user: dict = Depends(get_current_user),
) -> dict:
    existing = database.get_equipment(item_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Equipment item not found.")

    item = database.update_equipment(item_id, payload.name, payload.type, payload.status)
    await ws_manager.broadcast(
        {
            "event": "updated",
            "item": item,
            "previous_status": existing["status"],
            "by": user["username"],
        }
    )
    return item


@app.patch("/api/equipment/{item_id}/status", response_model=EquipmentItem, tags=["Equipment"])
async def change_item_status(
    item_id: int,
    payload: EquipmentStatusUpdate,
    user: dict = Depends(get_current_user),
) -> dict:
    existing = database.get_equipment(item_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Equipment item not found.")

    item = database.update_equipment_status(item_id, payload.status)
    await ws_manager.broadcast(
        {
            "event": "status_changed",
            "item": item,
            "previous_status": existing["status"],
            "by": user["username"],
        }
    )
    return item


@app.delete("/api/equipment/{item_id}", tags=["Equipment"])
async def delete_item(
    item_id: int,
    user: dict = Depends(get_current_user),
) -> dict:
    deleted = database.delete_equipment(item_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Equipment item not found.")

    await ws_manager.broadcast(
        {
            "event": "deleted",
            "item": deleted,
            "by": user["username"],
        }
    )
    return {"deleted": True, "id": item_id}


# --- Live WebSocket Updates ---
@app.websocket("/ws/equipment")
async def equipment_websocket(websocket: WebSocket) -> None:
    token = websocket.query_params.get("token", "")
    user = decode_access_token(token)
    if not user:
        await websocket.close(code=4401)
        return

    await ws_manager.connect(websocket)
    try:
        # Send initial confirmation with current active tab count
        await websocket.send_json(
            {"event": "connected", "live_tabs": ws_manager.count}
        )
        while True:
            # Keep socket alive; respond cleanly to optional client pings
            message = await websocket.receive_text()
            if message == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)


# --- Frontend Static Files ---
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")

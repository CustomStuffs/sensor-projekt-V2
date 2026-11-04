import asyncio
import json
import time
from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from api.models import (CommandRequest, CommandResponse, CommandListResponse, AckRequest,
                        AckResponse, CommandStatus)
from storage.database import get_db

router = APIRouter()

MAX_WAIT_S = 30

# Long-poll wake-ups: one Event per waiting GET /api/commands, grouped by device.
_waiters: dict[str, set[asyncio.Event]] = {}


def _notify(device_id: str):
    for ev in _waiters.pop(device_id, ()):
        ev.set()


async def _pending(db, device_id):
    async with db.execute(
        "SELECT id, action, duration_s, relay, params FROM commands"
        " WHERE device_id = ? AND acked_at IS NULL ORDER BY created_at ASC, id ASC",
        (device_id,)
    ) as cur:
        rows = await cur.fetchall()
    return [{**dict(r), "params": json.loads(r["params"]) if r["params"] else None} for r in rows]


@router.post("/api/commands", response_model=CommandResponse)
async def post_command(req: CommandRequest):
    db = await get_db()
    now = int(time.time())
    await db.execute(
        "INSERT INTO devices(id, last_seen) VALUES(?, ?)"
        " ON CONFLICT(id) DO NOTHING",
        (req.device_id, now)
    )
    async with db.execute(
        "INSERT INTO commands(device_id, action, duration_s, relay, params, created_at)"
        " VALUES(?, ?, ?, ?, ?, ?)",
        (req.device_id, req.action, req.duration_s, req.relay,
         json.dumps(req.params) if req.params is not None else None, now)
    ) as cur:
        cmd_id = cur.lastrowid
    await db.commit()
    _notify(req.device_id)
    return CommandResponse(id=cmd_id, queued=True)


@router.get("/api/commands", response_model=CommandListResponse)
async def get_commands(device_id: str, wait: int = Query(0, ge=0, le=MAX_WAIT_S)):
    """
    Pending commands for a device. With wait > 0 the request is held open (long poll)
    until a command arrives or wait seconds pass, so an always-online hub gets a
    dashboard click within about a second.
    """
    db = await get_db()
    await db.execute("UPDATE devices SET last_seen = ? WHERE id = ?", (int(time.time()), device_id))
    await db.commit()
    commands = await _pending(db, device_id)
    if not commands and wait:
        ev = asyncio.Event()
        _waiters.setdefault(device_id, set()).add(ev)
        try:
            await asyncio.wait_for(ev.wait(), wait)
        except asyncio.TimeoutError:
            pass
        finally:
            _waiters.get(device_id, set()).discard(ev)
        commands = await _pending(db, device_id)
    return CommandListResponse(commands=commands)


@router.get("/api/commands/{cmd_id}", response_model=CommandStatus)
async def get_command(cmd_id: int):
    """Dashboard polls this after a click: acked = the device carried it out."""
    db = await get_db()
    async with db.execute(
        "SELECT id, action, relay, acked_at, result FROM commands WHERE id = ?", (cmd_id,)
    ) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "unknown command")
    return CommandStatus(id=row["id"], action=row["action"], relay=row["relay"],
                         acked=row["acked_at"] is not None,
                         result=json.loads(row["result"]) if row["result"] else None)


@router.post("/api/commands/{cmd_id}/ack", response_model=AckResponse)
async def ack_command(cmd_id: int, body: Optional[AckRequest] = None):
    db = await get_db()
    now = int(time.time())
    result = body.result if body else None
    await db.execute(
        "UPDATE commands SET acked_at = ?, result = ? WHERE id = ?",
        (now, json.dumps(result) if result is not None else None, cmd_id)
    )
    await db.commit()
    return AckResponse(ok=True)

"""API tests: long-poll commands, command results, calibration commands, time sync.
Run: cd server && pip install -r requirements-dev.txt && pytest
"""

import time

import anyio
import httpx
import pytest

from api.main import app
from storage import database


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "_DB_PATH", str(tmp_path / "test.db"))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        yield c
    await database.close_db()


pytestmark = pytest.mark.anyio


async def test_time_sync_sends_utc_offset(client):
    r = await client.post("/api/time", json={"device_id": "hub", "uptime_ms": 1})
    cfg = r.json()["config"]
    assert cfg["utc_offset_s"] == time.localtime().tm_gmtoff
    assert cfg["relay_schedule"] == []


async def test_get_commands_without_wait_returns_at_once(client):
    t0 = time.monotonic()
    r = await client.get("/api/commands", params={"device_id": "hub"})
    assert r.json() == {"commands": []}
    assert time.monotonic() - t0 < 1


async def test_long_poll_times_out_empty(client):
    t0 = time.monotonic()
    r = await client.get("/api/commands", params={"device_id": "hub", "wait": 1})
    assert r.json() == {"commands": []}
    assert 0.9 < time.monotonic() - t0 < 3


async def test_long_poll_wakes_on_new_command(client):
    got = {}

    async def poll():
        t0 = time.monotonic()
        r = await client.get("/api/commands", params={"device_id": "hub", "wait": 20})
        got["cmds"], got["dt"] = r.json()["commands"], time.monotonic() - t0

    async with anyio.create_task_group() as tg:
        tg.start_soon(poll)
        await anyio.sleep(0.3)
        r = await client.post("/api/commands", json={"device_id": "hub", "action": "relay_on",
                                                     "duration_s": 60, "relay": 2})
        assert r.json()["queued"]
    assert got["dt"] < 5
    assert got["cmds"][0]["action"] == "relay_on" and got["cmds"][0]["relay"] == 2


async def test_long_poll_other_device_not_woken(client):
    async def poll():
        r = await client.get("/api/commands", params={"device_id": "a", "wait": 1})
        assert r.json()["commands"] == []

    async with anyio.create_task_group() as tg:
        tg.start_soon(poll)
        await anyio.sleep(0.2)
        await client.post("/api/commands", json={"device_id": "b", "action": "relay_off"})


async def test_ack_with_result_and_status(client):
    r = await client.post("/api/commands", json={"device_id": "hub", "action": "read_raw",
                                                 "params": {"sensor": "ph"}})
    cid = r.json()["id"]
    st = (await client.get(f"/api/commands/{cid}")).json()
    assert st["acked"] is False and st["result"] is None

    cmds = (await client.get("/api/commands", params={"device_id": "hub"})).json()["commands"]
    assert cmds == [{"id": cid, "action": "read_raw", "duration_s": None, "relay": 1,
                     "params": {"sensor": "ph"}}]

    await client.post(f"/api/commands/{cid}/ack", json={"result": {"ok": True, "v": 1.652}})
    st = (await client.get(f"/api/commands/{cid}")).json()
    assert st["acked"] is True and st["result"] == {"ok": True, "v": 1.652}
    assert (await client.get("/api/commands", params={"device_id": "hub"})).json()["commands"] == []


async def test_ack_without_body_still_works(client):
    cid = (await client.post("/api/commands", json={"device_id": "hub", "action": "relay_on",
                                                    "duration_s": 5})).json()["id"]
    assert (await client.post(f"/api/commands/{cid}/ack")).json() == {"ok": True}
    assert (await client.get(f"/api/commands/{cid}")).json()["acked"] is True


async def test_unknown_command_404_and_bad_action_422(client):
    assert (await client.get("/api/commands/999")).status_code == 404
    r = await client.post("/api/commands", json={"device_id": "hub", "action": "explode"})
    assert r.status_code == 422


async def test_dashboard_command_does_not_mark_device_seen(client):
    await client.post("/api/time", json={"device_id": "hub", "uptime_ms": 1})
    seen = (await client.get("/api/devices")).json()["devices"][0]["last_seen"]
    await anyio.sleep(1.1)
    await client.post("/api/commands", json={"device_id": "hub", "action": "relay_off"})
    assert (await client.get("/api/devices")).json()["devices"][0]["last_seen"] == seen
    await client.get("/api/commands", params={"device_id": "hub"})
    assert (await client.get("/api/devices")).json()["devices"][0]["last_seen"] > seen

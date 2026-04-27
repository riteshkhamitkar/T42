"""End-to-end smoke test against a running backend on http://127.0.0.1:8000.

Verifies:
    1. POST /v1/tasks with idempotency (second call returns the same row)
    2. GET  /v1/tasks lists tasks
    3. GET  /v1/tasks/{id} returns the task
    4. The agent state machine STOP path produces 'cancelled' (no LLM call)

Note: APPROVE flow is intentionally not tested here because it requires a
working LLM API key. Run it manually after configuring OPENAI_API_KEY or
GEMINI_API_KEY.
"""

from __future__ import annotations

import asyncio
import json
import sys
import uuid
from urllib.request import Request, urlopen

import websockets

BASE = "http://127.0.0.1:8000"
WS_BASE = "ws://127.0.0.1:8000"


def http(method: str, path: str, body: dict | None = None, headers: dict | None = None) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = Request(BASE + path, data=data, method=method)
    req.add_header("content-type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    with urlopen(req, timeout=15) as r:
        return json.loads(r.read())


async def stop_flow_test(task_id: str, description: str) -> str:
    url = f"{WS_BASE}/v1/agent/connect?task_id={task_id}"
    final_status = "no-final"
    async with websockets.connect(url) as ws:
        await ws.send(json.dumps({"type": "init", "task_id": task_id, "description": description}))
        await ws.send(json.dumps({"type": "stop", "task_id": task_id}))

        async def reader():
            nonlocal final_status
            while True:
                raw = await ws.recv()
                msg = json.loads(raw)
                print("  <-", msg.get("type"), msg.get("phase") or msg.get("status") or "", "::", msg.get("message", "")[:80])
                if msg.get("type") == "final":
                    final_status = msg["status"]
                    return

        try:
            await asyncio.wait_for(reader(), timeout=15)
        except asyncio.TimeoutError:
            print("  ! timed out waiting for final message")
    return final_status


async def main() -> int:
    key = "smoke-" + uuid.uuid4().hex
    print("[1] POST /v1/tasks (idempotent)")
    a = http("POST", "/v1/tasks", {"description": "Smoke test task"}, {"Idempotency-Key": key})
    b = http("POST", "/v1/tasks", {"description": "Smoke test task"}, {"Idempotency-Key": key})
    print("   created:", a["id"], a["status"])
    assert a["id"] == b["id"], f"Idempotency failure: {a['id']} != {b['id']}"
    print("   idempotency OK (same id returned)")

    print("[2] GET /v1/tasks")
    tasks = http("GET", "/v1/tasks")
    assert any(t["id"] == a["id"] for t in tasks), "Created task missing from list"
    print(f"   list contains created task ({len(tasks)} total)")

    print("[3] GET /v1/tasks/{id}")
    fetched = http("GET", f"/v1/tasks/{a['id']}")
    assert fetched["id"] == a["id"]
    print("   fetch OK; status:", fetched["status"])

    print("[4] WebSocket: STOP flow (no LLM key needed)")
    final = await stop_flow_test(a["id"], a["description"])
    print("   final:", final)
    assert final == "cancelled", f"Expected cancelled, got {final}"

    print("[5] Verify task persisted as cancelled")
    final_task = http("GET", f"/v1/tasks/{a['id']}")
    print("   db status:", final_task["status"])
    assert final_task["status"] == "cancelled", final_task

    print("\nALL SMOKE TESTS PASSED")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except AssertionError as e:
        print("FAIL:", e, file=sys.stderr)
        sys.exit(1)

import asyncio
from typing import Any

import httpx


async def handle_echo(payload: dict[str, Any]) -> dict[str, Any]:
    return {"echo": payload}


async def handle_sleep(payload: dict[str, Any]) -> dict[str, Any]:
    seconds = float(payload.get("seconds", 1))
    await asyncio.sleep(seconds)
    return {"slept_seconds": seconds}


async def handle_fail(payload: dict[str, Any]) -> dict[str, Any]:
    message = payload.get("message", "intentional failure")
    raise RuntimeError(str(message))


async def handle_webhook(payload: dict[str, Any]) -> dict[str, Any]:
    url = payload["url"]
    body = payload.get("body", {})
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.post(url, json=body)
        response.raise_for_status()
        return {"status_code": response.status_code}


HANDLERS = {
    "echo": handle_echo,
    "sleep": handle_sleep,
    "fail": handle_fail,
    "webhook": handle_webhook,
}


async def execute_job(kind: str, payload: dict[str, Any]) -> dict[str, Any]:
    handler = HANDLERS.get(kind)
    if handler is None:
        raise ValueError(f"Unknown job kind: {kind}")
    return await handler(payload)

"""WebSocket client for Probable Markets — book updates and execution reports."""

import asyncio
import json
import sys
import time
from typing import Optional

WS_BASE = "wss://ws.probable.markets"
WS_MARKET_PATH = "/ws/market"
WS_USER_PATH = "/ws/user"
PING_INTERVAL = 10
RECONNECT_BASE_DELAY = 1
RECONNECT_MAX_DELAY = 30


def _print_event(event: dict, json_mode: bool):
    """Print a WebSocket event as JSON line."""
    if json_mode:
        print(json.dumps(event, default=str), flush=True)
    else:
        etype = event.get("type", event.get("event", "unknown"))
        print(f"[WS] {etype}: {json.dumps(event, default=str)}", flush=True)


async def _connect_and_stream(url: str, subscribe_msg: Optional[dict], duration: int,
                               json_mode: bool, on_event=None):
    """Connect to WebSocket, send subscription, stream events for duration seconds."""
    try:
        import websockets
    except ImportError:
        print("Error: 'websockets' package required. Install with: pip install websockets", file=sys.stderr)
        return

    deadline = time.time() + duration
    delay = RECONNECT_BASE_DELAY

    while time.time() < deadline:
        try:
            async with websockets.connect(url) as ws:
                delay = RECONNECT_BASE_DELAY  # Reset on successful connect

                if subscribe_msg:
                    await ws.send(json.dumps(subscribe_msg))

                # Ping task
                async def ping_loop():
                    while True:
                        await asyncio.sleep(PING_INTERVAL)
                        try:
                            await ws.send("PING")
                        except Exception:
                            break

                ping_task = asyncio.create_task(ping_loop())

                try:
                    while time.time() < deadline:
                        try:
                            msg = await asyncio.wait_for(ws.recv(), timeout=min(5, deadline - time.time()))
                        except asyncio.TimeoutError:
                            continue

                        if msg == "PONG" or msg == "pong":
                            continue

                        try:
                            event = json.loads(msg)
                        except json.JSONDecodeError:
                            event = {"raw": msg}

                        _print_event(event, json_mode)
                        if on_event:
                            on_event(event)
                finally:
                    ping_task.cancel()
                    try:
                        await ping_task
                    except asyncio.CancelledError:
                        pass

        except Exception as e:
            if time.time() >= deadline:
                break
            _print_event({"type": "reconnecting", "error": str(e), "delay": delay}, json_mode)
            await asyncio.sleep(delay)
            delay = min(delay * 2, RECONNECT_MAX_DELAY)


async def subscribe_book(token_id: str, duration: int = 60, json_mode: bool = False):
    """Subscribe to orderbook updates for a token."""
    url = f"{WS_BASE}{WS_MARKET_PATH}"
    sub_msg = {
        "assets_ids": [token_id],
        "type": "market",
    }
    _print_event({"type": "subscribing", "url": url, "token_id": token_id, "duration": duration}, json_mode)
    await _connect_and_stream(url, sub_msg, duration, json_mode)


async def subscribe_user(cfg, duration: int = 60, json_mode: bool = False):
    """Subscribe to user execution reports (authenticated)."""
    url = f"{WS_BASE}{WS_USER_PATH}"
    sub_msg = {
        "type": "user",
        "apiKey": cfg.api_key,
    }
    _print_event({"type": "subscribing", "url": url, "duration": duration}, json_mode)
    await _connect_and_stream(url, sub_msg, duration, json_mode)

# Probable Markets WebSocket Reference

## Endpoints

| Endpoint | URL | Auth |
|----------|-----|------|
| Market (book updates) | `wss://ws.probable.markets/ws/market` | Public |
| User (execution reports) | `wss://ws.probable.markets/ws/user` | API Key |

## Market WebSocket

### Subscribe

```json
{
  "assets_ids": ["<token_id>"],
  "type": "market"
}
```

### Events

**Book Update:**
```json
{
  "event": "book",
  "asset_id": "<token_id>",
  "bids": [{"price": "0.55", "size": "1000"}],
  "asks": [{"price": "0.56", "size": "500"}],
  "timestamp": 1709571600
}
```

**Trade:**
```json
{
  "event": "trade",
  "asset_id": "<token_id>",
  "price": "0.55",
  "size": "100",
  "side": "BUY",
  "timestamp": 1709571600
}
```

## User WebSocket

### Subscribe

```json
{
  "type": "user",
  "apiKey": "<api_key>"
}
```

### Events

**Execution Report:**
```json
{
  "event": "executionReport",
  "order_id": "abc123",
  "market_id": 42,
  "status": "filled",
  "side": "BUY",
  "price": "0.55",
  "filled_amount": "100",
  "remaining_amount": "0",
  "timestamp": 1709571600
}
```

**Order Update:**
```json
{
  "event": "orderUpdate",
  "order_id": "abc123",
  "status": "cancelled",
  "timestamp": 1709571600
}
```

## Protocol

- **Heartbeat:** Send `PING` every 10 seconds, expect `PONG` reply
- **Reconnect:** Auto-reconnect with exponential backoff (1s → 30s max)
- **Encoding:** All messages are JSON-encoded UTF-8 strings
- **Duration:** CLI streams for `--duration N` seconds (default 60)

## CLI Usage

```bash
# Stream orderbook for a token (60 seconds)
python3 scripts/prob.py ws book <token_id> --duration 60 --json

# Stream execution reports (authenticated)
python3 scripts/prob.py ws user --duration 120 --json
```

Output is newline-delimited JSON (JSONL), one event per line.

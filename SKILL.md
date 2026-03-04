---
name: probable-trader
description: >
  Trade prediction markets on Probable Markets (BSC). Onboard wallets,
  discover markets, view orderbooks, place/cancel limit and market orders,
  track positions and trades, stream real-time data via WebSocket,
  and generate audit reports.
triggers:
  - probable
  - prediction market
  - probable markets
  - place order prediction
  - orderbook BSC
  - conditional tokens
  - prediction trading
metadata:
  openclaw:
    requires:
      env:
        - PROB_API_KEY
        - PROB_RPC_URL
        - PROB_PRIVATE_KEY
        - PROB_MULTI_SIG_ADDR
      bins:
        - python3
    primaryEnv: PROB_API_KEY
---

# Probable Markets Trading Skill

Trade prediction markets on Probable Markets (BSC chain). This skill wraps the `opinion_clob_sdk` Python SDK to provide a safe, auditable CLI for agents.

## Prerequisites

1. **Environment variables** must be set (or `.probable/config.json` configured):
   - `PROB_API_KEY` — API key from Probable Markets
   - `PROB_RPC_URL` — BSC RPC endpoint (e.g. `https://bsc-dataseed.binance.org`)
   - `PROB_PRIVATE_KEY` — EOA private key for signing
   - `PROB_MULTI_SIG_ADDR` — Gnosis Safe proxy wallet address
   - `PROB_HOST` (optional, default `https://api.probable.markets`)
   - `PROB_CHAIN_ID` (optional, default `56`)

2. **Python 3.10+** with `opinion_clob_sdk` installed

3. Run `python3 scripts/prob.py doctor --json` to verify connectivity

## Safety Model

- **Default dry-run**: Any on-chain transaction or order placement requires `--confirm` flag
- **Secret masking**: Private keys and secrets are never printed in output
- **Audit logging**: Every action is logged to SQLite at `.probable/probable.db`
- **JSON envelope**: All output uses a standardized ActionResult format with `success`, `action`, `data`, `error`, `dry_run`, `request_id`, `timestamp`
- **Idempotent setup**: `setup` can be run multiple times safely

## Actions

### 0. Onboarding (API Key Generation)

Only needs `PROB_PRIVATE_KEY` — automatically generates API key via L1 EIP-712 auth:

```bash
# Auto-generate API key (saves to .probable/config.json)
python3 scripts/prob.py onboard --confirm --json
```

Flow: get nonce → EIP-712 sign → login → generate API key → save locally.

### 1. Setup & Health Check

```bash
# Health check — verify API connectivity and config
python3 scripts/prob.py doctor --json

# Initialize config directory
python3 scripts/prob.py config init

# Show current config (secrets masked)
python3 scripts/prob.py config show --json

# Enable trading approvals (on-chain, requires --confirm)
python3 scripts/prob.py setup --confirm --json
```

### 2. Market Discovery

```bash
# List markets
python3 scripts/prob.py market list --status activated --limit 20 --json

# Get market details (returns token IDs needed for orders)
python3 scripts/prob.py market get <market_id> --json

# Search markets by keyword
python3 scripts/prob.py market search "bitcoin" --json
```

### 3. Orderbook & Pricing

```bash
# Orderbook snapshot
python3 scripts/prob.py book <token_id> --json

# Latest price
python3 scripts/prob.py price <token_id> --json

# Price history
python3 scripts/prob.py history <token_id> --interval 1h --json

# Fee rates
python3 scripts/prob.py fee-rates <token_id> --json
```

### 4. Order Management

```bash
# Place limit buy (dry-run first, then --confirm)
python3 scripts/prob.py order place \
  --market-id <M> --token-id <T> \
  --side BUY --price 0.55 --amount 100 \
  --type limit --dry-run --json

python3 scripts/prob.py order place \
  --market-id <M> --token-id <T> \
  --side BUY --price 0.55 --amount 100 \
  --type limit --confirm --json

# Get order details
python3 scripts/prob.py order get <order_id> --json

# List my orders
python3 scripts/prob.py order list --market-id <M> --status pending --json

# Cancel order
python3 scripts/prob.py order cancel <order_id> --confirm --json

# Cancel all orders
python3 scripts/prob.py order cancel-all --market-id <M> --confirm --json
```

### 5. Positions & Trades

```bash
# My positions
python3 scripts/prob.py positions --market-id <M> --json

# My trades
python3 scripts/prob.py trades --market-id <M> --json

# My balances
python3 scripts/prob.py balance --json
```

### 6. On-Chain Operations

```bash
# Split collateral into outcome tokens
python3 scripts/prob.py split --market-id <M> --amount <wei> --confirm --json

# Merge outcome tokens back to collateral
python3 scripts/prob.py merge --market-id <M> --amount <wei> --confirm --json

# Redeem resolved market
python3 scripts/prob.py redeem --market-id <M> --confirm --json
```

### 7. Real-Time Streaming

```bash
# Stream orderbook updates (JSONL output)
python3 scripts/prob.py ws book <token_id> --duration 60 --json

# Stream execution reports (authenticated)
python3 scripts/prob.py ws user --duration 120 --json
```

### 8. Reports

```bash
# Daily trading report (markdown)
python3 scripts/prob.py report daily --format markdown

# Daily report as JSON
python3 scripts/prob.py report daily --format json --output report.json
```

## Output Format

Every command returns a JSON envelope:

```json
{
  "success": true,
  "action": "get_markets",
  "data": { ... },
  "error": null,
  "dry_run": false,
  "request_id": "a1b2c3d4e5f6",
  "timestamp": "2026-03-04T12:00:00+00:00"
}
```

See `schemas/action-output.schema.json` for the full schema.

## Error Handling

- All errors include `success: false` and an `error` string with `ExceptionType: message`
- Network errors include the original exception for diagnosis
- Missing config fields are reported by `doctor` with specific field names
- Orders without `--confirm` return `dry_run: true` with the intended parameters

## Key Contracts (BSC Mainnet)

| Contract | Address |
|----------|---------|
| ConditionalTokens | `0xAD1a38cEc043e70E83a3eC30443dB285ED10D774` |
| MultiSend | `0x998739BFdAAdde7C933B942a68053933098f9EDa` |
| FeeManager | `0xC9063Dc52dEEfb518E5b6634A6b8D624bc5d7c36` |

## Reference Files

- `references/api-reference.md` — Full REST API documentation
- `references/ws-reference.md` — WebSocket protocol and events
- `references/onboarding-guide.md` — Step-by-step setup workflow
- `schemas/` — JSON schemas for config, order intent, and output
- `examples/` — Example interactions and order intents

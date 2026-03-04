# Probable Markets REST API Reference

Base URL: `https://api.probable.markets`

## Public Endpoints (No Auth)

### Markets

| Method | Path | Description |
|--------|------|-------------|
| GET | `/markets` | List markets. Params: `topic_type` (0=binary, 1=categorical, 2=all), `page`, `limit` (1-20), `status` (activated/resolved), `sort_by` |
| GET | `/markets/{id}` | Get market details. Returns condition_id, outcomes, clobTokenIds |
| GET | `/markets/{id}/categorical` | Get categorical market details |

### Orderbook & Pricing

| Method | Path | Description |
|--------|------|-------------|
| GET | `/book/{token_id}` | Orderbook snapshot. Returns bids/asks arrays with price, size |
| GET | `/price/{token_id}` | Latest mid price |
| GET | `/prices-history/{token_id}` | Price history. Params: `interval` (1m/1h/1d/1w/max), `start_at`, `end_at` (unix seconds) |

### Tokens & Fees

| Method | Path | Description |
|--------|------|-------------|
| GET | `/quote-tokens` | Supported collateral tokens (USDT address + exchange address) |
| GET | `/fee-rates/{token_id}` | Fee rates from FeeManager contract. Returns maker_max_fee_rate, taker_max_fee_rate, enabled |

## Authenticated Endpoints (API Key + HMAC)

Authentication requires `PROB_API_KEY` header. Order signing uses EIP-712.

### Orders

| Method | Path | Description |
|--------|------|-------------|
| POST | `/orders` | Place order. Body: signed EIP-712 order + PlaceOrderDataInput fields |
| GET | `/orders/{id}` | Get order by ID |
| GET | `/orders/my` | My orders. Params: `market_id`, `status`, `limit`, `page` |
| DELETE | `/orders/{id}` | Cancel order |
| DELETE | `/orders/cancel-all` | Cancel all orders. Params: `market_id`, `side` |

### Positions & Trades

| Method | Path | Description |
|--------|------|-------------|
| GET | `/positions/my` | My positions. Params: `market_id`, `page`, `limit` |
| GET | `/trades/my` | My trade history. Params: `market_id`, `page`, `limit` (max 20) |
| GET | `/balances/my` | My token balances |

### User

| Method | Path | Description |
|--------|------|-------------|
| GET | `/auth/user` | Verify credentials, returns user info |

## On-Chain Operations (via SDK)

These call BSC smart contracts through the Gnosis Safe:

| Operation | Description | Contract |
|-----------|-------------|----------|
| `enable_trading()` | Approve USDT→CTF, USDT→Exchange, CTF→Exchange | Multiple |
| `split(market_id, amount)` | Split collateral into outcome tokens | ConditionalTokens `0xAD1a38cEc043e70E83a3eC30443dB285ED10D774` |
| `merge(market_id, amount)` | Merge outcome tokens back to collateral | ConditionalTokens |
| `redeem(market_id)` | Redeem resolved market positions | ConditionalTokens |

## Response Format

All CLI responses use the ActionResult envelope:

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

## Order Model

```
PlaceOrderDataInput:
  marketId: int          # Market/Topic ID
  tokenId: str           # CTF ERC1155 token ID
  side: 0 (BUY) | 1 (SELL)
  price: str             # "0.001" to "0.999"
  orderType: 1 (MARKET) | 2 (LIMIT)
  makerAmountInQuoteToken: str  # For BUY orders (amount in USDT)
  makerAmountInBaseToken: str   # For SELL orders (amount in outcome tokens)
```

## EIP-712 Signing

- Domain name: `"OPINION CTF Exchange"`
- Chain ID: 56 (BSC)
- Signature type: 2 (POLY_GNOSIS_SAFE)
- The SDK handles all signing automatically via `opinion_clob_sdk.Client`

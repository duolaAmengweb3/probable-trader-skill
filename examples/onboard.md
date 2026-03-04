# Example: Onboarding Conversation

This shows how an agent would use the probable-trader skill to set up a new wallet.

## Agent Interaction

**User:** Help me set up my Probable Markets account for trading.

**Agent:**

I'll walk you through the Probable Markets setup. Let me first check your configuration.

```bash
python3 scripts/prob.py doctor --json
```

```json
{
  "success": true,
  "action": "doctor",
  "data": {
    "config": {"ok": true, "missing": []},
    "host": "https://api.probable.markets",
    "chain_id": 56,
    "authenticated": true,
    "api_reachable": true,
    "quote_tokens": [...]
  }
}
```

Your configuration looks good. API is reachable and credentials are valid. Now let me enable trading by setting up the necessary token approvals:

```bash
python3 scripts/prob.py setup --confirm --json
```

```json
{
  "success": true,
  "action": "enable_trading",
  "data": ["0xabc...", "0xdef...", null]
}
```

Trading is now enabled. Your wallet has been approved for:
- USDT → ConditionalTokens contract
- USDT → Exchange contract
- ConditionalTokens → Exchange contract

Let me verify your balance:

```bash
python3 scripts/prob.py balance --json
```

You're all set! You can now browse markets and place orders.

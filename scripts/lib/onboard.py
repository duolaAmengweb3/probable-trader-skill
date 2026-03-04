"""Probable Markets onboarding: L1 auth, API key generation, credential storage.

Full flow:
  1. Get nonce from /public/api/v1/auth/nonce
  2. EIP-712 sign auth message (domain: "Prob", chain 56)
  3. Login at /public/api/v1/auth/login
  4. Generate API key at /public/api/v1/auth/api-key/{chainId} using L1 headers
  5. Store credentials in .probable/config.json
"""

import base64
import hashlib
import hmac as hmac_mod
import json
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import httpx
from eth_account import Account

from .config import CONFIG_DIR, CONFIG_FILE, ProbableConfig, load_config
from .safety import ActionResult


@dataclass
class ApiCreds:
    api_key: str
    api_secret: str
    api_passphrase: str


# ── EIP-712 Signing (ClobAuthDomain) ────────────────────────────

def _create_l1_headers(private_key: str, chain_id: int = 56, nonce: int = 0) -> dict:
    """Create L1 auth headers using ClobAuthDomain EIP-712 signing.

    Uses py_clob_client's proven signing logic with prob_* header names.
    """
    from py_clob_client.signer import Signer
    from py_clob_client.headers.headers import create_level_1_headers

    signer = Signer(private_key, chain_id)
    poly_headers = create_level_1_headers(signer, nonce=nonce)

    # Probable Markets uses prob_* headers (not POLY_*)
    return {
        "prob_address": poly_headers["POLY_ADDRESS"],
        "prob_signature": poly_headers["POLY_SIGNATURE"],
        "prob_timestamp": poly_headers["POLY_TIMESTAMP"],
        "prob_nonce": poly_headers["POLY_NONCE"],
    }


# ── HMAC Signing (for L2 auth) ───────────────────────────────────

def build_hmac_signature(secret: str, timestamp: str, method: str, request_path: str, body=None) -> str:
    """Build HMAC-SHA256 signature for L2 authenticated requests."""
    secret_bytes = base64.urlsafe_b64decode(secret)
    message = str(timestamp) + str(method) + str(request_path)
    if body:
        if isinstance(body, dict):
            message += json.dumps(body, separators=(",", ":"), ensure_ascii=False)
        else:
            message += str(body).replace("'", '"')
    h = hmac_mod.new(secret_bytes, message.encode("utf-8"), hashlib.sha256)
    return base64.urlsafe_b64encode(h.digest()).decode("utf-8")


# ── API Calls ────────────────────────────────────────────────────

def _api_url(host: str, path: str) -> str:
    return f"{host.rstrip('/')}{path}"


def get_nonce(host: str) -> dict:
    """Step 1: Get nonce from API."""
    url = _api_url(host, "/public/api/v1/auth/nonce")
    resp = httpx.get(url, timeout=15)
    resp.raise_for_status()
    return resp.json()


def generate_api_key(host: str, private_key: str, chain_id: int = 56) -> dict:
    """Generate L2 API key using L1 ClobAuth headers."""
    url = _api_url(host, f"/public/api/v1/auth/api-key/{chain_id}")
    headers = _create_l1_headers(private_key, chain_id, nonce=0)
    resp = httpx.post(url, headers=headers, timeout=15)
    resp.raise_for_status()
    return resp.json()


# ── Credential Storage ───────────────────────────────────────────

def save_creds(cfg: ProbableConfig, api_key: str, api_secret: str = "", api_passphrase: str = ""):
    """Save API credentials to .probable/config.json."""
    config_dir = Path(CONFIG_DIR)
    config_dir.mkdir(exist_ok=True)
    config_path = config_dir / CONFIG_FILE

    # Load existing or create new
    data = {}
    if config_path.exists():
        try:
            data = json.loads(config_path.read_text())
        except (json.JSONDecodeError, OSError):
            pass

    data["api_key"] = api_key
    if api_secret:
        data["api_secret"] = api_secret
    if api_passphrase:
        data["api_passphrase"] = api_passphrase
    data["host"] = cfg.host
    data["chain_id"] = cfg.chain_id
    if cfg.multi_sig_addr:
        data["multi_sig_addr"] = cfg.multi_sig_addr

    config_path.write_text(json.dumps(data, indent=2))
    return config_path


# ── Full Onboarding Orchestration ────────────────────────────────

def run_onboard(cfg: ProbableConfig) -> ActionResult:
    """Run complete onboarding: L1 ClobAuth sign → generate API key → save.

    Requires: PROB_PRIVATE_KEY set in config.
    """
    steps = {}

    if not cfg.private_key:
        return ActionResult(
            success=False, action="onboard",
            error="PROB_PRIVATE_KEY is required. Set it as env var or in .probable/config.json"
        )

    # Derive EOA address from private key
    try:
        acct = Account.from_key(cfg.private_key)
        eoa_address = acct.address
        steps["eoa_address"] = eoa_address
    except Exception as e:
        return ActionResult(success=False, action="onboard", error=f"Invalid private key: {e}")

    # Generate API key (one step: L1 ClobAuth headers → POST api-key)
    try:
        api_resp = generate_api_key(cfg.host, cfg.private_key, cfg.chain_id)
        api_key = api_resp.get("apiKey", "")
        api_secret = api_resp.get("secret", "")
        api_passphrase = api_resp.get("passphrase", "")

        if not api_key:
            return ActionResult(success=False, action="onboard",
                                error=f"API key not found in response: {api_resp}", data=steps)

        steps["api_key_generated"] = True
        steps["api_key_preview"] = api_key[:12] + "..."
    except Exception as e:
        return ActionResult(success=False, action="onboard", error=f"Failed to generate API key: {e}", data=steps)

    # Save credentials
    try:
        path = save_creds(cfg, api_key, api_secret, api_passphrase)
        steps["saved_to"] = str(path)
    except Exception as e:
        return ActionResult(success=False, action="onboard", error=f"Failed to save credentials: {e}", data=steps)

    steps["next_steps"] = [
        "Run: python3 scripts/prob.py doctor --json  (verify connectivity)",
        "Run: python3 scripts/prob.py setup --confirm  (approve tokens for trading)",
        "Run: python3 scripts/prob.py market list --json  (browse markets)",
    ]

    return ActionResult(success=True, action="onboard", data=steps)

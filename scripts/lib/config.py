"""Configuration loading for Probable Markets Skill.

Loads from environment variables and optional .probable/config.json.
Provides create_client() factory for opinion_clob_sdk.Client.
"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

DEFAULTS = {
    "host": "https://api.probable.markets",
    "chain_id": 56,
    "rpc_url": "",
    "api_key": "",
    "private_key": "",
    "multi_sig_addr": "",
}

CONFIG_DIR = ".probable"
CONFIG_FILE = "config.json"
DB_FILE = "probable.db"


@dataclass
class ProbableConfig:
    host: str = DEFAULTS["host"]
    api_key: str = ""
    api_secret: str = ""
    api_passphrase: str = ""
    chain_id: int = DEFAULTS["chain_id"]
    rpc_url: str = ""
    private_key: str = ""
    multi_sig_addr: str = ""

    @property
    def config_dir(self) -> Path:
        return Path(CONFIG_DIR)

    @property
    def db_path(self) -> Path:
        return self.config_dir / DB_FILE

    def is_authenticated(self) -> bool:
        return bool(self.api_key and self.private_key and self.multi_sig_addr)

    def validate(self) -> list[str]:
        """Return list of missing required fields for trading."""
        missing = []
        if not self.api_key:
            missing.append("PROB_API_KEY")
        if not self.rpc_url:
            missing.append("PROB_RPC_URL")
        if not self.private_key:
            missing.append("PROB_PRIVATE_KEY")
        if not self.multi_sig_addr:
            missing.append("PROB_MULTI_SIG_ADDR")
        return missing

    def to_dict(self, mask_secrets: bool = True) -> dict:
        d = {
            "host": self.host,
            "chain_id": self.chain_id,
            "rpc_url": self.rpc_url,
            "api_key": _mask(self.api_key) if mask_secrets else self.api_key,
            "api_secret": _mask(self.api_secret) if mask_secrets else self.api_secret,
            "api_passphrase": _mask(self.api_passphrase) if mask_secrets else self.api_passphrase,
            "private_key": _mask(self.private_key) if mask_secrets else self.private_key,
            "multi_sig_addr": self.multi_sig_addr,
        }
        return d


def _mask(val: str) -> str:
    if not val:
        return ""
    if len(val) <= 8:
        return "***"
    return val[:4] + "..." + val[-4:]


def load_config() -> ProbableConfig:
    """Load config from env vars, then overlay .probable/config.json if present."""
    cfg = ProbableConfig(
        host=os.environ.get("PROB_HOST", DEFAULTS["host"]),
        api_key=os.environ.get("PROB_API_KEY", ""),
        api_secret=os.environ.get("PROB_API_SECRET", ""),
        api_passphrase=os.environ.get("PROB_API_PASSPHRASE", ""),
        chain_id=int(os.environ.get("PROB_CHAIN_ID", str(DEFAULTS["chain_id"]))),
        rpc_url=os.environ.get("PROB_RPC_URL", ""),
        private_key=os.environ.get("PROB_PRIVATE_KEY", ""),
        multi_sig_addr=os.environ.get("PROB_MULTI_SIG_ADDR", ""),
    )

    config_path = Path(CONFIG_DIR) / CONFIG_FILE
    if config_path.exists():
        try:
            with open(config_path) as f:
                overrides = json.load(f)
            for key in ("host", "api_key", "api_secret", "api_passphrase",
                        "chain_id", "rpc_url", "private_key", "multi_sig_addr"):
                if key in overrides and overrides[key]:
                    setattr(cfg, key, overrides[key])
        except (json.JSONDecodeError, OSError):
            pass  # Ignore malformed config file

    return cfg


def init_config_dir() -> Path:
    """Create .probable/ directory and empty config.json if not exists."""
    config_dir = Path(CONFIG_DIR)
    config_dir.mkdir(exist_ok=True)
    config_path = config_dir / CONFIG_FILE
    if not config_path.exists():
        config_path.write_text(json.dumps({
            "host": DEFAULTS["host"],
            "chain_id": DEFAULTS["chain_id"],
            "rpc_url": "",
            "api_key": "",
            "private_key": "",
            "multi_sig_addr": "",
        }, indent=2))
    return config_dir


def create_client(cfg: Optional[ProbableConfig] = None):
    """Factory: instantiate opinion_clob_sdk.Client from config."""
    from opinion_clob_sdk import Client
    from hexbytes import HexBytes

    if cfg is None:
        cfg = load_config()

    kwargs = {
        "host": cfg.host,
        "chain_id": cfg.chain_id,
    }
    if cfg.api_key:
        kwargs["apikey"] = cfg.api_key
    if cfg.rpc_url:
        kwargs["rpc_url"] = cfg.rpc_url
    if cfg.private_key:
        kwargs["private_key"] = cfg.private_key
    if cfg.multi_sig_addr:
        kwargs["multi_sig_addr"] = cfg.multi_sig_addr

    return Client(**kwargs)

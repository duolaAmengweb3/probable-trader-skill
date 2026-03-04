"""SQLite audit log and local cache for Probable Markets Skill."""

import hashlib
import json
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


def _json_hash(obj: Any) -> str:
    """Deterministic JSON hash for audit logging."""
    raw = json.dumps(obj, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


class ProbableDB:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_tables()

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_tables(self):
        with self._conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    action TEXT NOT NULL,
                    request_hash TEXT,
                    response_hash TEXT,
                    success INTEGER NOT NULL,
                    details TEXT
                );

                CREATE TABLE IF NOT EXISTS markets_cache (
                    market_id INTEGER PRIMARY KEY,
                    data TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS orders_log (
                    order_id TEXT PRIMARY KEY,
                    market_id INTEGER,
                    token_id TEXT,
                    side TEXT,
                    price TEXT,
                    amount TEXT,
                    status TEXT,
                    created_at TEXT,
                    updated_at TEXT,
                    data TEXT
                );

                CREATE TABLE IF NOT EXISTS trades_log (
                    trade_id TEXT PRIMARY KEY,
                    order_id TEXT,
                    market_id INTEGER,
                    side TEXT,
                    price TEXT,
                    amount TEXT,
                    timestamp TEXT,
                    data TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_log(timestamp);
                CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_log(action);
                CREATE INDEX IF NOT EXISTS idx_orders_market ON orders_log(market_id);
                CREATE INDEX IF NOT EXISTS idx_trades_market ON trades_log(market_id);
            """)

    def log_action(self, action: str, request: Any, response: Any, success: bool, details: str = ""):
        """Write an audit log row."""
        now = datetime.now(timezone.utc).isoformat()
        req_hash = _json_hash(request) if request else None
        resp_hash = _json_hash(response) if response else None
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO audit_log (timestamp, action, request_hash, response_hash, success, details) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (now, action, req_hash, resp_hash, int(success), details),
            )

    def cache_market(self, market_id: int, data: dict):
        """Upsert market cache."""
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO markets_cache (market_id, data, updated_at) VALUES (?, ?, ?)",
                (market_id, json.dumps(data, default=str), now),
            )

    def get_cached_market(self, market_id: int, max_age_seconds: int = 300) -> Optional[dict]:
        """Get cached market data if fresh enough."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT data, updated_at FROM markets_cache WHERE market_id = ?",
                (market_id,),
            ).fetchone()
        if not row:
            return None
        updated = datetime.fromisoformat(row["updated_at"])
        age = (datetime.now(timezone.utc) - updated).total_seconds()
        if age > max_age_seconds:
            return None
        return json.loads(row["data"])

    def log_order(self, order_id: str, market_id: int, token_id: str, side: str,
                  price: str, amount: str, status: str, data: dict):
        """Upsert order record."""
        now = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO orders_log "
                "(order_id, market_id, token_id, side, price, amount, status, created_at, updated_at, data) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, COALESCE((SELECT created_at FROM orders_log WHERE order_id = ?), ?), ?, ?)",
                (order_id, market_id, token_id, side, price, amount, status, order_id, now, now,
                 json.dumps(data, default=str)),
            )

    def log_trade(self, trade_id: str, order_id: str, market_id: int, side: str,
                  price: str, amount: str, timestamp: str, data: dict):
        """Insert trade record."""
        with self._conn() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO trades_log "
                "(trade_id, order_id, market_id, side, price, amount, timestamp, data) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (trade_id, order_id, market_id, side, price, amount, timestamp,
                 json.dumps(data, default=str)),
            )

    def get_recent_trades(self, hours: int = 24) -> list[dict]:
        """Get trades from the past N hours."""
        cutoff = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM trades_log WHERE timestamp >= datetime(?, '-' || ? || ' hours') ORDER BY timestamp DESC",
                (cutoff, hours),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_recent_orders(self, hours: int = 24) -> list[dict]:
        """Get orders from the past N hours."""
        cutoff = datetime.now(timezone.utc).isoformat()
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM orders_log WHERE updated_at >= datetime(?, '-' || ? || ' hours') ORDER BY updated_at DESC",
                (cutoff, hours),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_audit_log(self, hours: int = 24, action: Optional[str] = None) -> list[dict]:
        """Get recent audit log entries."""
        cutoff = datetime.now(timezone.utc).isoformat()
        query = "SELECT * FROM audit_log WHERE timestamp >= datetime(?, '-' || ? || ' hours')"
        params: list = [cutoff, hours]
        if action:
            query += " AND action = ?"
            params.append(action)
        query += " ORDER BY timestamp DESC"
        with self._conn() as conn:
            rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]

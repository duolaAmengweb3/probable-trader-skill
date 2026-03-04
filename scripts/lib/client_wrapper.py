"""ProbableClient: wraps opinion_clob_sdk.Client with normalization, audit logging, and safety."""

import json
import traceback
from dataclasses import asdict
from typing import Any, Optional

from .config import ProbableConfig, create_client, load_config
from .db import ProbableDB
from .safety import ActionResult


def _normalize(obj: Any) -> Any:
    """Convert SDK response objects to plain dicts/lists."""
    if obj is None:
        return None
    if isinstance(obj, (str, int, float, bool)):
        return obj
    if isinstance(obj, (bytes, bytearray)):
        return "0x" + obj.hex()
    if isinstance(obj, dict):
        return {k: _normalize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_normalize(v) for v in obj]
    # Handle dataclasses
    if hasattr(obj, "__dataclass_fields__"):
        return {k: _normalize(v) for k, v in asdict(obj).items()}
    # Handle OpenAPI generated models (have to_dict or attribute_map)
    if hasattr(obj, "to_dict"):
        return _normalize(obj.to_dict())
    if hasattr(obj, "__dict__"):
        return {k: _normalize(v) for k, v in obj.__dict__.items() if not k.startswith("_")}
    return str(obj)


class ProbableClient:
    """High-level wrapper around opinion_clob_sdk.Client."""

    def __init__(self, cfg: Optional[ProbableConfig] = None, db: Optional[ProbableDB] = None):
        self.cfg = cfg or load_config()
        self.db = db
        self._sdk = None

    @property
    def sdk(self):
        if self._sdk is None:
            self._sdk = create_client(self.cfg)
        return self._sdk

    def _log(self, action: str, request: Any, response: Any, success: bool):
        if self.db:
            self.db.log_action(action, request, response, success)

    def _call(self, action: str, request_data: Any, fn, *args, **kwargs) -> ActionResult:
        """Execute an SDK call with error handling and audit logging."""
        try:
            raw = fn(*args, **kwargs)
            data = _normalize(raw)
            self._log(action, request_data, data, True)
            return ActionResult(success=True, action=action, data=data)
        except Exception as e:
            err = f"{type(e).__name__}: {e}"
            self._log(action, request_data, {"error": err}, False)
            return ActionResult(success=False, action=action, error=err)

    # --- Health / Info ---

    def doctor(self) -> ActionResult:
        """Health check: verify API connectivity and config."""
        checks = {}
        # Config check
        missing = self.cfg.validate()
        checks["config"] = {"ok": len(missing) == 0, "missing": missing}
        checks["host"] = self.cfg.host
        checks["chain_id"] = self.cfg.chain_id
        checks["authenticated"] = self.cfg.is_authenticated()

        # API connectivity
        try:
            qt = self.sdk.get_quote_tokens(use_cache=False)
            checks["api_reachable"] = True
            checks["quote_tokens"] = _normalize(qt)
        except Exception as e:
            checks["api_reachable"] = False
            checks["api_error"] = str(e)

        ok = checks.get("api_reachable", False)
        self._log("doctor", None, checks, ok)
        return ActionResult(success=ok, action="doctor", data=checks)

    # --- Market Data (Read-Only) ---

    def get_markets(self, topic_type=None, page: int = 1, limit: int = 20,
                    status=None, sort_by=None) -> ActionResult:
        from opinion_clob_sdk.sdk import TopicType, TopicStatusFilter, TopicSortType

        tt = TopicType.ALL
        if topic_type == "binary":
            tt = TopicType.BINARY
        elif topic_type == "categorical":
            tt = TopicType.CATEGORICAL

        sf = None
        if status == "activated":
            sf = TopicStatusFilter.ACTIVATED
        elif status == "resolved":
            sf = TopicStatusFilter.RESOLVED

        sb = None
        if sort_by:
            sort_map = {
                "time": TopicSortType.BY_TIME_DESC,
                "volume": TopicSortType.BY_VOLUME_DESC,
                "volume_24h": TopicSortType.BY_VOLUME_24H_DESC,
                "volume_7d": TopicSortType.BY_VOLUME_7D_DESC,
                "cutoff": TopicSortType.BY_CUTOFF_TIME_ASC,
            }
            sb = sort_map.get(sort_by)

        req = {"topic_type": topic_type, "page": page, "limit": limit, "status": status, "sort_by": sort_by}
        return self._call("get_markets", req, self.sdk.get_markets, tt, page, limit, sf, sb)

    def get_market(self, market_id: int) -> ActionResult:
        # Check cache first
        if self.db:
            cached = self.db.get_cached_market(market_id)
            if cached:
                self._log("get_market", {"market_id": market_id}, cached, True)
                return ActionResult(success=True, action="get_market", data=cached)

        result = self._call("get_market", {"market_id": market_id}, self.sdk.get_market, market_id)
        if result.success and result.data and self.db:
            self.db.cache_market(market_id, result.data)
        return result

    def get_orderbook(self, token_id: str) -> ActionResult:
        return self._call("get_orderbook", {"token_id": token_id}, self.sdk.get_orderbook, token_id)

    def get_latest_price(self, token_id: str) -> ActionResult:
        return self._call("get_latest_price", {"token_id": token_id}, self.sdk.get_latest_price, token_id)

    def get_price_history(self, token_id: str, interval: str = "1h",
                          start_at=None, end_at=None) -> ActionResult:
        req = {"token_id": token_id, "interval": interval, "start_at": start_at, "end_at": end_at}
        kwargs = {"token_id": token_id, "interval": interval}
        if start_at:
            kwargs["start_at"] = start_at
        if end_at:
            kwargs["end_at"] = end_at
        return self._call("get_price_history", req, self.sdk.get_price_history, **kwargs)

    def get_fee_rates(self, token_id: str) -> ActionResult:
        return self._call("get_fee_rates", {"token_id": token_id}, self.sdk.get_fee_rates, token_id)

    def get_quote_tokens(self) -> ActionResult:
        return self._call("get_quote_tokens", {}, self.sdk.get_quote_tokens)

    # --- Authenticated: Trading ---

    def enable_trading(self) -> ActionResult:
        return self._call("enable_trading", {}, self.sdk.enable_trading)

    def get_user_auth(self) -> ActionResult:
        return self._call("get_user_auth", {}, self.sdk.get_user_auth)

    def place_order(self, market_id: int, token_id: str, side: str, price: str,
                    amount: str, order_type: str = "limit") -> ActionResult:
        from opinion_clob_sdk.chain.py_order_utils.model.order import PlaceOrderDataInput

        side_int = 0 if side.upper() == "BUY" else 1
        otype_int = 2 if order_type.lower() == "limit" else 1

        data = PlaceOrderDataInput()
        data.marketId = market_id
        data.tokenId = token_id
        data.side = side_int
        data.price = price
        data.orderType = otype_int

        # Set amount based on side
        if side_int == 0:  # BUY
            data.makerAmountInQuoteToken = amount
        else:  # SELL
            data.makerAmountInBaseToken = amount

        req = {"market_id": market_id, "token_id": token_id, "side": side, "price": price,
               "amount": amount, "order_type": order_type}
        result = self._call("place_order", req, self.sdk.place_order, data)

        if result.success and result.data and self.db:
            oid = result.data.get("id", result.data.get("order_id", ""))
            if oid:
                self.db.log_order(str(oid), market_id, token_id, side, price, amount, "pending", result.data)
        return result

    def cancel_order(self, order_id: str) -> ActionResult:
        result = self._call("cancel_order", {"order_id": order_id}, self.sdk.cancel_order, order_id)
        if result.success and self.db:
            self.db.log_order(order_id, 0, "", "", "", "", "cancelled", result.data or {})
        return result

    def cancel_all_orders(self, market_id: Optional[int] = None) -> ActionResult:
        req = {"market_id": market_id}
        kwargs = {}
        if market_id:
            kwargs["market_id"] = market_id
        return self._call("cancel_all_orders", req, self.sdk.cancel_all_orders, **kwargs)

    def get_my_orders(self, market_id: int = 0, status: str = "", limit: int = 10,
                      page: int = 1) -> ActionResult:
        req = {"market_id": market_id, "status": status, "limit": limit, "page": page}
        return self._call("get_my_orders", req, self.sdk.get_my_orders, market_id, status, limit, page)

    def get_order_by_id(self, order_id: str) -> ActionResult:
        return self._call("get_order_by_id", {"order_id": order_id}, self.sdk.get_order_by_id, order_id)

    def get_my_positions(self, market_id: int = 0, page: int = 1, limit: int = 10) -> ActionResult:
        req = {"market_id": market_id, "page": page, "limit": limit}
        return self._call("get_my_positions", req, self.sdk.get_my_positions, market_id, page, limit)

    def get_my_trades(self, market_id: Optional[int] = None, page: int = 1,
                      limit: int = 10) -> ActionResult:
        req = {"market_id": market_id, "page": page, "limit": limit}
        return self._call("get_my_trades", req, self.sdk.get_my_trades, market_id, page, limit)

    def get_my_balances(self) -> ActionResult:
        return self._call("get_my_balances", {}, self.sdk.get_my_balances)

    # --- On-chain: Split / Merge / Redeem ---

    def split(self, market_id: int, amount: int) -> ActionResult:
        req = {"market_id": market_id, "amount": amount}
        return self._call("split", req, self.sdk.split, market_id, amount)

    def merge(self, market_id: int, amount: int) -> ActionResult:
        req = {"market_id": market_id, "amount": amount}
        return self._call("merge", req, self.sdk.merge, market_id, amount)

    def redeem(self, market_id: int) -> ActionResult:
        req = {"market_id": market_id}
        return self._call("redeem", req, self.sdk.redeem, market_id)

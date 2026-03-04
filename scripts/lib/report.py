"""Daily trading report generator for Probable Markets Skill."""

import json
from datetime import datetime, timezone
from typing import Optional

from .db import ProbableDB
from .safety import ActionResult


def generate_daily_report(db: ProbableDB, fmt: str = "markdown", hours: int = 24) -> ActionResult:
    """Generate a trading report for the past N hours."""
    trades = db.get_recent_trades(hours)
    orders = db.get_recent_orders(hours)
    audit = db.get_audit_log(hours)

    # Compute stats
    total_trades = len(trades)
    total_orders = len(orders)
    total_actions = len(audit)

    buy_trades = [t for t in trades if t.get("side", "").upper() == "BUY"]
    sell_trades = [t for t in trades if t.get("side", "").upper() == "SELL"]

    orders_by_status = {}
    for o in orders:
        s = o.get("status", "unknown")
        orders_by_status[s] = orders_by_status.get(s, 0) + 1

    # Build report data
    report_data = {
        "period_hours": hours,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "total_trades": total_trades,
            "buy_trades": len(buy_trades),
            "sell_trades": len(sell_trades),
            "total_orders": total_orders,
            "orders_by_status": orders_by_status,
            "total_audit_actions": total_actions,
        },
        "trades": trades,
        "orders": orders,
    }

    if fmt == "json":
        return ActionResult(success=True, action="report.daily", data=report_data)

    # Markdown format
    md_lines = [
        f"# Probable Markets Daily Report",
        f"",
        f"**Period:** Last {hours} hours | **Generated:** {report_data['generated_at']}",
        f"",
        f"## Summary",
        f"",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| Total Trades | {total_trades} |",
        f"| Buy Trades | {len(buy_trades)} |",
        f"| Sell Trades | {len(sell_trades)} |",
        f"| Total Orders | {total_orders} |",
    ]

    for status, count in orders_by_status.items():
        md_lines.append(f"| Orders ({status}) | {count} |")

    md_lines.append(f"| Audit Actions | {total_actions} |")

    if trades:
        md_lines.extend([
            f"",
            f"## Recent Trades",
            f"",
            f"| Trade ID | Market | Side | Price | Amount | Time |",
            f"|----------|--------|------|-------|--------|------|",
        ])
        for t in trades[:20]:  # Limit to 20
            md_lines.append(
                f"| {t.get('trade_id', '-')[:8]} | {t.get('market_id', '-')} | "
                f"{t.get('side', '-')} | {t.get('price', '-')} | {t.get('amount', '-')} | "
                f"{t.get('timestamp', '-')} |"
            )

    if orders:
        md_lines.extend([
            f"",
            f"## Recent Orders",
            f"",
            f"| Order ID | Market | Side | Price | Amount | Status |",
            f"|----------|--------|------|-------|--------|--------|",
        ])
        for o in orders[:20]:
            md_lines.append(
                f"| {o.get('order_id', '-')[:8]} | {o.get('market_id', '-')} | "
                f"{o.get('side', '-')} | {o.get('price', '-')} | {o.get('amount', '-')} | "
                f"{o.get('status', '-')} |"
            )

    report_data["markdown"] = "\n".join(md_lines)

    if fmt == "both":
        return ActionResult(success=True, action="report.daily", data=report_data)
    else:  # markdown
        return ActionResult(success=True, action="report.daily", data={"markdown": report_data["markdown"]})

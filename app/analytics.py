"""
analytics.py — Calculation functions for campaign performance metrics.

All functions accept a list of campaign result dicts (or ORM rows with the
same attributes) so they can be used both from the simulation script and from
API endpoints without coupling to SQLAlchemy.
"""

from __future__ import annotations
from typing import Any
from app.churn import STRATEGY_MATRIX


# ── helper ────────────────────────────────────────────────────────────────────

def _attr(row: Any, key: str) -> Any:
    """Read an attribute from either a dict or an ORM object."""
    return row[key] if isinstance(row, dict) else getattr(row, key)


def _group_by_strategy(rows: list[Any]) -> dict[str, list[Any]]:
    groups: dict[str, list[Any]] = {}
    for r in rows:
        st = _attr(r, "strategy_type")
        groups.setdefault(st, []).append(r)
    return groups


# ── core metrics ──────────────────────────────────────────────────────────────

def conversion_rate(rows: list[Any]) -> float:
    """Fraction of campaigns that resulted in a conversion."""
    if not rows:
        return 0.0
    return sum(1 for r in rows if _attr(r, "converted")) / len(rows)


def coupon_redemption_rate(rows: list[Any]) -> float:
    """
    Fraction of coupon campaigns where the coupon was redeemed.
    Only counts rows where a coupon was offered (strategy has_coupon=True).
    """
    coupon_strategies = {
        st for st, s in STRATEGY_MATRIX.items() if s.has_coupon
    }
    coupon_rows = [
        r for r in rows
        if _strategy_for_row(r).has_coupon
    ]
    if not coupon_rows:
        return 0.0
    return sum(1 for r in coupon_rows if _attr(r, "coupon_redeemed")) / len(coupon_rows)


def seven_day_return_rate(rows: list[Any]) -> float:
    """Fraction of campaigns followed by a visit within 7 days."""
    if not rows:
        return 0.0
    return sum(1 for r in rows if _attr(r, "subsequent_7d_visit")) / len(rows)


def roi_per_strategy(
    rows: list[Any],
    avg_spend_by_user_id: dict[int, float],
) -> dict[str, dict[str, float]]:
    """
    Estimated ROI for each strategy.

    ROI = revenue_recovered - coupon_cost

    revenue_recovered  = Σ (avg_spend of converted users)
    coupon_cost        = count(coupon_redeemed) × strategy.coupon_value
    """
    groups = _group_by_strategy(rows)
    result: dict[str, dict[str, float]] = {}

    for strategy_type, group in groups.items():
        strategy = _strategy_for_type(strategy_type)
        revenue = sum(
            avg_spend_by_user_id.get(_attr(r, "user_id"), 0.0)
            for r in group
            if _attr(r, "converted")
        )
        coupon_cost = sum(
            strategy.coupon_value
            for r in group
            if _attr(r, "coupon_redeemed")
        )
        result[strategy_type] = {
            "campaigns_sent": len(group),
            "converted": sum(1 for r in group if _attr(r, "converted")),
            "revenue_recovered": round(revenue, 2),
            "coupon_cost": round(coupon_cost, 2),
            "roi": round(revenue - coupon_cost, 2),
            "conversion_rate": round(conversion_rate(group), 4),
            "coupon_redemption_rate": round(coupon_redemption_rate(group), 4),
            "seven_day_return_rate": round(seven_day_return_rate(group), 4),
        }

    return result


def full_report(
    rows: list[Any],
    avg_spend_by_user_id: dict[int, float],
) -> dict[str, Any]:
    """Aggregate + per-strategy report in one call."""
    return {
        "overall": {
            "total_campaigns": len(rows),
            "conversion_rate": round(conversion_rate(rows), 4),
            "coupon_redemption_rate": round(coupon_redemption_rate(rows), 4),
            "seven_day_return_rate": round(seven_day_return_rate(rows), 4),
        },
        "by_strategy": roi_per_strategy(rows, avg_spend_by_user_id),
    }


# ── internal lookups ──────────────────────────────────────────────────────────

def _strategy_for_row(row: Any):
    st = _attr(row, "strategy_type")
    return _strategy_for_type(st)


def _strategy_for_type(strategy_type: str):
    for s in STRATEGY_MATRIX.values():
        if s.strategy_type == strategy_type:
            return s
    # Fallback — no coupon, zero value
    from app.churn import Strategy
    return Strategy("", strategy_type, strategy_type, "", False, 0.0, 0.0)

"""
churn.py — Churn detection and strategy decision matrix.

Archetype is inferred from the user's primary favorite style (index 0):
  IPA      → IPA Purist
  Stout    → Barrel-Aged Whale
  Lager    → Lager Loyalist
  Sour     → Explorer
"""

from datetime import date
from dataclasses import dataclass

CHURN_THRESHOLD_DAYS = 14


@dataclass(frozen=True)
class Strategy:
    archetype: str
    strategy_type: str          # snake_case key used in DB / API
    display_name: str           # human-readable label
    growth_lever: str           # one-line rationale
    has_coupon: bool
    coupon_value: float         # $ value of the coupon; 0.0 if no coupon
    conversion_rate: float      # assumed rate for simulation


# ── strategy decision matrix ──────────────────────────────────────────────────

STRATEGY_MATRIX: dict[str, Strategy] = {
    "IPA Purist": Strategy(
        archetype="IPA Purist",
        strategy_type="new_arrival_alert",
        display_name="New Arrival Alert",
        growth_lever="Notify about a newly tapped IPA with tasting notes. No discount — this user buys on taste, not price.",
        has_coupon=False,
        coupon_value=0.0,
        conversion_rate=0.18,
    ),
    "Barrel-Aged Whale": Strategy(
        archetype="Barrel-Aged Whale",
        strategy_type="exclusive_experience",
        display_name="Exclusive Experience",
        growth_lever="Private invite to a rare-keg tasting event. No discount — discounting cheapens the prestige for high-value guests.",
        has_coupon=False,
        coupon_value=0.0,
        conversion_rate=0.12,
    ),
    "Lager Loyalist": Strategy(
        archetype="Lager Loyalist",
        strategy_type="frequency_reward",
        display_name="Frequency Reward",
        growth_lever="Buy 2 Get 1 coupon. This user is frequency- and price-driven; volume incentives are the right lever.",
        has_coupon=True,
        coupon_value=5.50,      # ~cost of one lager
        conversion_rate=0.22,
    ),
    "Explorer": Strategy(
        archetype="Explorer",
        strategy_type="discovery_offer",
        display_name="Discovery Offer",
        growth_lever="Recommend an underrated style they haven't tried, with a first-try discount. Novelty is the hook.",
        has_coupon=True,
        coupon_value=3.00,      # first-try flat discount
        conversion_rate=0.15,
    ),
}

# Style → archetype mapping (keyed on primary favorite style)
_STYLE_TO_ARCHETYPE: dict[str, str] = {
    "IPA":   "IPA Purist",
    "Stout": "Barrel-Aged Whale",
    "Lager": "Lager Loyalist",
    "Sour":  "Explorer",
}


# ── public helpers ────────────────────────────────────────────────────────────

def get_archetype(primary_style: str) -> str:
    """Return the archetype name for a given primary favorite style."""
    return _STYLE_TO_ARCHETYPE.get(primary_style, "Explorer")


def get_strategy(primary_style: str) -> Strategy:
    """Return the full Strategy for a given primary favorite style."""
    return STRATEGY_MATRIX[get_archetype(primary_style)]


def is_at_risk(last_visit_date: date | None) -> bool:
    """True if the user hasn't visited within the churn threshold."""
    if last_visit_date is None:
        return True
    return (date.today() - last_visit_date).days > CHURN_THRESHOLD_DAYS

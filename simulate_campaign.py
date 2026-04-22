"""
simulate_campaign.py — Populate campaign_results with realistic simulated outcomes.

Assumptions
-----------
Conversion rates (probability a churned user re-visits after receiving the campaign):
  IPA Purist       → new_arrival_alert      18 %
  Barrel-Aged Whale→ exclusive_experience   12 %
  Lager Loyalist   → frequency_reward       22 %
  Explorer         → discovery_offer        15 %

Coupon redemption (only for strategies that include a coupon):
  70 % of converted users redeem the coupon

Subsequent 7-day visit (visit observed within 7 days of campaign):
  Converted users    → 80 % probability
  Non-converted users→  5 % probability (walk-ins, unrelated)

Campaign send date: randomised within the past 30 days.
"""

import random
from datetime import datetime, timedelta

from app.database import engine, SessionLocal, Base
from app import models
from app.churn import is_at_risk, get_strategy

random.seed(99)  # separate seed so campaign outcomes are independent of seeding

COUPON_REDEMPTION_RATE = 0.70
VISIT_RATE_IF_CONVERTED = 0.80
VISIT_RATE_IF_NOT = 0.05
CAMPAIGN_WINDOW_DAYS = 30  # campaigns sent within the last 30 days


def _random_sent_at() -> datetime:
    days_ago = random.randint(0, CAMPAIGN_WINDOW_DAYS)
    hours = random.randint(9, 20)          # bar sends between 9 AM and 8 PM
    minutes = random.choice([0, 15, 30, 45])
    base = datetime(2026, 4, 21) - timedelta(days=days_ago)
    return base.replace(hour=hours, minute=minutes, second=0, microsecond=0)


def simulate():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    # Wipe previous campaign data
    db.query(models.CampaignResult).delete()
    db.commit()

    users = db.query(models.User).all()
    at_risk = [u for u in users if is_at_risk(u.last_visit_date)]

    results: list[models.CampaignResult] = []
    stats: dict[str, dict] = {}  # for console summary

    for user in at_risk:
        primary_style = user.get_favorite_styles()[0]
        strategy = get_strategy(primary_style)

        converted = random.random() < strategy.conversion_rate

        coupon_redeemed = (
            strategy.has_coupon and converted and random.random() < COUPON_REDEMPTION_RATE
        )

        visit_prob = VISIT_RATE_IF_CONVERTED if converted else VISIT_RATE_IF_NOT
        subsequent_7d_visit = random.random() < visit_prob

        results.append(
            models.CampaignResult(
                user_id=user.id,
                strategy_type=strategy.strategy_type,
                message_sent_at=_random_sent_at(),
                converted=converted,
                coupon_redeemed=coupon_redeemed,
                subsequent_7d_visit=subsequent_7d_visit,
            )
        )

        # Accumulate per-strategy stats
        s = stats.setdefault(strategy.strategy_type, {
            "archetype": strategy.archetype,
            "sent": 0, "converted": 0, "coupons_redeemed": 0, "visits_7d": 0,
        })
        s["sent"] += 1
        s["converted"] += int(converted)
        s["coupons_redeemed"] += int(coupon_redeemed)
        s["visits_7d"] += int(subsequent_7d_visit)

    db.add_all(results)
    db.commit()

    # ── console summary ───────────────────────────────────────────────────────
    total = len(results)
    print(f"\nCampaign simulation complete — {total} at-risk users targeted\n")
    print(f"{'Strategy':<24} {'Archetype':<22} {'Sent':>4} {'Conv':>4} {'Conv%':>6} {'Coup':>4} {'7d':>4}")
    print("─" * 76)
    for st, s in sorted(stats.items()):
        conv_pct = f"{s['converted'] / s['sent'] * 100:.0f}%" if s["sent"] else "—"
        print(
            f"{st:<24} {s['archetype']:<22} {s['sent']:>4} {s['converted']:>4} "
            f"{conv_pct:>6} {s['coupons_redeemed']:>4} {s['visits_7d']:>4}"
        )
    print("─" * 76)

    db.close()


if __name__ == "__main__":
    simulate()

"""
seed.py — Populate hops_echo.db with 50 realistic mock customers.

Customer archetypes
-------------------
1. IPA Purist        (~14 users) — drinks almost exclusively IPAs, moderate spend
2. Barrel-Aged Whale (~12 users) — rare, expensive stouts; high average spend
3. Lager Loyalist    (~14 users) — everyday drinkers, low-mid spend
4. Explorer          (~10 users) — adventurous; Sours anchor the palate but roams freely across styles

Segment split (by last_visit_date relative to today 2026-04-21)
---------------------------------------------------------------
~55 % Churning  (last visit > 14 days ago)
~45 % Loyalist  (last visit ≤ 14 days ago)
"""

import json
import random
from datetime import date, timedelta

from app.database import engine, SessionLocal, Base
from app import models

# ── reproducible random ───────────────────────────────────────────────────────
random.seed(42)
TODAY = date(2026, 4, 21)

# ── beer catalogue per style ──────────────────────────────────────────────────
CATALOGUE: dict[str, list[tuple[str, float]]] = {
    "IPA": [
        ("Cascade Fury IPA", 7.5),
        ("Mosaic Dreams IPA", 8.0),
        ("Double Trouble DIPA", 10.0),
        ("West Coast Warrior IPA", 7.0),
        ("Hazy Pines NEIPA", 9.0),
        ("Citrus Bomb IPA", 7.5),
        ("Resin Rush IPA", 8.5),
    ],
    "Stout": [
        ("Midnight Velvet Stout", 8.0),
        ("Coffee Hammer Imperial Stout", 11.0),
        ("Barrel-Aged Phantom (2023)", 18.0),
        ("Barrel-Aged Colossus (Bourbon)", 22.0),
        ("Barrel-Aged Eclipse (Rye)", 20.0),
        ("Nitro Cream Stout", 9.0),
        ("Coconut Marshmallow Stout", 14.0),
    ],
    "Lager": [
        ("Golden Echo Pilsner", 5.5),
        ("Czech Mate Lager", 5.0),
        ("Amber Drift Vienna Lager", 6.0),
        ("Crisp & Clean Lager", 4.5),
        ("Munich Gold Helles", 5.5),
    ],
    "Sour": [
        ("Raspberry Gose", 7.0),
        ("Peach Berliner Weisse", 6.5),
        ("Blackberry Lambic", 9.0),
        ("Tropical Funk Saison", 8.0),
        ("Cherry Kriek", 10.0),
        ("Yuzu Sour Ale", 8.5),
    ],
    "Wheat": [
        ("Hefeweizen Classic", 6.0),
        ("Witbier Soleil", 6.5),
        ("American Wheat Zest", 5.5),
    ],
    "Porter": [
        ("Smoke & Mirrors Porter", 7.5),
        ("Baltic Night Porter", 9.0),
        ("Chocolate Fudge Porter", 8.0),
    ],
    "Pale Ale": [
        ("Sunburn Pale Ale", 6.0),
        ("Session Pale Ale", 5.0),
        ("English Best Bitter", 5.5),
    ],
    "Red Ale": [
        ("Ember Coast Red Ale", 6.5),
        ("Irish Red Tradition", 6.0),
    ],
}

ALL_STYLES = list(CATALOGUE.keys())

# ── name pool ─────────────────────────────────────────────────────────────────
FIRST_NAMES = [
    "Liam", "Emma", "Noah", "Olivia", "James", "Ava", "Oliver", "Isabella",
    "Elijah", "Sophia", "William", "Charlotte", "Benjamin", "Amelia", "Lucas",
    "Harper", "Henry", "Evelyn", "Alexander", "Luna", "Mason", "Camila",
    "Ethan", "Penelope", "Daniel", "Riley", "Logan", "Aria", "Jackson",
    "Nora", "Sebastian", "Layla", "Jack", "Eleanor", "Owen", "Hannah",
    "Samuel", "Lillian", "Ryan", "Addison", "Nathan", "Aubrey", "Isaiah",
    "Ellie", "Leo", "Stella", "Jordan", "Natalie", "Dylan", "Zoe",
]

LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller",
    "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez", "Wilson",
    "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin", "Lee",
    "Perez", "Thompson", "White", "Harris", "Sanchez", "Clark", "Ramirez",
    "Lewis", "Robinson", "Walker",
]


# ── archetype helpers ─────────────────────────────────────────────────────────

def _ipa_purist_profile():
    styles = ["IPA"] if random.random() < 0.7 else ["IPA", random.choice(["Pale Ale", "Wheat"])]
    avg = round(random.uniform(7.5, 12.0), 2)
    visits = random.randint(8, 40)
    return styles, avg, visits


def _barrel_aged_whale_profile():
    styles = ["Stout"] if random.random() < 0.6 else ["Stout", "Porter"]
    avg = round(random.uniform(15.0, 25.0), 2)
    visits = random.randint(3, 15)  # rare but big spenders
    return styles, avg, visits


def _lager_loyalist_profile():
    styles = ["Lager"] if random.random() < 0.65 else ["Lager", random.choice(["Wheat", "Pale Ale"])]
    avg = round(random.uniform(4.5, 7.0), 2)
    visits = random.randint(15, 60)
    return styles, avg, visits


def _explorer_profile():
    # Always includes Sour; adds 2-4 more styles drawn from the full catalogue
    extra = random.sample([s for s in ALL_STYLES if s != "Sour"], k=random.randint(2, 4))
    styles = ["Sour"] + extra
    avg = round(random.uniform(7.0, 13.0), 2)
    visits = random.randint(5, 28)
    return styles, avg, visits


ARCHETYPES = [
    (_ipa_purist_profile,        14),
    (_barrel_aged_whale_profile, 12),
    (_lager_loyalist_profile,    14),
    (_explorer_profile,          10),
]


def _random_last_visit(churning: bool) -> date:
    if churning:
        days_ago = random.randint(15, 120)
    else:
        days_ago = random.randint(0, 14)
    return TODAY - timedelta(days=days_ago)


def _generate_orders(user_id: int, styles: list[str], visits: int, last_visit: date) -> list[models.Order]:
    orders = []
    # Spread visits across the past ~18 months
    spread_days = 540
    visit_dates = sorted(
        [last_visit] + [
            last_visit - timedelta(days=random.randint(1, spread_days))
            for _ in range(visits - 1)
        ]
    )
    for visit_date in visit_dates:
        # 1–3 beers per visit
        beers_per_visit = random.randint(1, 3)
        for _ in range(beers_per_visit):
            style = random.choice(styles)
            beer_name, price = random.choice(CATALOGUE[style])
            orders.append(
                models.Order(
                    user_id=user_id,
                    date=visit_date,
                    beer_name=beer_name,
                    style=style,
                    price=price,
                )
            )
    return orders


# ── main seeder ───────────────────────────────────────────────────────────────

def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    # Wipe existing data
    db.query(models.Order).delete()
    db.query(models.User).delete()
    db.commit()

    # Build 50 users from archetypes
    user_specs: list[tuple] = []
    for profile_fn, count in ARCHETYPES:
        for _ in range(count):
            user_specs.append(profile_fn())

    # Shuffle so segments are interleaved
    random.shuffle(user_specs)

    # Assign Churning / Loyalist split (55 % / 45 %)
    n_users = len(user_specs)          # 50
    n_churning = round(n_users * 0.55) # 28
    churning_flags = [True] * n_churning + [False] * (n_users - n_churning)
    random.shuffle(churning_flags)

    used_names: set[str] = set()
    for i, ((styles, avg_spend, total_visits), churning) in enumerate(
        zip(user_specs, churning_flags), start=1
    ):
        # Pick a unique full name
        while True:
            full_name = f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"
            if full_name not in used_names:
                used_names.add(full_name)
                break

        last_visit = _random_last_visit(churning)

        user = models.User(
            id=i,
            name=full_name,
            last_visit_date=last_visit,
            average_spend=avg_spend,
            total_visits=total_visits,
        )
        user.set_favorite_styles(styles)
        db.add(user)
        db.flush()  # assign PK before creating orders

        orders = _generate_orders(i, styles, total_visits, last_visit)
        db.add_all(orders)

    db.commit()

    # ── summary ───────────────────────────────────────────────────────────────
    total_users = db.query(models.User).count()
    total_orders = db.query(models.Order).count()
    loyalists = sum(1 for u in db.query(models.User).all() if u.segment == "Loyalist")
    churning = total_users - loyalists

    print(f"\nDatabase seeded successfully!")
    print(f"  Users   : {total_users}  (Loyalists: {loyalists}, Churning: {churning})")
    print(f"  Orders  : {total_orders}")

    # Per-archetype breakdown
    style_counts: dict[str, int] = {}
    for u in db.query(models.User).all():
        primary = u.get_favorite_styles()[0]
        style_counts[primary] = style_counts.get(primary, 0) + 1
    print("\n  Primary style distribution:")
    for style, count in sorted(style_counts.items(), key=lambda x: -x[1]):
        print(f"    {style:<12} {count} users")

    db.close()


if __name__ == "__main__":
    seed()

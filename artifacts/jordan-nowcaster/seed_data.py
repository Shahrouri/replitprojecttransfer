"""
Seed realistic 2026 Jordan economic data for all 12 governorates.
Run once to populate the database with baseline + historical data points.
"""

import random
from analytics import compute_heat_score
import db


# Realistic 2026 economic profiles per governorate
# Based on DoS data, known economic structures, and 2026 signals
GOV_PROFILES = {
    "amman": dict(
        ntl=28.4, permits=620, bank_tx=42000, gold=118, cash=112,
        car=14500, comment="Capital city, high formality but permit spike notable"
    ),
    "irbid": dict(
        ntl=14.2, permits=380, bank_tx=14200, gold=52, cash=61,
        car=9200, comment="Second city, university economy, moderate informal"
    ),
    "zarqa": dict(
        ntl=13.8, permits=410, bank_tx=12800, gold=55, cash=74,
        car=8800, comment="Industrial zone, elevated shadow economy signals"
    ),
    "balqa": dict(
        ntl=9.1, permits=290, bank_tx=8900, gold=33, cash=39,
        car=10200, comment="Agricultural-residential mix"
    ),
    "madaba": dict(
        ntl=6.8, permits=180, bank_tx=5100, gold=24, cash=27,
        car=11000, comment="Tourism hub, relatively formal"
    ),
    "karak": dict(
        ntl=7.2, permits=195, bank_tx=4800, gold=21, cash=31,
        car=9500, comment="Military presence region"
    ),
    "tafilah": dict(
        ntl=4.1, permits=98, bank_tx=2200, gold=13, cash=19,
        car=8200, comment="Small governorate, limited formal banking"
    ),
    "maan": dict(
        ntl=4.8, permits=115, bank_tx=2600, gold=15, cash=23,
        car=8900, comment="Remote, high informal activity"
    ),
    "aqaba": dict(
        ntl=11.6, permits=285, bank_tx=9800, gold=40, cash=44,
        car=12800, comment="Special Economic Zone, high formality"
    ),
    "mafraq": dict(
        # KEY: permit spike + new NTL but low bank activity = informal construction
        ntl=16.9, permits=680, bank_tx=3100, gold=31, cash=58,
        car=8600, comment="ALERT: refugee economy, construction without mortgages"
    ),
    "jerash": dict(
        ntl=5.9, permits=148, bank_tx=3800, gold=18, cash=23,
        car=9100, comment="Historical tourism, limited formal economy"
    ),
    "ajloun": dict(
        ntl=4.4, permits=120, bank_tx=2900, gold=15, cash=20,
        car=8700, comment="Rural, mainly agricultural"
    ),
}

# Number of historical snapshots to generate (weekly snapshots over 12 weeks)
HISTORY_WEEKS = 12


def seed(verbose: bool = True):
    govs = db.get_all_governorates()
    slug_to_id = {g["slug"]: g["id"] for g in govs}

    rng = random.Random(42)

    for slug, profile in GOV_PROFILES.items():
        gov_id = slug_to_id.get(slug)
        if not gov_id:
            continue

        if verbose:
            print(f"  Seeding {slug}...")

        for week in range(HISTORY_WEEKS):
            # Create gradual trends over time — permits escalating, gold spiking recently
            time_factor = week / HISTORY_WEEKS  # 0 → 1 over the period

            # Permit spike builds up (26% spike materialised in Jan-Feb 2026)
            permit_trend = 1.0 + (0.26 * min(time_factor * 2, 1.0))

            # Gold spike in final weeks (gold hit 96.2 JOD/g in May 2026)
            gold_trend = 1.0 + (0.6 * max(0, (time_factor - 0.7) / 0.3))

            # Loan postponement cash surge in final 2 weeks
            cash_trend = 1.0 + (0.45 * max(0, (time_factor - 0.85) / 0.15))

            noise = lambda scale=0.08: rng.uniform(1 - scale, 1 + scale)

            ntl = profile["ntl"] * noise(0.05)
            permits = int(profile["permits"] * permit_trend * noise())
            bank_tx = int(profile["bank_tx"] * noise(0.06))
            gold = int(profile["gold"] * gold_trend * noise())
            cash = int(profile["cash"] * cash_trend * noise())
            car = float(profile["car"] * noise(0.04))

            result = compute_heat_score(ntl, cash, permits, bank_tx, gold, cash)

            # Use raw SQL with time offset for historical data
            weeks_ago = HISTORY_WEEKS - week
            db.execute("""
                INSERT INTO jordan_national_data (
                    governorate_id, ntl_value, listing_urgency_count, avg_car_price,
                    building_permits_count, bank_transactions_count,
                    gold_listings_count, cash_only_count,
                    heat_score, shadow_economy_flag, informal_construction_flag,
                    recorded_at
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                          NOW() - INTERVAL '%s weeks')
            """, (
                gov_id, ntl, cash, car, permits, bank_tx, gold, cash,
                result["heat_score"], result["shadow_economy_flag"],
                result["informal_construction_flag"], weeks_ago,
            ))

    if verbose:
        print("✓ Seed complete")


if __name__ == "__main__":
    # Check if data already exists
    existing = db.fetch_one("SELECT COUNT(*) as cnt FROM jordan_national_data")
    if existing and existing["cnt"] > 0:
        print(f"Database already has {existing['cnt']} rows. Skipping seed.")
    else:
        print("Seeding database...")
        seed()

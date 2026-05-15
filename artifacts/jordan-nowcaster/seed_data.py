"""
Seed realistic 2026 Jordan economic data.
v2: Includes neighborhood-level data with spatial permit weighting.
"""

import random
import datetime

from analytics import compute_heat_score, distribute_permits_by_ntl, compute_hyper_local_stress, compute_spatial_permit_weight
from geography import HIERARCHY, get_type_profile
import db
import dos_monitor

HISTORY_WEEKS = 12

# Governorate-level profiles (2026 baselines)
GOV_PROFILES = {
    "amman":   dict(ntl=28.4, permits=620, bank_tx=42000, gold=118, cash=112, barter=48, car=14500),
    "irbid":   dict(ntl=14.2, permits=380, bank_tx=14200, gold=52,  cash=61,  barter=22, car=9200),
    "zarqa":   dict(ntl=13.8, permits=410, bank_tx=12800, gold=55,  cash=74,  barter=28, car=8800),
    "balqa":   dict(ntl=9.1,  permits=290, bank_tx=8900,  gold=33,  cash=39,  barter=14, car=10200),
    "madaba":  dict(ntl=6.8,  permits=180, bank_tx=5100,  gold=24,  cash=27,  barter=9,  car=11000),
    "karak":   dict(ntl=7.2,  permits=195, bank_tx=4800,  gold=21,  cash=31,  barter=10, car=9500),
    "tafilah": dict(ntl=4.1,  permits=98,  bank_tx=2200,  gold=13,  cash=19,  barter=7,  car=8200),
    "maan":    dict(ntl=4.8,  permits=115, bank_tx=2600,  gold=15,  cash=23,  barter=8,  car=8900),
    "aqaba":   dict(ntl=11.6, permits=285, bank_tx=9800,  gold=40,  cash=44,  barter=15, car=12800),
    "mafraq":  dict(ntl=16.9, permits=680, bank_tx=3100,  gold=31,  cash=58,  barter=22, car=8600),
    "jerash":  dict(ntl=5.9,  permits=148, bank_tx=3800,  gold=18,  cash=23,  barter=8,  car=9100),
    "ajloun":  dict(ntl=4.4,  permits=120, bank_tx=2900,  gold=15,  cash=20,  barter=6,  car=8700),
}


def _seed_neighborhoods(verbose: bool = True):
    """Seed the geographic_hierarchy table from geography.py definitions."""
    govs = db.get_all_governorates()
    slug_to_id = {g["slug"]: g["id"] for g in govs}

    for gov_slug, gov_data in HIERARCHY.items():
        gov_id = slug_to_id.get(gov_slug)
        if not gov_id:
            continue
        for (nbh_name, nbh_slug, lat, lon, nbh_type, ntl_baseline) in gov_data["neighborhoods"]:
            db.upsert_neighborhood(gov_id, nbh_name, nbh_slug, lat, lon, nbh_type, ntl_baseline)

    if verbose:
        total = db.fetch_one("SELECT COUNT(*) as cnt FROM geographic_hierarchy")
        print(f"  ✓ {total['cnt']} neighborhoods seeded in geographic_hierarchy")


def _seed_governorate_history(verbose: bool = True):
    """Seed 12 weeks of governorate-level data."""
    govs = db.get_all_governorates()
    slug_to_id = {g["slug"]: g["id"] for g in govs}
    rng = random.Random(42)

    for slug, profile in GOV_PROFILES.items():
        gov_id = slug_to_id.get(slug)
        if not gov_id:
            continue
        if verbose:
            print(f"  Seeding governorate {slug}...")

        for week in range(HISTORY_WEEKS):
            time_factor   = week / HISTORY_WEEKS
            permit_trend  = 1.0 + (0.26 * min(time_factor * 2, 1.0))
            gold_trend    = 1.0 + (0.6 * max(0, (time_factor - 0.7) / 0.3))
            cash_trend    = 1.0 + (0.45 * max(0, (time_factor - 0.85) / 0.15))
            noise = lambda s=0.08: rng.uniform(1 - s, 1 + s)

            ntl     = profile["ntl"] * noise(0.05)
            permits = int(profile["permits"] * permit_trend * noise())
            bank_tx = int(profile["bank_tx"] * noise(0.06))
            gold    = int(profile["gold"] * gold_trend * noise())
            cash    = int(profile["cash"] * cash_trend * noise())
            barter  = int(profile["barter"] * noise(0.10))
            car     = float(profile["car"] * noise(0.04))

            result  = compute_heat_score(ntl, cash, permits, bank_tx, gold, cash)
            weeks_ago = HISTORY_WEEKS - week

            recorded_at = (datetime.datetime.now() - datetime.timedelta(weeks=weeks_ago)).isoformat()
            db.insert_data_point(
                governorate_id=gov_id,
                ntl_value=ntl, listing_urgency_count=cash, avg_car_price=car,
                building_permits_count=permits, bank_transactions_count=bank_tx,
                gold_listings_count=gold, cash_only_count=cash, barter_count=barter,
                heat_score=result["heat_score"],
                shadow_economy_flag=result["shadow_economy_flag"],
                informal_construction_flag=result["informal_construction_flag"],
                recorded_at=recorded_at,
            )


def _seed_neighborhood_history(verbose: bool = True):
    """
    Seed neighborhood-level data with spatial permit weighting.
    Applies: Neighborhood Permits = Gov Total Permits × (Nbh NTL / Total Gov NTL)
    """
    govs = db.get_all_governorates()
    slug_to_gov = {g["slug"]: g for g in govs}
    rng = random.Random(99)

    for gov_slug, gov_data in HIERARCHY.items():
        gov = slug_to_gov.get(gov_slug)
        if not gov:
            continue
        gov_id      = gov["id"]
        gov_profile = GOV_PROFILES.get(gov_slug, {})
        if not gov_profile:
            continue

        nbh_rows     = db.get_neighborhoods_for_governorate(gov_id)
        slug_to_nbh  = {n["neighborhood_slug"]: n for n in nbh_rows}
        neighborhoods = gov_data["neighborhoods"]
        gov_ntl_total = sum(n[5] for n in neighborhoods)

        if verbose:
            print(f"  Seeding neighborhoods for {gov_slug} ({len(neighborhoods)} districts)...")

        for week in range(HISTORY_WEEKS):
            time_factor  = week / HISTORY_WEEKS
            permit_trend = 1.0 + (0.26 * min(time_factor * 2, 1.0))
            gold_trend   = 1.0 + (0.6 * max(0, (time_factor - 0.7) / 0.3))
            cash_trend   = 1.0 + (0.45 * max(0, (time_factor - 0.85) / 0.15))
            weeks_ago    = HISTORY_WEEKS - week
            recorded_at  = (datetime.datetime.now() - datetime.timedelta(weeks=weeks_ago)).isoformat()

            gov_permits_this_week = int(gov_profile["permits"] * permit_trend)
            gov_bank_this_week    = int(gov_profile["bank_tx"])
            gov_avg_urgency       = 0
            nbh_urgencies         = {}

            # First pass: compute urgency for all neighborhoods (for hyper-local stress)
            for (nbh_name, nbh_slug, lat, lon, nbh_type, ntl_baseline) in neighborhoods:
                nbh_row = slug_to_nbh.get(nbh_slug)
                if not nbh_row:
                    continue
                prof      = get_type_profile(nbh_type)
                ntl_share = ntl_baseline / max(gov_ntl_total, 0.1)
                noise     = lambda s=0.08: rng.uniform(1 - s, 1 + s)
                # 2026 cash surge for informal zones in later weeks
                cash_m = cash_trend if nbh_type in ("informal", "refugee", "border") else 1.0
                urgency = max(1, int(gov_profile["cash"] * ntl_share * 4 * prof["urgency_m"] * noise()))
                nbh_urgencies[nbh_slug] = urgency
                gov_avg_urgency += urgency

            gov_avg_urgency = gov_avg_urgency / max(len(neighborhoods), 1)

            # Second pass: full data with spatial weighting
            for (nbh_name, nbh_slug, lat, lon, nbh_type, ntl_baseline) in neighborhoods:
                nbh_row = slug_to_nbh.get(nbh_slug)
                if not nbh_row:
                    continue
                nbh_id   = nbh_row["id"]
                prof     = get_type_profile(nbh_type)
                noise    = lambda s=0.08: rng.uniform(1 - s, 1 + s)

                ntl_share  = ntl_baseline / max(gov_ntl_total, 0.1)
                ntl_val    = ntl_baseline * noise(0.05)

                # Spatial weighting for permits
                permit_weight = compute_spatial_permit_weight(ntl_baseline, gov_ntl_total)
                nbh_permits   = max(1, round(gov_permits_this_week * permit_weight))
                nbh_bank      = max(100, int(gov_bank_this_week * ntl_share * 2 * prof["bank_m"] * noise()))

                # Calibrated signals per neighborhood type
                cash_boost = cash_trend if nbh_type in ("informal", "refugee", "border") else 1.0
                gold_boost = gold_trend if nbh_type in ("wealthy", "commercial") else 1.0

                urgency = nbh_urgencies.get(nbh_slug, 10)
                gold    = max(0, int(gov_profile["gold"] * ntl_share * 4 * prof["gold_m"] * gold_boost * noise()))
                cash    = max(0, int(gov_profile["cash"] * ntl_share * 4 * prof["cash_m"] * cash_boost * noise()))
                barter  = max(0, int(gov_profile["barter"] * ntl_share * 4 * prof["barter_m"] * noise(0.12)))
                car     = round(gov_profile["car"] * prof["car_m"] * noise(0.06), 2)

                result         = compute_heat_score(ntl_val, urgency, nbh_permits, nbh_bank, gold, cash, is_neighborhood=True)
                hyper_stress   = compute_hyper_local_stress(urgency, gov_avg_urgency)

                db.insert_data_point(
                    governorate_id=gov_id,
                    neighborhood_id=nbh_id,
                    neighborhood_name=nbh_name,
                    ntl_value=ntl_val,
                    listing_urgency_count=urgency,
                    avg_car_price=car,
                    building_permits_count=nbh_permits,
                    bank_transactions_count=nbh_bank,
                    gold_listings_count=gold,
                    cash_only_count=cash,
                    barter_count=barter,
                    heat_score=result["heat_score"],
                    shadow_economy_flag=result["shadow_economy_flag"],
                    informal_construction_flag=result["informal_construction_flag"],
                    hyper_local_stress_flag=hyper_stress,
                    spatial_permit_weight=permit_weight,
                    recorded_at=recorded_at,
                )


def seed(verbose: bool = True):
    if verbose:
        print("Seeding geographic hierarchy...")
    _seed_neighborhoods(verbose)

    if verbose:
        print("Seeding governorate-level history...")
    _seed_governorate_history(verbose)

    if verbose:
        print("Seeding neighborhood-level history...")
    _seed_neighborhood_history(verbose)

    if verbose:
        print("Seeding DoS indicators...")
    dos_monitor.fetch_and_store_indicators()

    if verbose:
        print("✓ Full seed complete")


if __name__ == "__main__":
    existing = db.fetch_one("SELECT COUNT(*) as cnt FROM jordan_national_data")
    if existing and existing["cnt"] > 0:
        print(f"Database already has {existing['cnt']} rows. Skipping seed.")
    else:
        print("Seeding database...")
        seed()

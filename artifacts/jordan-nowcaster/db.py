import os
import psycopg2
import psycopg2.extras
from contextlib import contextmanager

DATABASE_URL = os.environ.get("DATABASE_URL")


@contextmanager
def get_conn():
    conn = psycopg2.connect(DATABASE_URL)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def fetch_all(query: str, params=None) -> list[dict]:
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(query, params or ())
            return [dict(r) for r in cur.fetchall()]


def fetch_one(query: str, params=None) -> dict | None:
    with get_conn() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(query, params or ())
            row = cur.fetchone()
            return dict(row) if row else None


def execute(query: str, params=None):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params or ())


# ── Governorates ──────────────────────────────────────────────────────────────

def get_all_governorates() -> list[dict]:
    return fetch_all("SELECT * FROM governorates ORDER BY id")


def get_governorate_by_slug(slug: str) -> dict | None:
    return fetch_one("SELECT * FROM governorates WHERE slug = %s", (slug,))


# ── Geographic hierarchy ──────────────────────────────────────────────────────

def get_neighborhoods_for_governorate(governorate_id: int) -> list[dict]:
    return fetch_all("""
        SELECT gh.*, g.name as gov_name, g.slug as gov_slug
        FROM geographic_hierarchy gh
        JOIN governorates g ON g.id = gh.governorate_id
        WHERE gh.governorate_id = %s
        ORDER BY gh.neighborhood_name
    """, (governorate_id,))


def get_all_neighborhoods() -> list[dict]:
    return fetch_all("""
        SELECT gh.*, g.name as gov_name, g.slug as gov_slug
        FROM geographic_hierarchy gh
        JOIN governorates g ON g.id = gh.governorate_id
        ORDER BY g.id, gh.neighborhood_name
    """)


def get_neighborhood_by_slug(gov_id: int, slug: str) -> dict | None:
    return fetch_one("""
        SELECT * FROM geographic_hierarchy
        WHERE governorate_id = %s AND neighborhood_slug = %s
    """, (gov_id, slug))


def upsert_neighborhood(
    governorate_id: int,
    neighborhood_name: str,
    neighborhood_slug: str,
    lat: float,
    lon: float,
    neighborhood_type: str,
    ntl_baseline: float,
) -> int:
    """Insert or update a neighborhood, return its id."""
    row = fetch_one("""
        INSERT INTO geographic_hierarchy
            (governorate_id, neighborhood_name, neighborhood_slug, lat, lon, neighborhood_type, ntl_baseline)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (governorate_id, neighborhood_slug)
        DO UPDATE SET
            neighborhood_name = EXCLUDED.neighborhood_name,
            lat = EXCLUDED.lat, lon = EXCLUDED.lon,
            neighborhood_type = EXCLUDED.neighborhood_type,
            ntl_baseline = EXCLUDED.ntl_baseline
        RETURNING id
    """, (governorate_id, neighborhood_name, neighborhood_slug, lat, lon, neighborhood_type, ntl_baseline))
    return row["id"] if row else 0


# ── Governorate-level data ─────────────────────────────────────────────────────

def get_latest_data_all() -> list[dict]:
    return fetch_all("""
        SELECT DISTINCT ON (jnd.governorate_id)
            g.id, g.name, g.slug, g.lat, g.lon,
            jnd.ntl_value,
            jnd.listing_urgency_count,
            jnd.avg_car_price,
            jnd.building_permits_count,
            jnd.bank_transactions_count,
            jnd.gold_listings_count,
            jnd.cash_only_count,
            jnd.barter_count,
            jnd.heat_score,
            jnd.shadow_economy_flag,
            jnd.informal_construction_flag,
            jnd.hyper_local_stress_flag,
            jnd.recorded_at
        FROM jordan_national_data jnd
        JOIN governorates g ON g.id = jnd.governorate_id
        WHERE jnd.neighborhood_id IS NULL
        ORDER BY jnd.governorate_id, jnd.recorded_at DESC
    """)


def get_governorate_history(governorate_id: int) -> list[dict]:
    return fetch_all("""
        SELECT jnd.*, g.name
        FROM jordan_national_data jnd
        JOIN governorates g ON g.id = jnd.governorate_id
        WHERE jnd.governorate_id = %s AND jnd.neighborhood_id IS NULL
        ORDER BY jnd.recorded_at ASC
    """, (governorate_id,))


# ── Neighborhood-level data ───────────────────────────────────────────────────

def get_latest_neighborhood_data(governorate_id: int) -> list[dict]:
    return fetch_all("""
        SELECT DISTINCT ON (jnd.neighborhood_id)
            gh.id as nbh_id, gh.neighborhood_name, gh.neighborhood_slug,
            gh.lat, gh.lon, gh.neighborhood_type, gh.ntl_baseline,
            g.name as gov_name, g.slug as gov_slug,
            jnd.ntl_value,
            jnd.listing_urgency_count,
            jnd.avg_car_price,
            jnd.building_permits_count,
            jnd.bank_transactions_count,
            jnd.gold_listings_count,
            jnd.cash_only_count,
            jnd.barter_count,
            jnd.heat_score,
            jnd.shadow_economy_flag,
            jnd.informal_construction_flag,
            jnd.hyper_local_stress_flag,
            jnd.spatial_permit_weight,
            jnd.recorded_at
        FROM jordan_national_data jnd
        JOIN geographic_hierarchy gh ON gh.id = jnd.neighborhood_id
        JOIN governorates g ON g.id = jnd.governorate_id
        WHERE jnd.governorate_id = %s AND jnd.neighborhood_id IS NOT NULL
        ORDER BY jnd.neighborhood_id, jnd.recorded_at DESC
    """, (governorate_id,))


def get_latest_all_neighborhood_data() -> list[dict]:
    return fetch_all("""
        SELECT DISTINCT ON (jnd.neighborhood_id)
            gh.id as nbh_id, gh.neighborhood_name, gh.neighborhood_slug,
            gh.lat, gh.lon, gh.neighborhood_type, gh.ntl_baseline,
            g.id as gov_id, g.name as gov_name, g.slug as gov_slug,
            jnd.ntl_value,
            jnd.listing_urgency_count,
            jnd.avg_car_price,
            jnd.building_permits_count,
            jnd.bank_transactions_count,
            jnd.gold_listings_count,
            jnd.cash_only_count,
            jnd.barter_count,
            jnd.heat_score,
            jnd.shadow_economy_flag,
            jnd.informal_construction_flag,
            jnd.hyper_local_stress_flag,
            jnd.spatial_permit_weight,
            jnd.recorded_at
        FROM jordan_national_data jnd
        JOIN geographic_hierarchy gh ON gh.id = jnd.neighborhood_id
        JOIN governorates g ON g.id = jnd.governorate_id
        WHERE jnd.neighborhood_id IS NOT NULL
        ORDER BY jnd.neighborhood_id, jnd.recorded_at DESC
    """)


def get_neighborhood_history(neighborhood_id: int) -> list[dict]:
    return fetch_all("""
        SELECT jnd.*, gh.neighborhood_name, g.name as gov_name
        FROM jordan_national_data jnd
        JOIN geographic_hierarchy gh ON gh.id = jnd.neighborhood_id
        JOIN governorates g ON g.id = jnd.governorate_id
        WHERE jnd.neighborhood_id = %s
        ORDER BY jnd.recorded_at ASC
    """, (neighborhood_id,))


def get_latest_data_by_neighborhood_name(nbh_name: str) -> dict | None:
    return fetch_one("""
        SELECT DISTINCT ON (jnd.neighborhood_id)
            gh.id as nbh_id, gh.neighborhood_name, gh.neighborhood_slug,
            gh.lat, gh.lon, gh.neighborhood_type,
            g.id as gov_id, g.name as gov_name, g.slug as gov_slug,
            jnd.*
        FROM jordan_national_data jnd
        JOIN geographic_hierarchy gh ON gh.id = jnd.neighborhood_id
        JOIN governorates g ON g.id = jnd.governorate_id
        WHERE gh.neighborhood_name = %s AND jnd.neighborhood_id IS NOT NULL
        ORDER BY jnd.neighborhood_id, jnd.recorded_at DESC
    """, (nbh_name,))


# ── Insert data ───────────────────────────────────────────────────────────────

def insert_data_point(
    governorate_id: int,
    ntl_value: float,
    listing_urgency_count: int,
    avg_car_price: float,
    building_permits_count: int,
    bank_transactions_count: int,
    gold_listings_count: int,
    cash_only_count: int,
    barter_count: int,
    heat_score: float,
    shadow_economy_flag: bool,
    informal_construction_flag: bool,
    hyper_local_stress_flag: bool = False,
    spatial_permit_weight: float = 1.0,
    neighborhood_id: int | None = None,
    neighborhood_name: str | None = None,
    recorded_at: str | None = None,
):
    if recorded_at:
        execute("""
            INSERT INTO jordan_national_data (
                governorate_id, neighborhood_id, neighborhood_name,
                ntl_value, listing_urgency_count, avg_car_price,
                building_permits_count, bank_transactions_count,
                gold_listings_count, cash_only_count, barter_count,
                heat_score, shadow_economy_flag, informal_construction_flag,
                hyper_local_stress_flag, spatial_permit_weight, recorded_at
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            governorate_id, neighborhood_id, neighborhood_name,
            ntl_value, listing_urgency_count, avg_car_price,
            building_permits_count, bank_transactions_count,
            gold_listings_count, cash_only_count, barter_count,
            heat_score, shadow_economy_flag, informal_construction_flag,
            hyper_local_stress_flag, spatial_permit_weight, recorded_at,
        ))
    else:
        execute("""
            INSERT INTO jordan_national_data (
                governorate_id, neighborhood_id, neighborhood_name,
                ntl_value, listing_urgency_count, avg_car_price,
                building_permits_count, bank_transactions_count,
                gold_listings_count, cash_only_count, barter_count,
                heat_score, shadow_economy_flag, informal_construction_flag,
                hyper_local_stress_flag, spatial_permit_weight
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (
            governorate_id, neighborhood_id, neighborhood_name,
            ntl_value, listing_urgency_count, avg_car_price,
            building_permits_count, bank_transactions_count,
            gold_listings_count, cash_only_count, barter_count,
            heat_score, shadow_economy_flag, informal_construction_flag,
            hyper_local_stress_flag, spatial_permit_weight,
        ))


# Backwards-compatible alias used by app.py refresh
def upsert_data_point(
    governorate_id, ntl_value, listing_urgency_count, avg_car_price,
    building_permits_count, bank_transactions_count, gold_listings_count,
    cash_only_count, heat_score, shadow_economy_flag, informal_construction_flag,
    barter_count=0, hyper_local_stress_flag=False, neighborhood_id=None, neighborhood_name=None,
):
    insert_data_point(
        governorate_id, ntl_value, listing_urgency_count, avg_car_price,
        building_permits_count, bank_transactions_count, gold_listings_count,
        cash_only_count, barter_count, heat_score, shadow_economy_flag,
        informal_construction_flag, hyper_local_stress_flag,
        neighborhood_id=neighborhood_id, neighborhood_name=neighborhood_name,
    )


# ── DoS indicators ────────────────────────────────────────────────────────────

def insert_dos_indicator(name: str, value: float, period: str, source_url: str):
    execute("""
        INSERT INTO dos_indicators (indicator_name, indicator_value, period, source_url)
        VALUES (%s, %s, %s, %s)
    """, (name, value, period, source_url))


def get_latest_dos_indicators() -> list[dict]:
    return fetch_all("""
        SELECT DISTINCT ON (indicator_name) *
        FROM dos_indicators
        ORDER BY indicator_name, fetched_at DESC
    """)


# ── Harvest schedule ──────────────────────────────────────────────────────────

def get_harvest_status() -> dict | None:
    return fetch_one("""
        SELECT *, EXTRACT(EPOCH FROM (NOW() - last_run_at)) / 3600 as hours_since_last
        FROM harvest_schedule WHERE scope = 'neighborhood_full'
    """)


def mark_harvest_complete():
    execute("""
        UPDATE harvest_schedule
        SET last_run_at = NOW(), next_run_at = NOW() + INTERVAL '7 days', status = 'ok'
        WHERE scope = 'neighborhood_full'
    """)

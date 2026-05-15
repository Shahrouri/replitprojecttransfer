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


def get_all_governorates() -> list[dict]:
    return fetch_all("SELECT * FROM governorates ORDER BY id")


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
            jnd.heat_score,
            jnd.shadow_economy_flag,
            jnd.informal_construction_flag,
            jnd.recorded_at
        FROM jordan_national_data jnd
        JOIN governorates g ON g.id = jnd.governorate_id
        ORDER BY jnd.governorate_id, jnd.recorded_at DESC
    """)


def get_governorate_history(governorate_id: int) -> list[dict]:
    return fetch_all("""
        SELECT jnd.*, g.name
        FROM jordan_national_data jnd
        JOIN governorates g ON g.id = jnd.governorate_id
        WHERE jnd.governorate_id = %s
        ORDER BY jnd.recorded_at ASC
    """, (governorate_id,))


def get_governorate_by_slug(slug: str) -> dict | None:
    return fetch_one("SELECT * FROM governorates WHERE slug = %s", (slug,))


def upsert_data_point(
    governorate_id: int,
    ntl_value: float,
    listing_urgency_count: int,
    avg_car_price: float,
    building_permits_count: int,
    bank_transactions_count: int,
    gold_listings_count: int,
    cash_only_count: int,
    heat_score: float,
    shadow_economy_flag: bool,
    informal_construction_flag: bool,
):
    execute("""
        INSERT INTO jordan_national_data (
            governorate_id, ntl_value, listing_urgency_count, avg_car_price,
            building_permits_count, bank_transactions_count,
            gold_listings_count, cash_only_count,
            heat_score, shadow_economy_flag, informal_construction_flag,
            recorded_at
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
    """, (
        governorate_id, ntl_value, listing_urgency_count, avg_car_price,
        building_permits_count, bank_transactions_count,
        gold_listings_count, cash_only_count,
        heat_score, shadow_economy_flag, informal_construction_flag,
    ))

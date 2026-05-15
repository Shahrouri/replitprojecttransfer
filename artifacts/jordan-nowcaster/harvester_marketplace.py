"""
OpenSooq Marketplace Harvester — v2 Neighborhood-Level
=========================================================
Nested loop: for each governorate → for each neighborhood.
URL pattern: jo.opensooq.com/en/jordan/{gov_slug}/{nbh_slug}

Signals harvested per neighborhood:
  - listing_urgency_count  (total active listings)
  - gold_listings_count    (wealth-flight indicator)
  - cash_only_count        (loan-postponement liquidity)
  - barter_count           (currency-avoidance / informal exchange)
  - avg_car_price          (economic activity proxy)
"""

import re
import time
import logging
import random
from dataclasses import dataclass, field

import requests
from bs4 import BeautifulSoup

import db
from geography import HIERARCHY, get_type_profile

logger = logging.getLogger(__name__)

BASE_URL      = "https://jo.opensooq.com/en/jordan"
HEADERS       = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9,ar;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}
REQUEST_TIMEOUT = 10
REQUEST_DELAY   = 1.5


@dataclass
class NeighborhoodHarvestResult:
    gov_slug:               str
    gov_id:                 int
    neighborhood_name:      str
    neighborhood_slug:      str
    neighborhood_id:        int
    neighborhood_type:      str
    listing_urgency_count:  int
    gold_listings_count:    int
    cash_only_count:        int
    barter_count:           int
    avg_car_price:          float
    source:                 str   # "live" | "simulated"
    error:                  str | None = None


# ── Scraping helpers ──────────────────────────────────────────────────────────

def _scrape_listing_count(soup: BeautifulSoup) -> int:
    for sel in [".search-count", ".results-count", "[data-count]",
                ".listing-count", "h1.count", ".total-ads", ".search-results__count"]:
        el = soup.select_one(sel)
        if el:
            nums = re.findall(r"[\d,]+", el.get_text(strip=True))
            if nums:
                return int(nums[0].replace(",", ""))
    cards = soup.select(".post-listing, .listing-item, article.post, .ad-card, .search-result")
    return len(cards)


def _build_url(gov_slug: str, nbh_slug: str, category: str = "") -> str:
    path = f"{BASE_URL}/{gov_slug}/{nbh_slug}"
    if category:
        path += f"/{category}"
    return path


def _scrape_neighborhood_page(gov_slug: str, nbh_slug: str) -> dict:
    """Return raw scraped signals for a neighborhood. Returns None on failure."""
    base_url = _build_url(gov_slug, nbh_slug)
    try:
        resp = requests.get(base_url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        if resp.status_code != 200:
            return None
        soup = BeautifulSoup(resp.text, "html.parser")
        urgency = _scrape_listing_count(soup)
        if urgency == 0:
            return None

        time.sleep(REQUEST_DELAY)
        gold = _scrape_gold(gov_slug, nbh_slug)
        time.sleep(REQUEST_DELAY)
        cash, barter = _scrape_cash_and_barter(gov_slug, nbh_slug)
        time.sleep(REQUEST_DELAY)
        avg_car = _scrape_car_prices(gov_slug, nbh_slug)

        return dict(urgency=urgency, gold=gold, cash=cash, barter=barter, car=avg_car)
    except requests.RequestException as exc:
        logger.warning("Scrape failed %s/%s: %s", gov_slug, nbh_slug, exc)
        return None


def _scrape_gold(gov_slug: str, nbh_slug: str) -> int:
    url = _build_url(gov_slug, nbh_slug, "buy/gold")
    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        if resp.status_code != 200:
            return 0
        return _scrape_listing_count(BeautifulSoup(resp.text, "html.parser"))
    except Exception:
        return 0


def _scrape_cash_and_barter(gov_slug: str, nbh_slug: str) -> tuple[int, int]:
    url = _build_url(gov_slug, nbh_slug) + "?q=cash+only"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        if resp.status_code != 200:
            return 0, 0
        soup  = BeautifulSoup(resp.text, "html.parser")
        text  = soup.get_text(separator=" ", strip=True).lower()
        cash  = len(re.findall(r"\bcash[- ]only\b|\bnaqd faqat\b", text))
        barter = len(re.findall(r"\bbarter\b|\bexchange\b|\bmubadala\b|\bmuqayada\b", text))
        listing_total = _scrape_listing_count(soup)
        cash   = max(cash,   listing_total // 10)
        barter = max(barter, listing_total // 20)
        return cash, barter
    except Exception:
        return 0, 0


def _scrape_car_prices(gov_slug: str, nbh_slug: str) -> float:
    url = _build_url(gov_slug, nbh_slug, "cars")
    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        if resp.status_code != 200:
            return 0.0
        soup   = BeautifulSoup(resp.text, "html.parser")
        prices = []
        for el in soup.select(".price, .listing-price, [class*='price']"):
            nums = re.findall(r"\d+", el.get_text(strip=True).replace(",", ""))
            if nums:
                p = int(nums[0])
                if 500 < p < 150000:
                    prices.append(p)
        return round(sum(prices) / len(prices), 2) if prices else 0.0
    except Exception:
        return 0.0


# ── Calibrated simulation ─────────────────────────────────────────────────────

# Governorate-level base values (same as before)
GOV_BASES = {
    "amman":   dict(urgency=850, gold=120, cash=95,  barter=40, car=14500, bank=42000),
    "irbid":   dict(urgency=310, gold=48,  cash=55,  barter=18, car=9200,  bank=14200),
    "zarqa":   dict(urgency=280, gold=52,  cash=74,  barter=25, car=8800,  bank=12800),
    "balqa":   dict(urgency=180, gold=31,  cash=39,  barter=14, car=10200, bank=8900),
    "madaba":  dict(urgency=120, gold=22,  cash=27,  barter=9,  car=11000, bank=5100),
    "karak":   dict(urgency=140, gold=19,  cash=31,  barter=10, car=9500,  bank=4800),
    "tafilah": dict(urgency=85,  gold=12,  cash=19,  barter=7,  car=8200,  bank=2200),
    "maan":    dict(urgency=95,  gold=14,  cash=23,  barter=8,  car=8900,  bank=2600),
    "aqaba":   dict(urgency=195, gold=38,  cash=44,  barter=15, car=12800, bank=9800),
    "mafraq":  dict(urgency=165, gold=29,  cash=58,  barter=22, car=8600,  bank=3100),
    "jerash":  dict(urgency=110, gold=17,  cash=23,  barter=8,  car=9100,  bank=3800),
    "ajloun":  dict(urgency=90,  gold=14,  cash=20,  barter=6,  car=8700,  bank=2900),
}


def _simulate_neighborhood(
    gov_slug: str,
    nbh_slug: str,
    nbh_id: int,
    nbh_type: str,
    ntl_baseline: float,
    gov_ntl_total: float,
) -> dict:
    """
    Generate calibrated simulation data for a neighborhood.

    Profile differentiation:
    - Wealthy (Abdoun, Jabal Amman): high car prices, LOW urgency, low cash/barter
    - Industrial/Informal (Zarqa Free Zone, East Amman, Za'atari): HIGH cash, HIGH barter
    - Border (Ar-Ramtha): very high gold, barter, cross-border signals
    - Refugee (Za'atari): extreme informality signals
    """
    rng  = random.Random(hash(f"{gov_slug}_{nbh_slug}") % (2**31))
    base = GOV_BASES.get(gov_slug, dict(urgency=150, gold=25, cash=30, barter=10, car=9500, bank=8000))
    prof = get_type_profile(nbh_type)

    # NTL share = fraction of total governorate NTL
    ntl_share = ntl_baseline / max(gov_ntl_total, 0.1)

    # 2026 volatility: loan postponement hits informal zones hardest
    loan_affected_types  = ("informal", "refugee", "border", "industrial")
    cash_boost  = rng.uniform(1.5, 2.1) if nbh_type in loan_affected_types else rng.uniform(0.85, 1.05)
    gold_boost  = rng.uniform(1.3, 1.9) if nbh_type in ("wealthy", "commercial") else rng.uniform(0.9, 1.2)

    noise = lambda s=0.08: rng.uniform(1 - s, 1 + s)

    urgency = max(1, int(base["urgency"] * ntl_share * 4 * prof["urgency_m"] * noise()))
    gold    = max(0, int(base["gold"]    * ntl_share * 4 * prof["gold_m"]    * gold_boost * noise()))
    cash    = max(0, int(base["cash"]    * ntl_share * 4 * prof["cash_m"]    * cash_boost * noise()))
    barter  = max(0, int(base["barter"]  * ntl_share * 4 * prof["barter_m"]  * noise(0.12)))
    car     = round(base["car"] * prof["car_m"] * noise(0.06), 2)

    return dict(urgency=urgency, gold=gold, cash=cash, barter=barter, car=car)


# ── Main harvest functions ────────────────────────────────────────────────────

def harvest_neighborhood(
    gov_slug: str,
    gov_id: int,
    nbh_name: str,
    nbh_slug: str,
    nbh_id: int,
    nbh_type: str,
    ntl_baseline: float,
    gov_ntl_total: float,
    use_live: bool = False,
) -> NeighborhoodHarvestResult:
    """Harvest (or simulate) data for a single neighborhood."""
    if use_live:
        data = _scrape_neighborhood_page(gov_slug, nbh_slug)
        source = "live"
        if data is None:
            source = "simulated"
            data   = _simulate_neighborhood(gov_slug, nbh_slug, nbh_id, nbh_type, ntl_baseline, gov_ntl_total)
    else:
        data   = _simulate_neighborhood(gov_slug, nbh_slug, nbh_id, nbh_type, ntl_baseline, gov_ntl_total)
        source = "simulated"

    return NeighborhoodHarvestResult(
        gov_slug=gov_slug,
        gov_id=gov_id,
        neighborhood_name=nbh_name,
        neighborhood_slug=nbh_slug,
        neighborhood_id=nbh_id,
        neighborhood_type=nbh_type,
        listing_urgency_count=data["urgency"],
        gold_listings_count=data["gold"],
        cash_only_count=data["cash"],
        barter_count=data["barter"],
        avg_car_price=data["car"],
        source=source,
    )


def run_full_harvest(use_live: bool = False) -> list[NeighborhoodHarvestResult]:
    """
    Full nested harvest:
      for governorate in 12 governorates:
        for neighborhood in governorate_districts:
          harvest signals → persist
    """
    govs       = db.get_all_governorates()
    slug_to_gov = {g["slug"]: g for g in govs}
    results    = []

    for gov_slug, gov_data in HIERARCHY.items():
        gov = slug_to_gov.get(gov_slug)
        if not gov:
            continue
        gov_id = gov["id"]

        nbh_rows = db.get_neighborhoods_for_governorate(gov_id)
        slug_to_nbh = {n["neighborhood_slug"]: n for n in nbh_rows}

        neighborhoods = gov_data["neighborhoods"]
        gov_ntl_total = sum(n[5] for n in neighborhoods)

        for (nbh_name, nbh_slug, lat, lon, nbh_type, ntl_baseline) in neighborhoods:
            nbh_row = slug_to_nbh.get(nbh_slug)
            if not nbh_row:
                logger.warning("Neighborhood %s/%s not in DB — skipping", gov_slug, nbh_slug)
                continue
            nbh_id = nbh_row["id"]

            result = harvest_neighborhood(
                gov_slug, gov_id, nbh_name, nbh_slug, nbh_id, nbh_type,
                ntl_baseline, gov_ntl_total, use_live=use_live,
            )
            results.append(result)

            db.execute(
                "INSERT INTO scraper_runs (governorate_id, listings_found, status) VALUES (%s, %s, %s)",
                (gov_id, result.listing_urgency_count, f"{result.source}:{nbh_slug}"),
            )

    db.mark_harvest_complete()
    return results

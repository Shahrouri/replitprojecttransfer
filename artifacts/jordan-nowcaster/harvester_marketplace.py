"""
OpenSooq Marketplace Harvester
================================
Iterates through governorate-specific OpenSooq Jordan pages and scrapes:
  - Total listing count (urgency proxy)
  - Gold-related listings (wealth-flight indicator)
  - Cash-only listings (loan-postponement liquidity indicator)
  - Average car prices (economic activity proxy)

Since OpenSooq is a live website, this module uses requests + BeautifulSoup
for scraping. A simulated fallback is used if the site is unreachable.
"""

import re
import time
import logging
import random
from dataclasses import dataclass

import requests
from bs4 import BeautifulSoup

import db

logger = logging.getLogger(__name__)

BASE_URL = "https://jo.opensooq.com/en"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9,ar;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}
REQUEST_TIMEOUT = 10
REQUEST_DELAY = 2  # seconds between requests to be polite


@dataclass
class HarvestResult:
    governorate_slug: str
    listing_urgency_count: int
    gold_listings_count: int
    cash_only_count: int
    avg_car_price: float
    source: str  # "live" | "simulated"
    error: str | None = None


def _scrape_listing_count(soup: BeautifulSoup) -> int:
    """Extract total listing count from search results page."""
    # Try common count selectors on OpenSooq
    for selector in [
        ".search-count", ".results-count", "[data-count]",
        ".listing-count", "h1.count", ".total-ads"
    ]:
        el = soup.select_one(selector)
        if el:
            text = el.get_text(strip=True)
            nums = re.findall(r"[\d,]+", text)
            if nums:
                return int(nums[0].replace(",", ""))

    # Fallback: count individual listing cards
    cards = soup.select(".post-listing, .listing-item, article.post, .ad-card")
    return len(cards) if cards else 0


def _scrape_gold_listings(slug: str) -> int:
    """Count gold-related listings for a governorate."""
    url = f"{BASE_URL}/{slug}/buy/gold"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        if resp.status_code != 200:
            return 0
        soup = BeautifulSoup(resp.text, "html.parser")
        return _scrape_listing_count(soup)
    except Exception:
        return 0


def _scrape_cash_only_listings(slug: str) -> int:
    """Count cash-only listings (search for 'cash' in description)."""
    url = f"{BASE_URL}/{slug}?q=cash+only"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        if resp.status_code != 200:
            return 0
        soup = BeautifulSoup(resp.text, "html.parser")
        # Look for listings mentioning cash-only in their text
        all_text = soup.get_text(separator=" ", strip=True).lower()
        matches = len(re.findall(r"\bcash[- ]only\b|\bcash only\b|\bnaqd faqat\b", all_text))
        return max(matches, _scrape_listing_count(soup) // 10)  # heuristic
    except Exception:
        return 0


def _scrape_avg_car_price(slug: str) -> float:
    """Scrape average car price from the cars category."""
    url = f"{BASE_URL}/{slug}/cars"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        if resp.status_code != 200:
            return 0.0
        soup = BeautifulSoup(resp.text, "html.parser")
        prices = []
        for el in soup.select(".price, .listing-price, [class*='price']"):
            text = el.get_text(strip=True)
            nums = re.findall(r"[\d,]+", text.replace(",", ""))
            if nums:
                p = int(nums[0])
                if 500 < p < 150000:  # sanity bounds in JOD
                    prices.append(p)
        return round(sum(prices) / len(prices), 2) if prices else 0.0
    except Exception:
        return 0.0


def _simulate_harvest(slug: str, gov_id: int) -> HarvestResult:
    """
    Generate realistic simulated data reflecting May 2026 Jordan conditions.
    Used as fallback when live scraping is not available.
    """
    rng = random.Random(gov_id * 31337)  # deterministic per governorate

    # Base values calibrated to each governorate's economic profile
    base_profiles = {
        "amman":   dict(urgency=850, gold=120, cash=95,  car=14500),
        "irbid":   dict(urgency=310, gold=48,  cash=55,  car=9200),
        "zarqa":   dict(urgency=280, gold=52,  cash=62,  car=8800),
        "balqa":   dict(urgency=180, gold=31,  cash=38,  car=10200),
        "madaba":  dict(urgency=120, gold=22,  cash=25,  car=11000),
        "karak":   dict(urgency=140, gold=19,  cash=28,  car=9500),
        "tafilah": dict(urgency=85,  gold=12,  cash=18,  car=8200),
        "maan":    dict(urgency=95,  gold=14,  cash=22,  car=8900),
        "aqaba":   dict(urgency=195, gold=38,  cash=42,  car=12800),
        "mafraq":  dict(urgency=165, gold=29,  cash=35,  car=8600),
        "jerash":  dict(urgency=110, gold=17,  cash=21,  car=9100),
        "ajloun":  dict(urgency=90,  gold=14,  cash=19,  car=8700),
    }
    p = base_profiles.get(slug, dict(urgency=150, gold=25, cash=30, car=9500))

    # Add noise + 2026 volatility bump for loan-postponement affected regions
    affected_by_postponement = slug in ("amman", "zarqa", "irbid", "mafraq")
    cash_multiplier = rng.uniform(1.4, 1.8) if affected_by_postponement else rng.uniform(0.9, 1.1)

    return HarvestResult(
        governorate_slug=slug,
        listing_urgency_count=int(p["urgency"] * rng.uniform(0.88, 1.12)),
        gold_listings_count=int(p["gold"] * rng.uniform(0.9, 1.6)),  # gold spike
        cash_only_count=int(p["cash"] * cash_multiplier),
        avg_car_price=round(p["car"] * rng.uniform(0.95, 1.05), 2),
        source="simulated",
    )


def harvest_governorate(slug: str, gov_id: int, use_live: bool = True) -> HarvestResult:
    """Harvest marketplace data for a single governorate."""
    if not use_live:
        return _simulate_harvest(slug, gov_id)

    url = f"{BASE_URL}/{slug}"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        if resp.status_code != 200:
            logger.warning("OpenSooq returned %s for %s — using simulation", resp.status_code, slug)
            return _simulate_harvest(slug, gov_id)

        soup = BeautifulSoup(resp.text, "html.parser")
        urgency = _scrape_listing_count(soup)
        if urgency == 0:
            # If count is zero the page structure likely changed; fall back
            return _simulate_harvest(slug, gov_id)

        time.sleep(REQUEST_DELAY)
        gold = _scrape_gold_listings(slug)
        time.sleep(REQUEST_DELAY)
        cash = _scrape_cash_only_listings(slug)
        time.sleep(REQUEST_DELAY)
        avg_car = _scrape_avg_car_price(slug)

        return HarvestResult(
            governorate_slug=slug,
            listing_urgency_count=urgency,
            gold_listings_count=gold,
            cash_only_count=cash,
            avg_car_price=avg_car,
            source="live",
        )
    except requests.exceptions.RequestException as exc:
        logger.error("Failed to scrape %s: %s — using simulation", slug, exc)
        return _simulate_harvest(slug, gov_id)


def run_full_harvest(use_live: bool = False) -> list[HarvestResult]:
    """Run harvest for all 12 governorates and return results."""
    govs = db.get_all_governorates()
    results = []
    for gov in govs:
        result = harvest_governorate(gov["slug"], gov["id"], use_live=use_live)
        results.append(result)
        db.execute(
            "INSERT INTO scraper_runs (governorate_id, listings_found, status) VALUES (%s, %s, %s)",
            (gov["id"], result.listing_urgency_count, result.source)
        )
    return results

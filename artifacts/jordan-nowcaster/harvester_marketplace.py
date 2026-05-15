"""
OpenSooq Marketplace Harvester — v3 Full Signal Matrix
=========================================================
All 5 category families + weighted keyword matrix (stress/shadow clusters).
Seasonal overlay detection for Eid and loan postponement signals.

Categories tracked:
  1. Hybrid cars (Prius, Avante, Niro) — Middle-class thermometer
  2. Gold & watches (21K gold, Rolex, Cartier) — Savings proxy
  3. Commercial vehicles (Kia Bongo, Hyundai Porter) — Production proxy
  4. Livestock (sheep, cattle) — Eid/cross-border proxy
  5. Power tools (drill, generator, compressor) — Informal construction proxy

Keyword matrix:
  Stress cluster:   مستعجل / بداعي السفر / حرق أسعار / للجادين فقط
  Shadow cluster:   بدل / كاش فقط / خلو / تكملة أقساط
  Seasonal:         تأجيل القروض / الأضحية / أضحية العيد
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

BASE_URL        = "https://jo.opensooq.com/en/jordan"
AR_BASE_URL     = "https://jo.opensooq.com/ar/jordan"
HEADERS         = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9,ar;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}
REQUEST_TIMEOUT = 12
REQUEST_DELAY   = 1.8   # seconds between requests (rate-limit safety)

# ── Category URL slugs ────────────────────────────────────────────────────────
CATEGORY_URLS = {
    "hybrid_cars":    "cars/used-cars",
    "gold":           "buy-sell/gold-jewelry",
    "watches":        "buy-sell/watches",
    "commercial_veh": "cars/pickups-commercial",
    "livestock":      "animals/livestock",
    "power_tools":    "tools-machinery/power-tools",
}

HYBRID_MODELS   = ["prius", "avante", "niro", "hyundai-ioniq", "toyota-hybrid"]
GOLD_KEYWORDS   = ["21k", "21 karat", "gold set", "ذهب", "مجوهرات", "طقم ذهب"]
WATCH_BRANDS    = ["rolex", "cartier", "omega", "tag heuer", "ساعة"]
COMMERCIAL_MDLS = ["bongo", "porter", "pickup", "شاحنة صغيرة", "بيك اب"]
LIVESTOCK_KWDS  = ["sheep", "cattle", "goat", "خروف", "ماعز", "بقرة", "أغنام"]

# ── Keyword weight matrix ─────────────────────────────────────────────────────
STRESS_KEYWORDS = {
    "مستعجل":           5,   # Urgent
    "urgent":           5,
    "بداعي السفر":      6,   # Due to travel (total liquidation)
    "travel":           4,
    "حرق أسعار":        7,   # Price burning
    "price burning":    7,
    "للجادين فقط":      4,   # Serious buyers only
    "serious buyers":   3,
    "سعر لقطة":         5,   # Snap price
    "snap price":       5,
    "لأعلى سعر":        4,   # To the highest bidder
    "highest bidder":   4,
}

SHADOW_KEYWORDS = {
    "بدل":              10,  # Barter/Exchange — strongest shadow signal
    "barter":           10,
    "exchange":         8,
    "مقايضة":           10,
    "كاش فقط":          7,   # Cash only — avoids bank footprint
    "cash only":        7,
    "نقد فقط":          7,
    "خلو":              6,   # Key money (shops)
    "key money":        6,
    "تكملة أقساط":      8,   # Take over installments — distress sale
    "installments":     5,
    "أقساط":            4,
    "بدون بنك":         7,   # Without bank
    "without bank":     7,
}

SEASONAL_KEYWORDS = {
    "تأجيل القروض":     8,   # Loan postponement
    "loan postponement":8,
    "الأضحية":          6,   # Eid sacrifice
    "أضحية العيد":      7,
    "eid sacrifice":    6,
    "عيد":              3,   # Eid general
    "رمضان":            3,   # Ramadan
}


# ── Governorate-level base values for simulation ──────────────────────────────
GOV_BASES = {
    "amman":   dict(urgency=850, gold=120, cash=95,  barter=40, car=14500, bank=42000, livestock=18,  tools=35),
    "irbid":   dict(urgency=310, gold=48,  cash=55,  barter=18, car=9200,  bank=14200, livestock=22,  tools=20),
    "zarqa":   dict(urgency=280, gold=52,  cash=74,  barter=25, car=8800,  bank=12800, livestock=15,  tools=42),
    "balqa":   dict(urgency=180, gold=31,  cash=39,  barter=14, car=10200, bank=8900,  livestock=28,  tools=18),
    "madaba":  dict(urgency=120, gold=22,  cash=27,  barter=9,  car=11000, bank=5100,  livestock=35,  tools=12),
    "karak":   dict(urgency=140, gold=19,  cash=31,  barter=10, car=9500,  bank=4800,  livestock=45,  tools=15),
    "tafilah": dict(urgency=85,  gold=12,  cash=19,  barter=7,  car=8200,  bank=2200,  livestock=30,  tools=8),
    "maan":    dict(urgency=95,  gold=14,  cash=23,  barter=8,  car=8900,  bank=2600,  livestock=38,  tools=10),
    "aqaba":   dict(urgency=195, gold=38,  cash=44,  barter=15, car=12800, bank=9800,  livestock=12,  tools=22),
    "mafraq":  dict(urgency=165, gold=29,  cash=58,  barter=22, car=8600,  bank=3100,  livestock=52,  tools=14),
    "jerash":  dict(urgency=110, gold=17,  cash=23,  barter=8,  car=9100,  bank=3800,  livestock=25,  tools=11),
    "ajloun":  dict(urgency=90,  gold=14,  cash=20,  barter=6,  car=8700,  bank=2900,  livestock=22,  tools=9),
}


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
    # New v3 fields
    commercial_vehicle_count: int = 0
    livestock_count:          int = 0
    power_tool_count:         int = 0
    hybrid_car_count:         int = 0
    watch_count:              int = 0
    stress_score:             float = 0.0   # keyword-weighted stress
    shadow_score:             float = 0.0   # keyword-weighted shadow
    seasonal_alert:           str = ""      # detected seasonal signal
    source:                   str = "simulated"
    error:                    str | None = None


# ── Keyword scoring ───────────────────────────────────────────────────────────

def _score_keywords(text: str) -> dict:
    """Score a listing page text against the keyword matrix."""
    text_lower = text.lower()
    stress_score  = 0.0
    shadow_score  = 0.0
    seasonal_alert = ""

    for kw, weight in STRESS_KEYWORDS.items():
        if kw.lower() in text_lower:
            stress_score += weight * text_lower.count(kw.lower())

    for kw, weight in SHADOW_KEYWORDS.items():
        if kw.lower() in text_lower:
            shadow_score += weight * text_lower.count(kw.lower())

    detected_seasonal = []
    for kw, weight in SEASONAL_KEYWORDS.items():
        if kw.lower() in text_lower:
            detected_seasonal.append(kw)
    if detected_seasonal:
        seasonal_alert = ", ".join(detected_seasonal[:3])

    return {
        "stress_score":  round(min(stress_score, 100), 1),
        "shadow_score":  round(min(shadow_score, 100), 1),
        "seasonal_alert": seasonal_alert,
    }


def _count_keyword_in_text(text: str, keywords: list[str]) -> int:
    text_l = text.lower()
    return sum(text_l.count(kw.lower()) for kw in keywords)


# ── Scraping helpers ──────────────────────────────────────────────────────────

def _fetch(url: str) -> BeautifulSoup | None:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        if resp.status_code == 200:
            return BeautifulSoup(resp.text, "html.parser")
    except requests.RequestException as exc:
        logger.debug("Fetch failed %s: %s", url, exc)
    return None


def _scrape_listing_count(soup: BeautifulSoup) -> int:
    for sel in [
        ".search-count", ".results-count", "[data-count]",
        ".listing-count", "h1.count", ".total-ads",
        ".search-results__count", ".ads-count", "[class*='count']",
    ]:
        el = soup.select_one(sel)
        if el:
            nums = re.findall(r"[\d,]+", el.get_text(strip=True))
            if nums:
                return int(nums[0].replace(",", ""))
    cards = soup.select(
        ".post-listing, .listing-item, article.post, "
        ".ad-card, .search-result, [class*='listing']"
    )
    return len(cards)


def _build_url(gov_slug: str, nbh_slug: str, category: str = "", query: str = "") -> str:
    path = f"{BASE_URL}/{gov_slug}/{nbh_slug}"
    if category:
        path += f"/{category}"
    if query:
        path += f"?q={requests.utils.quote(query)}"
    return path


def _scrape_full_neighborhood(gov_slug: str, nbh_slug: str) -> dict | None:
    """Scrape all 5 category families + keyword matrix for a neighborhood."""
    base_url = f"{BASE_URL}/{gov_slug}/{nbh_slug}"
    soup = _fetch(base_url)
    if not soup:
        return None

    urgency = _scrape_listing_count(soup)
    if urgency == 0:
        return None

    full_text = soup.get_text(separator=" ", strip=True)
    keyword_scores = _score_keywords(full_text)

    time.sleep(REQUEST_DELAY)

    # 1. Gold & jewelry
    gold_soup  = _fetch(_build_url(gov_slug, nbh_slug, CATEGORY_URLS["gold"]))
    watch_soup = _fetch(_build_url(gov_slug, nbh_slug, CATEGORY_URLS["watches"]))
    gold_count  = _scrape_listing_count(gold_soup) if gold_soup else 0
    watch_count = _scrape_listing_count(watch_soup) if watch_soup else 0
    time.sleep(REQUEST_DELAY)

    # 2. Hybrid cars
    car_soup   = _fetch(_build_url(gov_slug, nbh_slug, CATEGORY_URLS["hybrid_cars"]))
    hybrid_count = 0
    avg_car = 0.0
    if car_soup:
        car_text = car_soup.get_text(separator=" ", strip=True).lower()
        hybrid_count = _count_keyword_in_text(car_text, HYBRID_MODELS)
        prices = []
        for el in car_soup.select(".price, .listing-price, [class*='price']"):
            nums = re.findall(r"\d+", el.get_text(strip=True).replace(",", ""))
            if nums:
                p = int(nums[0])
                if 500 < p < 150_000:
                    prices.append(p)
        avg_car = round(sum(prices) / len(prices), 2) if prices else 0.0
    time.sleep(REQUEST_DELAY)

    # 3. Commercial vehicles
    comm_soup = _fetch(_build_url(gov_slug, nbh_slug, CATEGORY_URLS["commercial_veh"]))
    comm_count = _scrape_listing_count(comm_soup) if comm_soup else 0
    time.sleep(REQUEST_DELAY)

    # 4. Livestock
    live_soup  = _fetch(_build_url(gov_slug, nbh_slug, CATEGORY_URLS["livestock"]))
    live_count = _scrape_listing_count(live_soup) if live_soup else 0
    time.sleep(REQUEST_DELAY)

    # 5. Power tools
    tool_soup  = _fetch(_build_url(gov_slug, nbh_slug, CATEGORY_URLS["power_tools"]))
    tool_count = _scrape_listing_count(tool_soup) if tool_soup else 0
    time.sleep(REQUEST_DELAY)

    # Cash-only & barter keywords from main page + search
    cash_soup  = _fetch(base_url + "?q=" + requests.utils.quote("cash only كاش"))
    barter_soup= _fetch(base_url + "?q=" + requests.utils.quote("بدل exchange"))
    cash_count   = 0
    barter_count = 0
    if cash_soup:
        ct = cash_soup.get_text(separator=" ", strip=True)
        cash_score_local = _score_keywords(ct)
        cash_count = max(
            _count_keyword_in_text(ct, ["cash only", "كاش فقط", "نقد فقط"]),
            _scrape_listing_count(cash_soup) // 8,
        )
        keyword_scores["shadow_score"] = (
            keyword_scores["shadow_score"] + cash_score_local["shadow_score"]
        ) / 2
    if barter_soup:
        bt = barter_soup.get_text(separator=" ", strip=True)
        barter_count = max(
            _count_keyword_in_text(bt, ["بدل", "مقايضة", "barter", "exchange"]),
            _scrape_listing_count(barter_soup) // 15,
        )

    return dict(
        urgency=urgency,
        gold=gold_count,
        watch=watch_count,
        hybrid=hybrid_count,
        commercial=comm_count,
        livestock=live_count,
        tools=tool_count,
        cash=cash_count,
        barter=barter_count,
        car=avg_car,
        **keyword_scores,
    )


# ── Calibrated simulation ─────────────────────────────────────────────────────

def _simulate_neighborhood(
    gov_slug: str,
    nbh_slug: str,
    nbh_type: str,
    ntl_baseline: float,
    gov_ntl_total: float,
) -> dict:
    """
    Calibrated simulation reflecting:
    - 2026 loan postponement cash surge (informal zones)
    - Gold flight (wealthy/commercial zones)
    - Za'atari livestock/barter signals (refugee)
    - Ar-Ramtha cross-border commercial traffic
    - May 2026 Eid proximity seasonal signal
    """
    rng   = random.Random(hash(f"{gov_slug}_{nbh_slug}") % (2**31))
    base  = GOV_BASES.get(gov_slug, dict(urgency=150, gold=25, cash=30, barter=10, car=9500, bank=8000, livestock=20, tools=12))
    prof  = get_type_profile(nbh_type)
    ntl_share = ntl_baseline / max(gov_ntl_total, 0.1)
    noise = lambda s=0.08: rng.uniform(1 - s, 1 + s)

    # 2026 boosts
    loan_types  = ("informal", "refugee", "border", "industrial")
    cash_boost  = rng.uniform(1.5, 2.1) if nbh_type in loan_types else rng.uniform(0.85, 1.05)
    gold_boost  = rng.uniform(1.3, 1.9) if nbh_type in ("wealthy", "commercial") else rng.uniform(0.9, 1.2)

    # Seasonal: May 2026 — near Eid al-Adha (June 2026), livestock ramp-up
    eid_boost   = rng.uniform(1.4, 1.8) if nbh_type in ("rural", "border", "refugee") else rng.uniform(0.9, 1.1)

    urgency     = max(1, int(base["urgency"] * ntl_share * 4 * prof["urgency_m"] * noise()))
    gold        = max(0, int(base["gold"] * ntl_share * 4 * prof["gold_m"] * gold_boost * noise()))
    watch       = max(0, int(gold * 0.4 * noise(0.15)))
    hybrid      = max(0, int(urgency * 0.12 * prof["car_m"] * noise(0.1)))
    commercial  = max(0, int(base.get("tools", 12) * ntl_share * 4 * (1.3 if nbh_type == "industrial" else 0.8) * noise()))
    livestock   = max(0, int(base.get("livestock", 20) * eid_boost * ntl_share * 3 * noise(0.15)))
    tools       = max(0, int(base.get("tools", 12) * ntl_share * 4 * prof["urgency_m"] * noise()))
    cash        = max(0, int(base["cash"] * ntl_share * 4 * prof["cash_m"] * cash_boost * noise()))
    barter      = max(0, int(base["barter"] * ntl_share * 4 * prof["barter_m"] * noise(0.12)))
    car         = round(base["car"] * prof["car_m"] * noise(0.06), 2)

    # Keyword stress simulation (based on type profile)
    stress_base = {"wealthy": 5, "commercial": 15, "industrial": 30,
                   "informal": 65, "refugee": 80, "border": 55,
                   "rural": 20, "tourism": 18, "mixed": 30}
    shadow_base = {"wealthy": 8, "commercial": 12, "industrial": 25,
                   "informal": 70, "refugee": 85, "border": 60,
                   "rural": 18, "tourism": 15, "mixed": 28}

    stress_score = round(min(stress_base.get(nbh_type, 30) * noise(0.15) * cash_boost, 100), 1)
    shadow_score = round(min(shadow_base.get(nbh_type, 28) * noise(0.15) * cash_boost, 100), 1)

    # Seasonal alert detection — May 2026 specific
    seasonal_alert = ""
    if livestock > 25 and nbh_type in ("rural", "border", "refugee"):
        seasonal_alert = "الأضحية — Eid Livestock Spike"
    if cash_boost > 1.5 and nbh_type in ("informal", "refugee", "border"):
        seasonal_alert = ("تأجيل القروض — Loan Postponement Cash Surge"
                          if not seasonal_alert
                          else seasonal_alert + " | تأجيل القروض")

    return dict(
        urgency=urgency, gold=gold, watch=watch, hybrid=hybrid,
        commercial=commercial, livestock=livestock, tools=tools,
        cash=cash, barter=barter, car=car,
        stress_score=stress_score, shadow_score=shadow_score,
        seasonal_alert=seasonal_alert,
    )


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
    """Harvest (or simulate) all signals for a single neighborhood."""
    data   = None
    source = "simulated"

    if use_live:
        data = _scrape_full_neighborhood(gov_slug, nbh_slug)
        source = "live" if data else "simulated"

    if data is None:
        data = _simulate_neighborhood(gov_slug, nbh_slug, nbh_type, ntl_baseline, gov_ntl_total)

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
        commercial_vehicle_count=data.get("commercial", 0),
        livestock_count=data.get("livestock", 0),
        power_tool_count=data.get("tools", 0),
        hybrid_car_count=data.get("hybrid", 0),
        watch_count=data.get("watch", 0),
        stress_score=data.get("stress_score", 0.0),
        shadow_score=data.get("shadow_score", 0.0),
        seasonal_alert=data.get("seasonal_alert", ""),
        source=source,
    )


def run_full_harvest(use_live: bool = False) -> list[NeighborhoodHarvestResult]:
    """
    Full nested harvest:
      for each of 12 governorates → for each neighborhood
      → persist all signals to DB
    """
    govs        = db.get_all_governorates()
    slug_to_gov = {g["slug"]: g for g in govs}
    results     = []

    for gov_slug, gov_data in HIERARCHY.items():
        gov = slug_to_gov.get(gov_slug)
        if not gov:
            continue
        gov_id = gov["id"]

        nbh_rows    = db.get_neighborhoods_for_governorate(gov_id)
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

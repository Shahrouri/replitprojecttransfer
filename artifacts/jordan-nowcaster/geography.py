"""
Geographic Hierarchy — Jordan 12 Governorates + 80 Neighborhoods
==================================================================
All 12 governorates with representative neighborhoods covering:
  - Major urban centers
  - Industrial / free zones
  - Informal settlements
  - Refugee zones (Za'atari, Azraq)
  - Border / cross-border trade towns
  - Rural / agricultural areas
  - Tourism corridors
  - University districts

Neighborhood types:
  wealthy    — affluent residential, high car prices, low urgency
  commercial — business hub, high formal bank activity
  industrial — factories, logistics, moderate informal
  informal   — high cash-only, high barter, low bank activity
  border     — cross-border trade, smuggling risk
  refugee    — informal construction, very low bank activity
  rural      — agricultural, limited formal services
  mixed      — general mixed-use
  tourism    — tourism economy, seasonal patterns
  university — student population, tech-literate
"""

# Format: (neighborhood_name, slug, lat, lon, type, ntl_baseline)
HIERARCHY: dict[str, dict] = {

    # ── AMMAN (12 neighborhoods) ────────────────────────────────────────────
    "amman": {
        "name": "Amman",
        "neighborhoods": [
            ("Abdoun",            "abdoun",            31.9603, 35.8998, "wealthy",    4.2),
            ("Abdali",            "abdali",             31.9700, 35.9225, "commercial", 3.5),
            ("Shmeisani",         "shmeisani",          31.9811, 35.9100, "commercial", 3.8),
            ("Jabal Amman",       "jabal-amman",        31.9544, 35.9189, "wealthy",    3.1),
            ("Al-Sweifieh",       "al-sweifieh",        31.9656, 35.8762, "wealthy",    2.9),
            ("Tla' Al-Ali",       "tlaa-al-ali",        31.9956, 35.8590, "mixed",      2.8),
            ("Marka",             "marka",              31.9887, 36.0042, "mixed",      2.5),
            ("Al-Quwaysimah",     "al-quwaysimah",      32.0289, 36.0144, "informal",   2.2),
            ("East Amman",        "east-amman",         31.9612, 36.0200, "informal",   1.9),
            ("Wadi Sir",          "wadi-sir",           31.9667, 35.8500, "mixed",      1.5),
            ("Jubeiha",           "jubeiha",            32.0139, 35.8736, "university", 2.6),
            ("Tabarbour",         "tabarbour",          32.0333, 35.9333, "informal",   2.1),
        ],
    },

    # ── IRBID (8 neighborhoods) ─────────────────────────────────────────────
    "irbid": {
        "name": "Irbid",
        "neighborhoods": [
            ("Irbid City Center",  "irbid-city-center",  32.5556, 35.8500, "commercial", 4.0),
            ("Ar-Ramtha",          "ar-ramtha",           32.5650, 36.0100, "border",     3.5),
            ("Al-Husn",            "al-husn",             32.4858, 35.8897, "mixed",      2.8),
            ("Bani Kinanah",       "bani-kinanah",        32.6667, 35.7333, "rural",      2.2),
            ("Al-Kura",            "al-kura",             32.3833, 35.7500, "rural",      1.7),
            ("Irbid University",   "irbid-university",    32.5325, 35.8311, "university", 2.4),
            ("Northern Shuna",     "northern-shuna",      32.6167, 35.6167, "rural",      1.9),
            ("Turra",              "turra",               32.6333, 35.9667, "border",     2.0),
        ],
    },

    # ── ZARQA (7 neighborhoods) ─────────────────────────────────────────────
    "zarqa": {
        "name": "Zarqa",
        "neighborhoods": [
            ("Zarqa City Center",  "zarqa-city-center",  32.0728, 36.0879, "industrial", 4.5),
            ("Zarqa Free Zone",    "zarqa-free-zone",    32.0450, 36.1100, "industrial", 3.8),
            ("Russeifa",           "russeifa",            32.0340, 36.0450, "informal",   3.2),
            ("Al-Hashimiyyah",     "al-hashimiyyah",      32.1667, 36.2167, "rural",      2.3),
            ("New Zarqa",          "new-zarqa",           32.0850, 36.1050, "industrial", 3.5),
            ("Awajan",             "awajan",              32.0100, 36.0600, "industrial", 2.9),
            ("Mugaibila",          "mugaibila",           32.1100, 36.0300, "mixed",      2.4),
        ],
    },

    # ── BALQA (6 neighborhoods) ─────────────────────────────────────────────
    "balqa": {
        "name": "Balqa",
        "neighborhoods": [
            ("Salt",               "salt",                32.0375, 35.7278, "commercial", 2.8),
            ("Deir Alla",          "deir-alla",           32.2333, 35.6333, "rural",      2.0),
            ("North Shuna",        "north-shuna",         32.3667, 35.6167, "rural",      2.2),
            ("Fuheis",             "fuheis",              31.9958, 35.8061, "mixed",      2.1),
            ("Mahis",              "mahis",               32.0833, 35.7500, "rural",      1.8),
            ("Baqa'a",             "baqaa",               32.0333, 35.7833, "informal",   2.4),
        ],
    },

    # ── MADABA (5 neighborhoods) ────────────────────────────────────────────
    "madaba": {
        "name": "Madaba",
        "neighborhoods": [
            ("Madaba City Center", "madaba-city-center",  31.7167, 35.7833, "tourism",    2.9),
            ("Dhiban",             "dhiban",               31.5000, 35.6833, "rural",      1.8),
            ("Madaba Plains",      "madaba-plains",        31.7500, 35.8000, "rural",      2.1),
            ("Ma'in",              "main",                 31.6667, 35.6667, "tourism",    1.6),
            ("Mount Nebo",         "mount-nebo",           31.7667, 35.7333, "tourism",    1.4),
        ],
    },

    # ── KARAK (6 neighborhoods) ─────────────────────────────────────────────
    "karak": {
        "name": "Karak",
        "neighborhoods": [
            ("Karak City Center",  "karak-city-center",   31.1817, 35.7050, "commercial", 3.0),
            ("Al-Mazraa",          "al-mazraa",            31.2833, 35.5667, "rural",      2.2),
            ("Al-Qatrana",         "al-qatrana",           30.9667, 36.0500, "rural",      2.0),
            ("Al-Mazar Al-Janubi", "al-mazar-al-janubi",   31.0667, 35.5667, "rural",      1.8),
            ("Mu'ta",              "muta",                 31.0333, 35.6833, "commercial", 2.4),
            ("Safi",               "safi",                 31.0500, 35.4667, "industrial", 2.6),
        ],
    },

    # ── TAFILAH (4 neighborhoods) ───────────────────────────────────────────
    "tafilah": {
        "name": "Tafilah",
        "neighborhoods": [
            ("Tafilah City Center","tafilah-city-center",  30.8393, 35.6022, "commercial", 2.4),
            ("Busayra",            "busayra",               30.7333, 35.6833, "rural",      1.7),
            ("Tafilah South",      "tafilah-south",         30.7667, 35.5500, "rural",      1.5),
            ("Dana",               "dana",                  30.6833, 35.6000, "tourism",    1.2),
        ],
    },

    # ── MA'AN (6 neighborhoods) ─────────────────────────────────────────────
    "maan": {
        "name": "Ma'an",
        "neighborhoods": [
            ("Ma'an City Center",  "maan-city-center",    30.1933, 35.7394, "commercial", 2.2),
            ("Wadi Musa",          "wadi-musa",            30.3278, 35.4778, "tourism",    1.6),
            ("Al-Husayniyyah",     "al-husayniyyah",       29.9000, 35.7833, "rural",      1.0),
            ("Shoubak",            "shoubak",              30.5167, 35.5500, "tourism",    1.3),
            ("Al-Quwayra",         "al-quwayra-maan",     29.8000, 35.2500, "rural",      0.9),
            ("Ma'an Phosphate",    "maan-phosphate",       30.0000, 35.9000, "industrial", 2.8),
        ],
    },

    # ── AQABA (6 neighborhoods) ─────────────────────────────────────────────
    "aqaba": {
        "name": "Aqaba",
        "neighborhoods": [
            ("Aqaba City Center",  "aqaba-city-center",   29.5267, 35.0078, "commercial", 4.8),
            ("Aqaba Industrial",   "aqaba-industrial",    29.4800, 35.0100, "industrial", 4.2),
            ("Aqaba Al-Quwayra",   "aqaba-al-quwayra",    29.8000, 35.2500, "rural",      2.6),
            ("Tala Bay",           "tala-bay",             29.5700, 35.0400, "tourism",    3.2),
            ("Al-Rashid District", "al-rashid",            29.5400, 35.0200, "mixed",      3.0),
            ("Wadi Araba",         "wadi-araba",           29.6000, 35.1500, "border",     1.8),
        ],
    },

    # ── MAFRAQ (7 neighborhoods) ────────────────────────────────────────────
    "mafraq": {
        "name": "Mafraq",
        "neighborhoods": [
            ("Mafraq City Center", "mafraq-city-center",  32.3417, 36.2100, "commercial", 4.1),
            ("Rhaba",              "rhaba",                32.5000, 36.7333, "rural",      3.2),
            ("Al-Badiyah",         "al-badiyah",           32.3333, 37.0000, "informal",   2.8),
            ("Za'atari Area",      "zaatari-area",         32.3500, 36.3167, "refugee",    6.8),
            ("Azraq Camp",         "azraq-camp",           31.8333, 36.7667, "refugee",    5.2),
            ("Al-Ruwaished",       "al-ruwaished",         32.5167, 38.2000, "border",     2.1),
            ("Safawi",             "safawi",               32.1167, 37.1333, "border",     2.4),
        ],
    },

    # ── JERASH (5 neighborhoods) ────────────────────────────────────────────
    "jerash": {
        "name": "Jerash",
        "neighborhoods": [
            ("Jerash City Center", "jerash-city-center",  32.2750, 35.9000, "tourism",    3.4),
            ("Sakib",              "sakib",                32.3333, 35.7500, "rural",      2.5),
            ("Anjara Road",        "anjara-road",          32.3000, 35.7800, "rural",      2.0),
            ("Burma",              "burma",                32.3500, 35.8500, "rural",      1.8),
            ("Suf",                "suf",                  32.2167, 35.8500, "mixed",      2.2),
        ],
    },

    # ── AJLOUN (5 neighborhoods) ────────────────────────────────────────────
    "ajloun": {
        "name": "Ajloun",
        "neighborhoods": [
            ("Ajloun City Center", "ajloun-city-center",  32.3308, 35.7508, "mixed",      2.6),
            ("Anjara",             "anjara",               32.3700, 35.7100, "rural",      1.8),
            ("Rajib",              "rajib",                32.3000, 35.7800, "rural",      1.6),
            ("Oshtafina",          "oshtafina",            32.2833, 35.8000, "rural",      1.5),
            ("Kufranjah",          "kufranjah",            32.3500, 35.7300, "rural",      1.7),
        ],
    },
}


# Economic profile multipliers per neighborhood type
TYPE_PROFILES: dict[str, dict] = {
    "wealthy":    dict(urgency_m=0.40, gold_m=0.60, cash_m=0.35, barter_m=0.20, car_m=1.80, bank_m=1.60),
    "commercial": dict(urgency_m=0.80, gold_m=0.85, cash_m=0.70, barter_m=0.40, car_m=1.20, bank_m=1.40),
    "industrial": dict(urgency_m=1.10, gold_m=1.20, cash_m=1.30, barter_m=1.00, car_m=0.90, bank_m=0.85),
    "informal":   dict(urgency_m=1.60, gold_m=1.50, cash_m=1.80, barter_m=1.70, car_m=0.70, bank_m=0.45),
    "border":     dict(urgency_m=1.30, gold_m=1.40, cash_m=1.50, barter_m=1.60, car_m=0.95, bank_m=0.70),
    "refugee":    dict(urgency_m=1.40, gold_m=1.60, cash_m=1.90, barter_m=2.00, car_m=0.65, bank_m=0.25),
    "rural":      dict(urgency_m=0.60, gold_m=0.70, cash_m=0.80, barter_m=0.90, car_m=0.85, bank_m=0.55),
    "tourism":    dict(urgency_m=0.70, gold_m=0.90, cash_m=0.75, barter_m=0.50, car_m=1.30, bank_m=1.10),
    "mixed":      dict(urgency_m=1.00, gold_m=1.00, cash_m=1.00, barter_m=1.00, car_m=1.00, bank_m=1.00),
    "university": dict(urgency_m=0.90, gold_m=0.70, cash_m=0.85, barter_m=0.60, car_m=1.10, bank_m=1.20),
}


def get_neighborhoods_for_gov(gov_slug: str) -> list[tuple]:
    return HIERARCHY.get(gov_slug, {}).get("neighborhoods", [])


def get_all_neighborhoods_flat() -> list[dict]:
    rows = []
    for gov_slug, gov_data in HIERARCHY.items():
        for (name, slug, lat, lon, ntype, ntl) in gov_data["neighborhoods"]:
            rows.append({
                "gov_slug":     gov_slug,
                "gov_name":     gov_data["name"],
                "name":         name,
                "slug":         slug,
                "lat":          lat,
                "lon":          lon,
                "type":         ntype,
                "ntl_baseline": ntl,
            })
    return rows


def get_type_profile(ntype: str) -> dict:
    return TYPE_PROFILES.get(ntype, TYPE_PROFILES["mixed"])


def total_neighborhoods() -> int:
    return sum(len(v["neighborhoods"]) for v in HIERARCHY.values())

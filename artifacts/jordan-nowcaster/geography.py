"""
Geographic Hierarchy — Jordan 12 Governorates + Neighborhoods
================================================================
Defines all 12 governorates mapped to their major districts/neighborhoods,
with coordinates, economic type classifications, and NTL baseline values.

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
"""

# Full geographic hierarchy
# Format: (neighborhood_name, slug, lat, lon, type, ntl_baseline)
HIERARCHY: dict[str, dict] = {
    "amman": {
        "name": "Amman",
        "neighborhoods": [
            ("Abdoun",         "abdoun",         31.9603, 35.8998, "wealthy",    4.2),
            ("Abdali",         "abdali",          31.9700, 35.9225, "commercial", 3.5),
            ("Shmeisani",      "shmeisani",       31.9811, 35.9100, "commercial", 3.8),
            ("Jabal Amman",    "jabal-amman",     31.9544, 35.9189, "wealthy",    3.1),
            ("Al-Sweifieh",    "al-sweifieh",     31.9656, 35.8762, "wealthy",    2.9),
            ("Tla' Al-Ali",   "tlaa-al-ali",     31.9956, 35.8590, "mixed",      2.8),
            ("Marka",          "marka",           31.9887, 36.0042, "mixed",      2.5),
            ("Al-Quwaysimah", "al-quwaysimah",   32.0289, 36.0144, "informal",   2.2),
            ("East Amman",     "east-amman",      31.9612, 36.0200, "informal",   1.9),
            ("Wadi Sir",       "wadi-sir",        31.9667, 35.8500, "mixed",      1.5),
        ],
    },
    "irbid": {
        "name": "Irbid",
        "neighborhoods": [
            ("City Center",    "city-center",     32.5556, 35.8500, "commercial", 4.0),
            ("Ar-Ramtha",      "ar-ramtha",       32.5650, 36.0100, "border",     3.5),
            ("Al-Husn",        "al-husn",         32.4858, 35.8897, "mixed",      2.8),
            ("Bani Kinanah",   "bani-kinanah",    32.6667, 35.7333, "rural",      2.2),
            ("Al-Kura",        "al-kura",         32.3833, 35.7500, "rural",      1.7),
        ],
    },
    "zarqa": {
        "name": "Zarqa",
        "neighborhoods": [
            ("City Center",    "city-center",     32.0728, 36.0879, "industrial", 4.5),
            ("Zarqa Free Zone","zarqa-free-zone", 32.0450, 36.1100, "industrial", 3.8),
            ("Russeifa",       "russeifa",        32.0340, 36.0450, "informal",   3.2),
            ("Al-Hashimiyyah", "al-hashimiyyah",  32.1667, 36.2167, "rural",      2.3),
        ],
    },
    "balqa": {
        "name": "Balqa",
        "neighborhoods": [
            ("Salt",           "salt",            32.0375, 35.7278, "commercial", 2.8),
            ("Deir Alla",      "deir-alla",       32.2333, 35.6333, "rural",      2.0),
            ("North Shuna",    "north-shuna",     32.3667, 35.6167, "rural",      2.2),
            ("Fuheis",         "fuheis",          31.9958, 35.8061, "mixed",      2.1),
        ],
    },
    "madaba": {
        "name": "Madaba",
        "neighborhoods": [
            ("City Center",    "city-center",     31.7167, 35.7833, "tourism",    2.9),
            ("Dhiban",         "dhiban",          31.5000, 35.6833, "rural",      1.8),
            ("Madaba Plains",  "madaba-plains",   31.7500, 35.8000, "rural",      2.1),
        ],
    },
    "karak": {
        "name": "Karak",
        "neighborhoods": [
            ("City Center",    "city-center",     31.1817, 35.7050, "commercial", 3.0),
            ("Al-Mazraa",      "al-mazraa",       31.2833, 35.5667, "rural",      2.2),
            ("Al-Qatrana",     "al-qatrana",      30.9667, 36.0500, "rural",      2.0),
        ],
    },
    "tafilah": {
        "name": "Tafilah",
        "neighborhoods": [
            ("City Center",    "city-center",     30.8393, 35.6022, "commercial", 2.4),
            ("Busayra",        "busayra",         30.7333, 35.6833, "rural",      1.7),
        ],
    },
    "maan": {
        "name": "Ma'an",
        "neighborhoods": [
            ("City Center",    "city-center",     30.1933, 35.7394, "commercial", 2.2),
            ("Wadi Musa",      "wadi-musa",       30.3278, 35.4778, "tourism",    1.6),
            ("Al-Husayniyyah", "al-husayniyyah",  29.9000, 35.7833, "rural",      1.0),
        ],
    },
    "aqaba": {
        "name": "Aqaba",
        "neighborhoods": [
            ("City Center",    "city-center",     29.5267, 35.0078, "commercial", 4.8),
            ("Industrial Zone","industrial-zone", 29.4800, 35.0100, "industrial", 4.2),
            ("Al-Quwayra",     "al-quwayra",      29.8000, 35.2500, "rural",      2.6),
        ],
    },
    "mafraq": {
        "name": "Mafraq",
        "neighborhoods": [
            ("City Center",    "city-center",     32.3417, 36.2100, "commercial", 4.1),
            ("Rhaba",          "rhaba",           32.5000, 36.7333, "rural",      3.2),
            ("Al-Badiyah",     "al-badiyah",      32.3333, 37.0000, "informal",   2.8),
            ("Za'atari Area", "zaatari-area",    32.3500, 36.3167, "refugee",    6.8),
        ],
    },
    "jerash": {
        "name": "Jerash",
        "neighborhoods": [
            ("City Center",    "city-center",     32.2750, 35.9000, "tourism",    3.4),
            ("Sakib",          "sakib",           32.3333, 35.7500, "rural",      2.5),
        ],
    },
    "ajloun": {
        "name": "Ajloun",
        "neighborhoods": [
            ("City Center",    "city-center",     32.3308, 35.7508, "mixed",      2.6),
            ("Anjara",         "anjara",          32.3700, 35.7100, "rural",      1.8),
        ],
    },
}


# Economic profile multipliers per neighborhood type
# These shape the simulation to produce realistic differentiated signals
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
}


def get_neighborhoods_for_gov(gov_slug: str) -> list[tuple]:
    """Return list of (name, slug, lat, lon, type, ntl_baseline) for a governorate."""
    return HIERARCHY.get(gov_slug, {}).get("neighborhoods", [])


def get_all_neighborhoods_flat() -> list[dict]:
    """Return all neighborhoods as flat list of dicts."""
    rows = []
    for gov_slug, gov_data in HIERARCHY.items():
        for (name, slug, lat, lon, ntype, ntl) in gov_data["neighborhoods"]:
            rows.append({
                "gov_slug": gov_slug,
                "gov_name": gov_data["name"],
                "name": name,
                "slug": slug,
                "lat": lat,
                "lon": lon,
                "type": ntype,
                "ntl_baseline": ntl,
            })
    return rows


def get_type_profile(ntype: str) -> dict:
    return TYPE_PROFILES.get(ntype, TYPE_PROFILES["mixed"])

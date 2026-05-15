"""
Analytics Engine — Governorate Heat Score & Shadow Economy Detection
=======================================================================
Uses the three 2026 volatility signals:
  1. 26% Building Permit Spike (Jan-Feb 2026, DoS)
  2. Gold at 96.2 JOD/gram — cash-to-gold flight indicator
  3. Loan postponement for Armed Forces / Public Security creating
     a temporary liquidity surge detectable via cash-only listings
"""

import numpy as np


# National benchmarks (2026 baselines from DoS / field estimates)
NATIONAL_AVG_PERMITS = 420       # permits per governorate per month (adjusted for pop)
NATIONAL_AVG_BANK_TX = 15000     # bank transactions index per governorate
NATIONAL_AVG_NTL = 12.5          # nW/cm²/sr  night-time light baseline
NATIONAL_AVG_URGENCY = 180       # urgent listings per governorate on OpenSooq
NATIONAL_AVG_GOLD = 45           # gold-related listings per governorate
NATIONAL_AVG_CASH_ONLY = 60      # cash-only listings per governorate

# Permit spike multiplier from DoS 2026 report
PERMIT_SPIKE_FACTOR = 1.26

# Heat score weights (sum = 1.0)
W_NTL = 0.20
W_URGENCY = 0.20
W_PERMIT_RATIO = 0.25    # permits / (bank_tx / 100) ratio — key formal vs informal proxy
W_GOLD = 0.15
W_CASH_ONLY = 0.20


def _norm(value: float, baseline: float, clamp: float = 3.0) -> float:
    """Normalise a value against its national baseline to [0, 1] scale."""
    if baseline == 0:
        return 0.5
    ratio = value / baseline
    # Clamp outliers, map [0, clamp] -> [0, 1]
    return min(ratio / clamp, 1.0)


def compute_heat_score(
    ntl_value: float,
    listing_urgency_count: int,
    building_permits_count: int,
    bank_transactions_count: int,
    gold_listings_count: int,
    cash_only_count: int,
) -> dict:
    """
    Compute the Governorate Heat Score (0–100) and return diagnostic flags.

    Heat Score components:
      - NTL intensity (economic night-time activity)
      - Listing urgency pressure (informal marketplace pressure)
      - Permit / Bank-TX ratio (informal construction proxy after permit spike)
      - Gold listing surge (cash-to-gold flight, wealth concealment)
      - Cash-only listing surge (loan postponement liquidity effect)
    """
    # --- component scores ---
    ntl_score = _norm(ntl_value, NATIONAL_AVG_NTL)
    urgency_score = _norm(listing_urgency_count, NATIONAL_AVG_URGENCY)

    # Permit ratio: high permits + low bank activity = informal construction
    bank_proxy = max(bank_transactions_count / 100, 1)
    permit_ratio = building_permits_count / bank_proxy
    national_permit_ratio = (NATIONAL_AVG_PERMITS * PERMIT_SPIKE_FACTOR) / (NATIONAL_AVG_BANK_TX / 100)
    permit_score = _norm(permit_ratio, national_permit_ratio)

    gold_score = _norm(gold_listings_count, NATIONAL_AVG_GOLD)
    cash_score = _norm(cash_only_count, NATIONAL_AVG_CASH_ONLY)

    raw = (
        W_NTL * ntl_score
        + W_URGENCY * urgency_score
        + W_PERMIT_RATIO * permit_score
        + W_GOLD * gold_score
        + W_CASH_ONLY * cash_score
    )
    heat_score = round(raw * 100, 2)

    # --- shadow economy flag ---
    # Core rule: permits high (above 1.26x national avg) BUT bank activity low
    permits_elevated = building_permits_count > NATIONAL_AVG_PERMITS * PERMIT_SPIKE_FACTOR * 0.9
    bank_depressed = bank_transactions_count < NATIONAL_AVG_BANK_TX * 0.75
    shadow_economy_flag = bool(permits_elevated and bank_depressed)

    # --- informal construction flag ---
    # NTL shows new light but bank records don't show mortgages
    ntl_elevated = ntl_value > NATIONAL_AVG_NTL * 1.15
    informal_construction_flag = bool(ntl_elevated and bank_depressed)

    return {
        "heat_score": heat_score,
        "shadow_economy_flag": shadow_economy_flag,
        "informal_construction_flag": informal_construction_flag,
        "components": {
            "ntl_score": round(ntl_score * 100, 1),
            "urgency_score": round(urgency_score * 100, 1),
            "permit_score": round(permit_score * 100, 1),
            "gold_score": round(gold_score * 100, 1),
            "cash_score": round(cash_score * 100, 1),
        },
        "flags": {
            "permits_elevated": permits_elevated,
            "bank_depressed": bank_depressed,
            "ntl_elevated": ntl_elevated,
        }
    }


def classify_risk(heat_score: float) -> tuple[str, str]:
    """Return (risk_label, hex_colour) for a given heat score."""
    if heat_score >= 70:
        return "CRITICAL", "#d62728"
    elif heat_score >= 50:
        return "HIGH", "#ff7f0e"
    elif heat_score >= 30:
        return "MODERATE", "#e7ba52"
    else:
        return "LOW", "#2ca02c"


def get_signal_interpretation(row: dict) -> list[str]:
    """Return plain-language signal interpretations for a governorate."""
    signals = []

    if row.get("shadow_economy_flag"):
        signals.append(
            "⚠️ **High Shadow Economy**: Building permits are elevated but bank "
            "transactions are depressed — strong indicator of informal economic activity."
        )
    if row.get("informal_construction_flag"):
        signals.append(
            "🏗️ **Informal Construction Detected**: Satellite NTL shows new light "
            "emission consistent with construction activity, but no corresponding "
            "mortgage or bank financing is recorded."
        )
    if row.get("gold_listings_count", 0) > NATIONAL_AVG_GOLD * 1.5:
        signals.append(
            f"🥇 **Gold Flight Signal**: {row['gold_listings_count']} gold-related "
            "listings detected (gold at 96.2 JOD/gram in May 2026). Residents may be "
            "converting cash savings into physical gold — classic wealth-concealment behaviour."
        )
    if row.get("cash_only_count", 0) > NATIONAL_AVG_CASH_ONLY * 1.4:
        signals.append(
            f"💵 **Cash Liquidity Surge**: {row['cash_only_count']} cash-only listings "
            "detected. Consistent with the May 2026 loan postponement for Armed Forces "
            "and Public Security personnel creating a temporary cash surplus."
        )
    if row.get("building_permits_count", 0) > NATIONAL_AVG_PERMITS * PERMIT_SPIKE_FACTOR:
        signals.append(
            f"📋 **Permit Spike**: {row['building_permits_count']} permits recorded — "
            "above the 26% national surge baseline. Cross-reference with NTL and bank "
            "data to assess formality of construction."
        )
    if not signals:
        signals.append("✅ No major shadow economy signals detected in this period.")
    return signals

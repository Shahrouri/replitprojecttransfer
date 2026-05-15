"""
Analytics Engine — Heat Score, Shadow Economy, Spatial Disaggregation
=======================================================================
v2: Adds neighborhood-level spatial weighting and Hyper-Local Stress flag.

Key 2026 signals:
  1. 26% Building Permit Spike (Jan-Feb 2026, DoS)
  2. Gold at 96.2 JOD/gram — cash-to-gold flight
  3. Loan postponement for Armed Forces / Public Security — cash-only surge
"""

import numpy as np

# ── National benchmarks (DoS 2026 baselines) ──────────────────────────────────
NATIONAL_AVG_PERMITS   = 420
NATIONAL_AVG_BANK_TX   = 15000
NATIONAL_AVG_NTL       = 12.5     # nW/cm²/sr
NATIONAL_AVG_URGENCY   = 180
NATIONAL_AVG_GOLD      = 45
NATIONAL_AVG_CASH_ONLY = 60
NATIONAL_AVG_BARTER    = 25

# Per-neighborhood baselines (proportionally smaller)
NBH_AVG_URGENCY   = 35
NBH_AVG_GOLD      = 9
NBH_AVG_CASH_ONLY = 12
NBH_AVG_BARTER    = 5

PERMIT_SPIKE_FACTOR = 1.26

# Heat score weights
W_NTL          = 0.20
W_URGENCY      = 0.20
W_PERMIT_RATIO = 0.25
W_GOLD         = 0.15
W_CASH_ONLY    = 0.20


def _norm(value: float, baseline: float, clamp: float = 3.0) -> float:
    if baseline == 0:
        return 0.5
    return min((value / baseline) / clamp, 1.0)


# ── Core heat score ────────────────────────────────────────────────────────────

def compute_heat_score(
    ntl_value: float,
    listing_urgency_count: int,
    building_permits_count: int,
    bank_transactions_count: int,
    gold_listings_count: int,
    cash_only_count: int,
    is_neighborhood: bool = False,
) -> dict:
    """
    Compute Heat Score (0–100) with component breakdown and diagnostic flags.
    `is_neighborhood=True` uses tighter baselines for sub-governorate data.
    """
    avg_urgency   = NBH_AVG_URGENCY   if is_neighborhood else NATIONAL_AVG_URGENCY
    avg_gold      = NBH_AVG_GOLD      if is_neighborhood else NATIONAL_AVG_GOLD
    avg_cash_only = NBH_AVG_CASH_ONLY if is_neighborhood else NATIONAL_AVG_CASH_ONLY

    ntl_score     = _norm(ntl_value, NATIONAL_AVG_NTL)
    urgency_score = _norm(listing_urgency_count, avg_urgency)

    bank_proxy    = max(bank_transactions_count / 100, 1)
    permit_ratio  = building_permits_count / bank_proxy
    nat_ratio     = (NATIONAL_AVG_PERMITS * PERMIT_SPIKE_FACTOR) / (NATIONAL_AVG_BANK_TX / 100)
    permit_score  = _norm(permit_ratio, nat_ratio)

    gold_score    = _norm(gold_listings_count, avg_gold)
    cash_score    = _norm(cash_only_count, avg_cash_only)

    raw = (
        W_NTL * ntl_score
        + W_URGENCY * urgency_score
        + W_PERMIT_RATIO * permit_score
        + W_GOLD * gold_score
        + W_CASH_ONLY * cash_score
    )
    heat_score = round(raw * 100, 2)

    permits_elevated = building_permits_count > NATIONAL_AVG_PERMITS * PERMIT_SPIKE_FACTOR * 0.9
    bank_depressed   = bank_transactions_count < NATIONAL_AVG_BANK_TX * 0.75
    ntl_elevated     = ntl_value > NATIONAL_AVG_NTL * 1.15

    shadow_economy_flag       = bool(permits_elevated and bank_depressed)
    informal_construction_flag = bool(ntl_elevated and bank_depressed)

    return {
        "heat_score": heat_score,
        "shadow_economy_flag": shadow_economy_flag,
        "informal_construction_flag": informal_construction_flag,
        "components": {
            "ntl_score":     round(ntl_score * 100, 1),
            "urgency_score": round(urgency_score * 100, 1),
            "permit_score":  round(permit_score * 100, 1),
            "gold_score":    round(gold_score * 100, 1),
            "cash_score":    round(cash_score * 100, 1),
        },
        "flags": {
            "permits_elevated": permits_elevated,
            "bank_depressed":   bank_depressed,
            "ntl_elevated":     ntl_elevated,
        },
    }


# ── Spatial disaggregation ─────────────────────────────────────────────────────

def distribute_permits_by_ntl(
    gov_total_permits: int,
    neighborhoods: list[dict],
) -> dict[str, int]:
    """
    Distribute governorate-level building permits across neighborhoods
    proportionally by their NTL radiance (spatial weighting).

    Formula: Nbh Permits = Gov Total × (Nbh NTL / Σ Gov NTL)

    Args:
        gov_total_permits: total permits for the governorate
        neighborhoods: list of dicts with 'slug' and 'ntl_value' or 'ntl_baseline'

    Returns:
        dict mapping neighborhood slug → allocated permit count
    """
    total_ntl = sum(n.get("ntl_value") or n.get("ntl_baseline", 1.0) for n in neighborhoods)
    if total_ntl == 0:
        total_ntl = len(neighborhoods)

    result = {}
    for nbh in neighborhoods:
        ntl = nbh.get("ntl_value") or nbh.get("ntl_baseline", 1.0)
        weight = ntl / total_ntl
        result[nbh["slug"]] = max(1, round(gov_total_permits * weight))
    return result


def compute_spatial_permit_weight(nbh_ntl: float, gov_total_ntl: float) -> float:
    """Return the fractional NTL share for spatial permit allocation."""
    if gov_total_ntl == 0:
        return 0.0
    return round(nbh_ntl / gov_total_ntl, 4)


# ── Hyper-Local Stress flag ────────────────────────────────────────────────────

def compute_hyper_local_stress(
    nbh_urgency: int,
    gov_avg_urgency: float,
) -> bool:
    """
    Trigger when a neighborhood's urgency score is >50% higher than
    its parent governorate's average urgency.
    """
    if gov_avg_urgency == 0:
        return False
    return nbh_urgency > gov_avg_urgency * 1.5


# ── Risk classification ────────────────────────────────────────────────────────

def classify_risk(heat_score: float) -> tuple[str, str]:
    if heat_score >= 70:
        return "CRITICAL", "#d62728"
    elif heat_score >= 50:
        return "HIGH", "#ff7f0e"
    elif heat_score >= 30:
        return "MODERATE", "#e7ba52"
    else:
        return "LOW", "#2ca02c"


def shadow_economy_gap(row_a: dict, row_b: dict) -> dict:
    """
    Compute a Shadow Economy Gap score between two neighborhoods.
    Higher gap = more divergence in informality.
    """
    def informality_index(r: dict) -> float:
        permits = r.get("building_permits_count", 0) or 0
        bank    = r.get("bank_transactions_count", 1) or 1
        cash    = r.get("cash_only_count", 0) or 0
        barter  = r.get("barter_count", 0) or 0
        ntl     = r.get("ntl_value", 1) or 1
        return (permits / bank) * 100 + (cash + barter * 1.5) / max(ntl, 0.1)

    idx_a = informality_index(row_a)
    idx_b = informality_index(row_b)
    gap   = abs(idx_a - idx_b)
    more_informal = row_a.get("neighborhood_name") if idx_a > idx_b else row_b.get("neighborhood_name")

    return {
        "index_a":      round(idx_a, 2),
        "index_b":      round(idx_b, 2),
        "gap":          round(gap, 2),
        "more_informal": more_informal,
        "severity":     "HIGH" if gap > 50 else "MODERATE" if gap > 20 else "LOW",
    }


# ── Signal interpretation ──────────────────────────────────────────────────────

def get_signal_interpretation(row: dict, is_neighborhood: bool = False) -> list[str]:
    """Return plain-language signal interpretations."""
    signals = []
    name    = row.get("neighborhood_name") or row.get("name", "This area")
    avg_gold      = NBH_AVG_GOLD * 1.5      if is_neighborhood else NATIONAL_AVG_GOLD * 1.5
    avg_cash_only = NBH_AVG_CASH_ONLY * 1.4 if is_neighborhood else NATIONAL_AVG_CASH_ONLY * 1.4

    if row.get("hyper_local_stress_flag"):
        signals.append(
            f"🔴 **Hyper-Local Stress**: {name}'s marketplace urgency is over 50% "
            "higher than its parent governorate average — highly concentrated informal pressure."
        )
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
    if (row.get("gold_listings_count") or 0) > avg_gold:
        signals.append(
            f"🥇 **Gold Flight Signal**: {row.get('gold_listings_count')} gold-related "
            "listings detected (gold at 96.2 JOD/gram in May 2026). Residents may be "
            "converting cash savings into physical gold."
        )
    if (row.get("cash_only_count") or 0) > avg_cash_only:
        signals.append(
            f"💵 **Cash Liquidity Surge** in {name}: {row.get('cash_only_count')} "
            "cash-only listings — consistent with the May 2026 Armed Forces loan postponement."
        )
    if (row.get("barter_count") or 0) > (NBH_AVG_BARTER * 2 if is_neighborhood else NATIONAL_AVG_BARTER * 2):
        signals.append(
            f"🔄 **Barter Activity**: {row.get('barter_count')} exchange/barter listings "
            "indicate currency avoidance and informal exchange networks."
        )
    if (row.get("building_permits_count") or 0) > NATIONAL_AVG_PERMITS * PERMIT_SPIKE_FACTOR:
        signals.append(
            f"📋 **Permit Spike**: {row.get('building_permits_count')} permits recorded — "
            "above the +26% national surge baseline. Cross-reference NTL and bank data."
        )
    if row.get("neighborhood_type") in ("refugee", "informal") and (row.get("ntl_value") or 0) > 5.0:
        signals.append(
            "🏕️ **Refugee/Informal Zone NTL**: Elevated night-time light in this "
            "informal settlement suggests undocumented construction activity."
        )

    if not signals:
        signals.append("✅ No major shadow economy signals detected in this period.")
    return signals

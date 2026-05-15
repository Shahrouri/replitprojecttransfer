"""
Analytics Engine — v3 Real Data + Keyword Matrix
=================================================
Heat Score, Shadow Economy, Spatial Disaggregation, Keyword Stress/Shadow scoring.

Key 2026 signals:
  1. +26% Building Permit Spike (Jan-Feb 2026, DoS confirmed)
  2. Gold at 96.2 JOD/gram — cash-to-gold flight
  3. Loan postponement for Armed Forces / Public Security — cash-only surge
  4. JoPACC: 11.83M mobile wallet tx/month nationally
  5. Near Eid al-Adha (June 2026) — livestock price spike signal
"""

import numpy as np

# ── National benchmarks (DoS/JoPACC/CBJ 2026) ────────────────────────────────
NATIONAL_AVG_PERMITS    = 420
NATIONAL_AVG_BANK_TX    = 15_000
NATIONAL_AVG_NTL        = 12.5      # nW/cm²/sr (VIIRS VNP46A2 Jordan avg)
NATIONAL_AVG_URGENCY    = 180
NATIONAL_AVG_GOLD       = 45
NATIONAL_AVG_CASH_ONLY  = 60
NATIONAL_AVG_BARTER     = 25
NATIONAL_AVG_STRESS     = 30.0      # keyword stress index baseline
NATIONAL_AVG_SHADOW_KW  = 25.0      # keyword shadow index baseline

# Per-neighborhood (proportionally tighter)
NBH_AVG_URGENCY   = 35
NBH_AVG_GOLD      = 9
NBH_AVG_CASH_ONLY = 12
NBH_AVG_BARTER    = 5
NBH_AVG_STRESS    = 28.0
NBH_AVG_SHADOW_KW = 22.0

PERMIT_SPIKE_FACTOR = 1.26  # DoS Jan-Feb 2026: +26% national

# ── Heat score weights (updated for v3 with keyword signals) ──────────────────
W_NTL          = 0.15   # satellite NTL
W_URGENCY      = 0.15   # listing urgency
W_PERMIT_RATIO = 0.20   # permits vs banking
W_GOLD         = 0.12   # gold listings
W_CASH_ONLY    = 0.15   # cash-only demand
W_STRESS_KW    = 0.13   # keyword stress score
W_SHADOW_KW    = 0.10   # keyword shadow score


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
    stress_score: float = 0.0,
    shadow_score: float = 0.0,
) -> dict:
    """
    Compute Heat Score (0–100) with component breakdown and diagnostic flags.
    v3: adds keyword stress/shadow components to the weighted formula.
    """
    avg_urgency   = NBH_AVG_URGENCY   if is_neighborhood else NATIONAL_AVG_URGENCY
    avg_gold      = NBH_AVG_GOLD      if is_neighborhood else NATIONAL_AVG_GOLD
    avg_cash_only = NBH_AVG_CASH_ONLY if is_neighborhood else NATIONAL_AVG_CASH_ONLY
    avg_stress    = NBH_AVG_STRESS    if is_neighborhood else NATIONAL_AVG_STRESS
    avg_shadow    = NBH_AVG_SHADOW_KW if is_neighborhood else NATIONAL_AVG_SHADOW_KW

    ntl_score     = _norm(ntl_value, NATIONAL_AVG_NTL)
    urgency_score = _norm(listing_urgency_count, avg_urgency)

    bank_proxy   = max(bank_transactions_count / 100, 1)
    permit_ratio = building_permits_count / bank_proxy
    nat_ratio    = (NATIONAL_AVG_PERMITS * PERMIT_SPIKE_FACTOR) / (NATIONAL_AVG_BANK_TX / 100)
    permit_score = _norm(permit_ratio, nat_ratio)

    gold_score    = _norm(gold_listings_count, avg_gold)
    cash_score    = _norm(cash_only_count, avg_cash_only)
    stress_norm   = _norm(stress_score, avg_stress)
    shadow_norm   = _norm(shadow_score, avg_shadow)

    raw = (
        W_NTL          * ntl_score
        + W_URGENCY    * urgency_score
        + W_PERMIT_RATIO * permit_score
        + W_GOLD       * gold_score
        + W_CASH_ONLY  * cash_score
        + W_STRESS_KW  * stress_norm
        + W_SHADOW_KW  * shadow_norm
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
            "stress_score":  round(stress_norm * 100, 1),
            "shadow_kw":     round(shadow_norm * 100, 1),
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
    """
    total_ntl = sum(n.get("ntl_value") or n.get("ntl_baseline", 1.0) for n in neighborhoods)
    if total_ntl == 0:
        total_ntl = len(neighborhoods)

    result = {}
    for nbh in neighborhoods:
        ntl    = nbh.get("ntl_value") or nbh.get("ntl_baseline", 1.0)
        weight = ntl / total_ntl
        result[nbh["slug"]] = max(1, round(gov_total_permits * weight))
    return result


def compute_spatial_permit_weight(nbh_ntl: float, gov_total_ntl: float) -> float:
    if gov_total_ntl == 0:
        return 0.0
    return round(nbh_ntl / gov_total_ntl, 4)


# ── Hyper-Local Stress flag ────────────────────────────────────────────────────

def compute_hyper_local_stress(
    nbh_urgency: int,
    gov_avg_urgency: float,
) -> bool:
    """Trigger when neighborhood urgency is >50% above parent governorate average."""
    if gov_avg_urgency == 0:
        return False
    return nbh_urgency > gov_avg_urgency * 1.5


# ── Seasonal signal detection ──────────────────────────────────────────────────

def detect_seasonal_signals(
    livestock_count: int,
    cash_only_count: int,
    barter_count: int,
    nbh_type: str,
    seasonal_alert_raw: str = "",
) -> list[dict]:
    """
    Detect and classify seasonal economic signals for banner display.
    Returns list of {signal, severity, description} dicts.
    """
    signals = []

    # Eid al-Adha signal (June 2026 — May is pre-Eid ramp)
    if livestock_count > 30 or "أضحية" in seasonal_alert_raw or "eid" in seasonal_alert_raw.lower():
        signals.append({
            "signal": "Eid al-Adha Livestock Ramp",
            "severity": "INFO",
            "icon": "🐑",
            "description": (
                f"Livestock listings elevated ({livestock_count} units). "
                "Pre-Eid al-Adha demand surge detected — June 2026 proximity. "
                "Cross-border livestock trade from Mafraq/Ramtha may be active."
            ),
        })

    # Loan postponement cash flush
    if ("تأجيل" in seasonal_alert_raw or cash_only_count > 80
            or nbh_type in ("informal", "refugee") and cash_only_count > 40):
        signals.append({
            "signal": "Loan Postponement Cash Surge",
            "severity": "WARN",
            "icon": "💵",
            "description": (
                f"Cash-only listings elevated ({cash_only_count} units). "
                "Consistent with Armed Forces / Public Security loan postponement (May 2026). "
                "Sellers avoiding bank footprint — possible debt-collector avoidance."
            ),
        })

    # Barter economy signal
    if barter_count > 20 or "بدل" in seasonal_alert_raw:
        signals.append({
            "signal": "Barter Economy Active",
            "severity": "WARN",
            "icon": "🔄",
            "description": (
                f"Barter/exchange listings: {barter_count}. "
                "Currency avoidance detected — unrecorded transactions likely. "
                "Common in informal zones during credit crunches."
            ),
        })

    return signals


# ── Risk classification ────────────────────────────────────────────────────────

def classify_risk(heat_score: float) -> tuple[str, str]:
    if heat_score >= 70:
        return "CRITICAL", "#ff2a2a"
    elif heat_score >= 50:
        return "HIGH", "#ff7f0e"
    elif heat_score >= 30:
        return "MODERATE", "#e7ba52"
    else:
        return "LOW", "#00C851"


def shadow_economy_gap(row_a: dict, row_b: dict) -> dict:
    """Compute Shadow Economy Gap score between two neighborhoods."""
    def informality_index(r: dict) -> float:
        permits = r.get("building_permits_count", 0) or 0
        bank    = r.get("bank_transactions_count", 1) or 1
        cash    = r.get("cash_only_count", 0) or 0
        barter  = r.get("barter_count", 0) or 0
        ntl     = r.get("ntl_value", 1) or 1
        shadow  = r.get("shadow_score", 0) or 0
        return (permits / bank) * 100 + (cash + barter * 1.5) / max(ntl, 0.1) + shadow * 0.5

    idx_a = informality_index(row_a)
    idx_b = informality_index(row_b)
    gap   = abs(idx_a - idx_b)
    more_informal = (
        row_a.get("neighborhood_name") if idx_a > idx_b else row_b.get("neighborhood_name")
    )
    return {
        "index_a":       round(idx_a, 2),
        "index_b":       round(idx_b, 2),
        "gap":           round(gap, 2),
        "more_informal": more_informal,
        "severity":      "HIGH" if gap > 50 else "MODERATE" if gap > 20 else "LOW",
    }


# ── Signal interpretation ──────────────────────────────────────────────────────

def get_signal_interpretation(row: dict, is_neighborhood: bool = False) -> list[str]:
    """Return plain-language signal interpretations."""
    signals = []
    name         = row.get("neighborhood_name") or row.get("name", "This area")
    avg_gold     = NBH_AVG_GOLD * 1.5      if is_neighborhood else NATIONAL_AVG_GOLD * 1.5
    avg_cash     = NBH_AVG_CASH_ONLY * 1.4 if is_neighborhood else NATIONAL_AVG_CASH_ONLY * 1.4

    if row.get("hyper_local_stress_flag"):
        signals.append(
            f"🔴 **Hyper-Local Stress**: {name}'s urgency is >50% above "
            "parent governorate average — concentrated informal pressure."
        )
    if row.get("shadow_economy_flag"):
        signals.append(
            "⚠️ **Shadow Economy Flag**: Permits elevated + bank transactions "
            "depressed — strong informal activity indicator."
        )
    if row.get("informal_construction_flag"):
        signals.append(
            "🏗️ **Informal Construction**: NTL elevated but no bank financing — "
            "undocumented construction activity detected via satellite."
        )
    if (row.get("gold_listings_count") or 0) > avg_gold:
        signals.append(
            f"🥇 **Gold Flight**: {row.get('gold_listings_count')} gold listings. "
            "Gold at 96.2 JOD/gram (May 2026) — residents converting cash to gold."
        )
    if (row.get("cash_only_count") or 0) > avg_cash:
        signals.append(
            f"💵 **Cash Surge** in {name}: {row.get('cash_only_count')} cash-only "
            "listings — consistent with Armed Forces loan postponement (May 2026)."
        )
    if (row.get("barter_count") or 0) > (NBH_AVG_BARTER * 2 if is_neighborhood else NATIONAL_AVG_BARTER * 2):
        signals.append(
            f"🔄 **Barter Network**: {row.get('barter_count')} exchange listings — "
            "currency avoidance and unrecorded informal exchange active."
        )
    shadow_kw = row.get("shadow_score") or 0
    if shadow_kw > 50:
        signals.append(
            f"🌑 **High Shadow Keyword Index** ({shadow_kw:.0f}/100): "
            "بدل / كاش فقط / تكملة أقساط clusters detected in listing descriptions — "
            "strong informal transaction signal."
        )
    stress_kw = row.get("stress_score") or 0
    if stress_kw > 55:
        signals.append(
            f"📉 **Stress Keyword Spike** ({stress_kw:.0f}/100): "
            "مستعجل / حرق أسعار / للجادين فقط clusters elevated — "
            "sellers facing liquidity pressure."
        )
    if row.get("neighborhood_type") in ("refugee", "informal") and (row.get("ntl_value") or 0) > 5.0:
        signals.append(
            "🏕️ **Informal Zone NTL Elevated**: Satellite light in refugee/informal "
            "settlement suggests undocumented construction or generator activity."
        )
    if not signals:
        signals.append("✅ No major shadow economy signals detected in this period.")
    return signals

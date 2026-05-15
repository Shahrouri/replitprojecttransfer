"""
Jordan National Economic Nowcaster
====================================
Streamlit BI Dashboard — 12 Governorates
Monitors formal vs. informal economy using:
  - Satellite NTL (night-time light radiance)
  - OpenSooq marketplace pressure
  - DoS official building permits & bank transactions
"""

import os
import sys
import time
import datetime

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# Bootstrap: ensure DB is seeded on first run
import db
import analytics
import harvester_marketplace as harvester

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Jordan Economic Nowcaster",
    page_icon="🇯🇴",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Seed check (runs once) ──────────────────────────────────────────────────────
@st.cache_resource
def ensure_seeded():
    try:
        row = db.fetch_one("SELECT COUNT(*) as cnt FROM jordan_national_data")
        if row and row["cnt"] == 0:
            import seed_data
            seed_data.seed(verbose=False)
    except Exception as e:
        st.error(f"Database error: {e}")

ensure_seeded()

# ── Data loaders ────────────────────────────────────────────────────────────────
@st.cache_data(ttl=60)
def load_latest():
    return db.get_latest_data_all()

@st.cache_data(ttl=60)
def load_history(gov_id: int):
    return db.get_governorate_history(gov_id)

@st.cache_data(ttl=60)
def load_govs():
    return db.get_all_governorates()

# ── Helpers ─────────────────────────────────────────────────────────────────────
def heat_colour(score):
    label, colour = analytics.classify_risk(score)
    return label, colour

def df_latest() -> pd.DataFrame:
    rows = load_latest()
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    df["risk_label"] = df["heat_score"].apply(lambda s: analytics.classify_risk(s)[0])
    df["risk_colour"] = df["heat_score"].apply(lambda s: analytics.classify_risk(s)[1])
    df["shadow_flag_str"] = df["shadow_economy_flag"].apply(lambda x: "YES" if x else "No")
    df["informal_flag_str"] = df["informal_construction_flag"].apply(lambda x: "YES" if x else "No")
    return df

# ── Sidebar ─────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.image(
        "https://upload.wikimedia.org/wikipedia/commons/thumb/c/c0/Flag_of_Jordan.svg/240px-Flag_of_Jordan.svg.png",
        width=200,
    )
    st.title("🇯🇴 Nowcaster")
    st.markdown("**Jordan National Economic Nowcaster**")
    st.markdown("*Formal vs. Informal Economy Monitor*")
    st.divider()

    govs = load_govs()
    gov_names = ["🗺️ All Governorates"] + [g["name"] for g in govs]
    selected_name = st.selectbox("Select Governorate", gov_names)
    is_all = selected_name == "🗺️ All Governorates"

    st.divider()
    st.markdown("**2026 Live Signals**")
    st.info("📋 Permit spike: **+26%** (Jan-Feb 2026, DoS)")
    st.warning("🥇 Gold: **96.2 JOD/gram** (May 2026)")
    st.error("💵 Loan postponement: Armed Forces & Public Security (May 2026)")

    st.divider()
    if st.button("🔄 Refresh Marketplace Data", use_container_width=True):
        with st.spinner("Harvesting OpenSooq..."):
            results = harvester.run_full_harvest(use_live=False)
            for r in results:
                gov = db.get_governorate_by_slug(r.governorate_slug)
                if not gov:
                    continue
                sim_ntl = db.fetch_one(
                    "SELECT ntl_value FROM jordan_national_data WHERE governorate_id=%s ORDER BY recorded_at DESC LIMIT 1",
                    (gov["id"],)
                )
                ntl = sim_ntl["ntl_value"] if sim_ntl else 8.0
                permits = db.fetch_one(
                    "SELECT building_permits_count, bank_transactions_count FROM jordan_national_data WHERE governorate_id=%s ORDER BY recorded_at DESC LIMIT 1",
                    (gov["id"],)
                )
                p_count = permits["building_permits_count"] if permits else 200
                b_count = permits["bank_transactions_count"] if permits else 8000
                result = analytics.compute_heat_score(
                    ntl, r.listing_urgency_count, p_count, b_count,
                    r.gold_listings_count, r.cash_only_count
                )
                db.upsert_data_point(
                    gov["id"], ntl, r.listing_urgency_count, r.avg_car_price,
                    p_count, b_count, r.gold_listings_count, r.cash_only_count,
                    result["heat_score"], result["shadow_economy_flag"],
                    result["informal_construction_flag"],
                )
        st.cache_data.clear()
        st.success(f"Refreshed {len(results)} governorates")
        st.rerun()

    st.divider()
    st.caption(f"Last updated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}")

# ── Main content ─────────────────────────────────────────────────────────────────
df = df_latest()

if df.empty:
    st.error("No data found. Check database connection.")
    st.stop()

if is_all:
    # ══════════════════════════════════════════════════════════════════════════
    # ALL GOVERNORATES VIEW
    # ══════════════════════════════════════════════════════════════════════════
    st.title("Jordan National Economic Nowcaster")
    st.markdown("### National Overview — All 12 Governorates")
    st.markdown(
        "Monitoring formal vs. informal economic activity using satellite NTL radiance, "
        "OpenSooq marketplace signals, and DoS official statistics."
    )

    # ── KPI row ─────────────────────────────────────────────────────────────
    col1, col2, col3, col4 = st.columns(4)
    shadow_count = int(df["shadow_economy_flag"].sum())
    informal_count = int(df["informal_construction_flag"].sum())
    avg_heat = float(df["heat_score"].mean())
    critical_count = int((df["heat_score"] >= 70).sum())

    with col1:
        st.metric("Avg Heat Score", f"{avg_heat:.1f}/100",
                  delta="+3.2 vs last week", delta_color="inverse")
    with col2:
        st.metric("Shadow Economy Flags", shadow_count,
                  help="Governorates with high permits but low bank activity")
    with col3:
        st.metric("Informal Construction", informal_count,
                  help="NTL growth with no corresponding mortgage activity")
    with col4:
        st.metric("CRITICAL Risk Zones", critical_count,
                  delta=f"{critical_count} require immediate attention",
                  delta_color="inverse")

    st.divider()

    # ── Map + Heat Score Bar Chart ──────────────────────────────────────────
    col_map, col_bar = st.columns([1.4, 1])

    with col_map:
        st.subheader("Governorate Heat Map")
        fig_map = px.scatter_mapbox(
            df,
            lat="lat", lon="lon",
            size="heat_score",
            color="heat_score",
            color_continuous_scale=["#2ca02c", "#e7ba52", "#ff7f0e", "#d62728"],
            range_color=[0, 100],
            hover_name="name",
            hover_data={
                "heat_score": ":.1f",
                "shadow_flag_str": True,
                "informal_flag_str": True,
                "building_permits_count": True,
                "bank_transactions_count": True,
                "ntl_value": ":.2f",
                "lat": False, "lon": False,
            },
            labels={
                "heat_score": "Heat Score",
                "shadow_flag_str": "Shadow Economy",
                "informal_flag_str": "Informal Construction",
                "building_permits_count": "Building Permits",
                "bank_transactions_count": "Bank Transactions",
                "ntl_value": "NTL (nW/cm²/sr)",
            },
            zoom=6.2,
            center={"lat": 31.5, "lon": 36.2},
            mapbox_style="carto-positron",
            size_max=40,
        )
        fig_map.update_layout(
            margin={"r": 0, "t": 0, "l": 0, "b": 0},
            height=440,
            coloraxis_colorbar=dict(title="Heat Score"),
        )
        st.plotly_chart(fig_map, use_container_width=True)

    with col_bar:
        st.subheader("Heat Score Ranking")
        df_sorted = df.sort_values("heat_score", ascending=True)
        fig_bar = go.Figure(go.Bar(
            x=df_sorted["heat_score"],
            y=df_sorted["name"],
            orientation="h",
            marker_color=df_sorted["risk_colour"].tolist(),
            text=df_sorted["heat_score"].apply(lambda x: f"{x:.1f}"),
            textposition="outside",
        ))
        fig_bar.update_layout(
            height=440,
            margin=dict(l=0, r=40, t=10, b=10),
            xaxis=dict(range=[0, 110], title="Heat Score (0–100)"),
            yaxis=dict(title=""),
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig_bar, use_container_width=True)

    st.divider()

    # ── Shadow Economy Analysis ─────────────────────────────────────────────
    st.subheader("Shadow Economy Signal Matrix")
    st.markdown(
        "Governorates where **building permits are elevated** (+26% spike) "
        "but **bank transactions are depressed** signal informal construction activity. "
        "Mafraq is the key 2026 case: satellite NTL shows new light, but no mortgage records."
    )

    col_scatter, col_flags = st.columns([1.3, 1])

    with col_scatter:
        fig_scatter = px.scatter(
            df,
            x="bank_transactions_count",
            y="building_permits_count",
            size="ntl_value",
            color="heat_score",
            color_continuous_scale=["#2ca02c", "#e7ba52", "#ff7f0e", "#d62728"],
            range_color=[0, 100],
            hover_name="name",
            labels={
                "bank_transactions_count": "Bank Transactions Index",
                "building_permits_count": "Building Permits (count)",
                "ntl_value": "NTL Radiance",
                "heat_score": "Heat Score",
            },
            text="name",
        )
        fig_scatter.update_traces(textposition="top center", textfont_size=10)
        # Add quadrant annotation
        fig_scatter.add_annotation(
            x=0.05, y=0.95, xref="paper", yref="paper",
            text="⚠️ HIGH SHADOW<br>High permits, low banking",
            showarrow=False, font=dict(color="#d62728", size=11),
            align="left",
        )
        fig_scatter.add_annotation(
            x=0.75, y=0.15, xref="paper", yref="paper",
            text="✅ FORMAL<br>High banking, moderate permits",
            showarrow=False, font=dict(color="#2ca02c", size=11),
            align="left",
        )
        fig_scatter.update_layout(
            height=380,
            margin=dict(l=0, r=0, t=10, b=0),
            plot_bgcolor="rgba(248,248,248,0.5)",
        )
        st.plotly_chart(fig_scatter, use_container_width=True)

    with col_flags:
        st.markdown("**Active Risk Flags**")
        for _, row in df.sort_values("heat_score", ascending=False).iterrows():
            signals = analytics.get_signal_interpretation(row.to_dict())
            non_default = [s for s in signals if not s.startswith("✅")]
            if non_default:
                with st.expander(f"**{row['name']}** — Score: {row['heat_score']:.1f}"):
                    for sig in non_default:
                        st.markdown(sig)

    st.divider()

    # ── 2026 Volatility Signal Breakdown ───────────────────────────────────
    st.subheader("2026 Volatility Signal Breakdown")
    col_g1, col_g2, col_g3 = st.columns(3)

    with col_g1:
        st.markdown("**📋 Building Permit Spike (DoS +26%)**")
        df_permits = df.sort_values("building_permits_count", ascending=False)
        fig_p = px.bar(df_permits, x="name", y="building_permits_count",
                       color="shadow_economy_flag",
                       color_discrete_map={True: "#d62728", False: "#1f77b4"},
                       labels={"building_permits_count": "Permits", "name": "",
                                "shadow_economy_flag": "Shadow Flag"})
        fig_p.update_layout(height=280, margin=dict(l=0, r=0, t=0, b=40),
                             showlegend=False,
                             plot_bgcolor="rgba(0,0,0,0)")
        fig_p.update_xaxes(tickangle=45)
        st.plotly_chart(fig_p, use_container_width=True)

    with col_g2:
        st.markdown("**🥇 Gold Listings (96.2 JOD/g)**")
        df_gold = df.sort_values("gold_listings_count", ascending=False)
        fig_gold = px.bar(df_gold, x="name", y="gold_listings_count",
                          color="gold_listings_count",
                          color_continuous_scale="YlOrRd",
                          labels={"gold_listings_count": "Gold Listings", "name": ""})
        fig_gold.update_layout(height=280, margin=dict(l=0, r=0, t=0, b=40),
                                showlegend=False, coloraxis_showscale=False,
                                plot_bgcolor="rgba(0,0,0,0)")
        fig_gold.update_xaxes(tickangle=45)
        st.plotly_chart(fig_gold, use_container_width=True)

    with col_g3:
        st.markdown("**💵 Cash-Only Listings (Loan Postponement)**")
        df_cash = df.sort_values("cash_only_count", ascending=False)
        fig_cash = px.bar(df_cash, x="name", y="cash_only_count",
                          color="cash_only_count",
                          color_continuous_scale="Blues",
                          labels={"cash_only_count": "Cash-Only Listings", "name": ""})
        fig_cash.update_layout(height=280, margin=dict(l=0, r=0, t=0, b=40),
                                showlegend=False, coloraxis_showscale=False,
                                plot_bgcolor="rgba(0,0,0,0)")
        fig_cash.update_xaxes(tickangle=45)
        st.plotly_chart(fig_cash, use_container_width=True)

    st.divider()

    # ── Data Table ──────────────────────────────────────────────────────────
    st.subheader("Full Data Table")
    display_cols = {
        "name": "Governorate",
        "heat_score": "Heat Score",
        "risk_label": "Risk Level",
        "ntl_value": "NTL (nW/cm²/sr)",
        "building_permits_count": "Permits",
        "bank_transactions_count": "Bank Tx",
        "listing_urgency_count": "Urgent Listings",
        "gold_listings_count": "Gold Listings",
        "cash_only_count": "Cash-Only",
        "shadow_flag_str": "Shadow Economy",
        "informal_flag_str": "Informal Construction",
    }
    display_df = df[list(display_cols.keys())].rename(columns=display_cols)
    display_df["Heat Score"] = display_df["Heat Score"].round(1)
    display_df["NTL (nW/cm²/sr)"] = display_df["NTL (nW/cm²/sr)"].round(2)

    def colour_row(row):
        label = row["Risk Level"]
        bg = {"CRITICAL": "#ffd0d0", "HIGH": "#ffe8d0", "MODERATE": "#fff8d0", "LOW": "#d0f0d0"}.get(label, "")
        return [f"background-color: {bg}" if bg else ""] * len(row)

    st.dataframe(
        display_df.style.apply(colour_row, axis=1),
        use_container_width=True,
        hide_index=True,
    )

else:
    # ══════════════════════════════════════════════════════════════════════════
    # SINGLE GOVERNORATE DEEP-DIVE VIEW
    # ══════════════════════════════════════════════════════════════════════════
    gov_row = df[df["name"] == selected_name].iloc[0]
    gov_id = int(gov_row["id"])
    heat = float(gov_row["heat_score"])
    label, colour = heat_colour(heat)

    st.title(f"🔍 {selected_name} — Deep-Dive Analysis")

    # ── Risk banner ────────────────────────────────────────────────────────
    banner_bg = {"CRITICAL": "#d62728", "HIGH": "#ff7f0e", "MODERATE": "#d4a017", "LOW": "#2ca02c"}.get(label, "#666")
    st.markdown(
        f"""<div style="background:{banner_bg};color:white;padding:12px 20px;border-radius:8px;margin-bottom:16px;">
        <b>Risk Level: {label}</b> &nbsp;|&nbsp; Heat Score: <b>{heat:.1f} / 100</b>
        &nbsp;|&nbsp; Shadow Economy: <b>{"YES ⚠️" if gov_row["shadow_economy_flag"] else "No"}</b>
        &nbsp;|&nbsp; Informal Construction: <b>{"YES 🏗️" if gov_row["informal_construction_flag"] else "No"}</b>
        </div>""",
        unsafe_allow_html=True,
    )

    # ── KPIs ───────────────────────────────────────────────────────────────
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        st.metric("NTL Radiance", f"{gov_row['ntl_value']:.2f}", help="nW/cm²/sr — satellite night-time light")
    with c2:
        st.metric("Building Permits", f"{gov_row['building_permits_count']:,}")
    with c3:
        st.metric("Bank Transactions", f"{gov_row['bank_transactions_count']:,}")
    with c4:
        st.metric("Gold Listings", f"{gov_row['gold_listings_count']:,}", help="Cash-to-gold flight indicator")
    with c5:
        st.metric("Cash-Only Listings", f"{gov_row['cash_only_count']:,}", help="Loan postponement liquidity indicator")

    st.divider()

    # ── Signal Interpretation ──────────────────────────────────────────────
    st.subheader("Signal Interpretation")
    signals = analytics.get_signal_interpretation(gov_row.to_dict())
    for sig in signals:
        if sig.startswith("⚠️") or sig.startswith("🏗️"):
            st.error(sig)
        elif sig.startswith("🥇") or sig.startswith("💵"):
            st.warning(sig)
        elif sig.startswith("📋"):
            st.info(sig)
        else:
            st.success(sig)

    st.divider()

    # ── Historical trends ──────────────────────────────────────────────────
    st.subheader("Historical Trends (12 Weeks)")
    history = load_history(gov_id)
    if history:
        hist_df = pd.DataFrame(history)
        hist_df["recorded_at"] = pd.to_datetime(hist_df["recorded_at"])
        hist_df = hist_df.sort_values("recorded_at")

        col_l, col_r = st.columns(2)

        with col_l:
            # Heat score + NTL over time
            fig_trend = make_subplots(specs=[[{"secondary_y": True}]])
            fig_trend.add_trace(
                go.Scatter(x=hist_df["recorded_at"], y=hist_df["heat_score"],
                           name="Heat Score", line=dict(color=colour, width=2.5)),
                secondary_y=False,
            )
            fig_trend.add_trace(
                go.Scatter(x=hist_df["recorded_at"], y=hist_df["ntl_value"],
                           name="NTL Radiance", line=dict(color="#1f77b4", dash="dot")),
                secondary_y=True,
            )
            fig_trend.update_layout(
                title="Heat Score & NTL Over Time",
                height=320,
                margin=dict(l=0, r=0, t=40, b=0),
                legend=dict(orientation="h", y=-0.15),
                plot_bgcolor="rgba(248,248,248,0.5)",
            )
            fig_trend.update_yaxes(title_text="Heat Score", secondary_y=False)
            fig_trend.update_yaxes(title_text="NTL (nW/cm²/sr)", secondary_y=True)
            st.plotly_chart(fig_trend, use_container_width=True)

        with col_r:
            # Permits vs Bank TX
            fig_formal = make_subplots(specs=[[{"secondary_y": True}]])
            fig_formal.add_trace(
                go.Bar(x=hist_df["recorded_at"], y=hist_df["building_permits_count"],
                       name="Building Permits", marker_color="#ff7f0e", opacity=0.7),
                secondary_y=False,
            )
            fig_formal.add_trace(
                go.Scatter(x=hist_df["recorded_at"], y=hist_df["bank_transactions_count"],
                           name="Bank Transactions", line=dict(color="#2ca02c", width=2.5)),
                secondary_y=True,
            )
            fig_formal.update_layout(
                title="Permits vs Bank Activity (Formality Gap)",
                height=320,
                margin=dict(l=0, r=0, t=40, b=0),
                legend=dict(orientation="h", y=-0.15),
                plot_bgcolor="rgba(248,248,248,0.5)",
            )
            fig_formal.update_yaxes(title_text="Permits", secondary_y=False)
            fig_formal.update_yaxes(title_text="Bank Transactions", secondary_y=True)
            st.plotly_chart(fig_formal, use_container_width=True)

        # Gold + cash trend
        col_g1, col_g2 = st.columns(2)
        with col_g1:
            fig_gold = px.line(hist_df, x="recorded_at", y="gold_listings_count",
                               title="Gold Listings Over Time (Wealth-Flight Indicator)",
                               labels={"recorded_at": "", "gold_listings_count": "Gold Listings"},
                               color_discrete_sequence=["#e7ba52"])
            fig_gold.update_layout(height=260, margin=dict(l=0, r=0, t=40, b=0),
                                   plot_bgcolor="rgba(248,248,248,0.5)")
            st.plotly_chart(fig_gold, use_container_width=True)

        with col_g2:
            fig_cash2 = px.line(hist_df, x="recorded_at", y="cash_only_count",
                                title="Cash-Only Listings (Loan Postponement Signal)",
                                labels={"recorded_at": "", "cash_only_count": "Cash-Only Listings"},
                                color_discrete_sequence=["#1f77b4"])
            fig_cash2.update_layout(height=260, margin=dict(l=0, r=0, t=40, b=0),
                                    plot_bgcolor="rgba(248,248,248,0.5)")
            st.plotly_chart(fig_cash2, use_container_width=True)

    else:
        st.info("No historical data available yet.")

    st.divider()

    # ── Heat Score Component Breakdown ─────────────────────────────────────
    st.subheader("Heat Score Component Breakdown")
    result = analytics.compute_heat_score(
        float(gov_row["ntl_value"]),
        int(gov_row["listing_urgency_count"]),
        int(gov_row["building_permits_count"]),
        int(gov_row["bank_transactions_count"]),
        int(gov_row["gold_listings_count"]),
        int(gov_row["cash_only_count"]),
    )
    comps = result["components"]
    comp_df = pd.DataFrame([
        {"Component": "NTL Radiance", "Score": comps["ntl_score"], "Weight": "20%",
         "Description": "Satellite night-time light intensity"},
        {"Component": "Listing Urgency", "Score": comps["urgency_score"], "Weight": "20%",
         "Description": "OpenSooq urgent listings pressure"},
        {"Component": "Permit / Bank Ratio", "Score": comps["permit_score"], "Weight": "25%",
         "Description": "Formal vs. informal construction proxy"},
        {"Component": "Gold Listings", "Score": comps["gold_score"], "Weight": "15%",
         "Description": "Cash-to-gold wealth flight (96.2 JOD/g)"},
        {"Component": "Cash-Only Listings", "Score": comps["cash_score"], "Weight": "20%",
         "Description": "Loan postponement liquidity surge"},
    ])

    col_radar, col_table = st.columns([1, 1.2])
    with col_radar:
        fig_radar = go.Figure(go.Scatterpolar(
            r=[comps["ntl_score"], comps["urgency_score"], comps["permit_score"],
               comps["gold_score"], comps["cash_score"]],
            theta=["NTL", "Urgency", "Permits/Bank", "Gold", "Cash-Only"],
            fill="toself",
            marker_color=colour,
            line_color=colour,
        ))
        fig_radar.update_layout(
            polar=dict(radialaxis=dict(range=[0, 100])),
            showlegend=False,
            height=320,
            margin=dict(l=20, r=20, t=20, b=20),
        )
        st.plotly_chart(fig_radar, use_container_width=True)

    with col_table:
        st.dataframe(comp_df, use_container_width=True, hide_index=True,
                     column_config={"Score": st.column_config.ProgressColumn(
                         "Score (0–100)", min_value=0, max_value=100, format="%.0f")})

    st.divider()

    # ── Comparison: this governorate vs national avg ────────────────────────
    st.subheader("vs. National Average")
    nat_df = df.copy()
    nat_avg = nat_df[[
        "ntl_value", "building_permits_count", "bank_transactions_count",
        "gold_listings_count", "cash_only_count", "listing_urgency_count", "heat_score"
    ]].mean()

    metrics = {
        "Heat Score": ("heat_score", ""),
        "NTL Radiance": ("ntl_value", " nW/cm²/sr"),
        "Building Permits": ("building_permits_count", ""),
        "Bank Transactions": ("bank_transactions_count", ""),
        "Gold Listings": ("gold_listings_count", ""),
        "Cash-Only Listings": ("cash_only_count", ""),
    }
    cols = st.columns(len(metrics))
    for col, (label, (field, unit)) in zip(cols, metrics.items()):
        val = float(gov_row[field])
        avg = float(nat_avg[field])
        delta = val - avg
        delta_pct = (delta / avg * 100) if avg else 0
        with col:
            st.metric(
                label,
                f"{val:,.1f}{unit}",
                delta=f"{delta_pct:+.1f}% vs avg",
                delta_color="inverse" if field in ("building_permits_count", "gold_listings_count", "cash_only_count", "heat_score") else "normal"
            )

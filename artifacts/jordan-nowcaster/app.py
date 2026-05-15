"""
Jordan National Economic Nowcaster — v2
=========================================
Four-level dashboard:
  National   → governorate heat map
  Governorate → zoomable neighborhood heatmap
  Neighborhood → deep-dive with spatial weighting
  Contrast    → side-by-side two-neighborhood comparison
"""

import datetime
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

import db
import analytics
import dos_monitor
import harvester_marketplace as harvester
from geography import HIERARCHY

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Jordan Economic Nowcaster",
    page_icon="🇯🇴",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Bootstrap: seed on first run ───────────────────────────────────────────────
@st.cache_resource
def ensure_seeded():
    try:
        row = db.fetch_one("SELECT COUNT(*) as cnt FROM jordan_national_data")
        if row and row["cnt"] == 0:
            import seed_data
            seed_data.seed(verbose=False)
        # Ensure neighborhoods are always populated
        nbh_count = db.fetch_one("SELECT COUNT(*) as cnt FROM geographic_hierarchy")
        if nbh_count and nbh_count["cnt"] == 0:
            import seed_data
            seed_data._seed_neighborhoods(verbose=False)
    except Exception as e:
        st.error(f"Database bootstrap error: {e}")

ensure_seeded()

# ── Cached data loaders ────────────────────────────────────────────────────────
@st.cache_data(ttl=60)
def load_govs():
    return db.get_all_governorates()

@st.cache_data(ttl=60)
def load_latest_gov():
    return db.get_latest_data_all()

@st.cache_data(ttl=60)
def load_nbh_for_gov(gov_id: int):
    return db.get_latest_neighborhood_data(gov_id)

@st.cache_data(ttl=60)
def load_all_nbh():
    return db.get_latest_all_neighborhood_data()

@st.cache_data(ttl=60)
def load_gov_history(gov_id: int):
    return db.get_governorate_history(gov_id)

@st.cache_data(ttl=60)
def load_nbh_history(nbh_id: int):
    return db.get_neighborhood_history(nbh_id)

@st.cache_data(ttl=300)
def load_dos_summary():
    return dos_monitor.get_dashboard_summary()

# ── Helpers ────────────────────────────────────────────────────────────────────
def enrich_df(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    df = df.copy()
    df["risk_label"]  = df["heat_score"].apply(lambda s: analytics.classify_risk(s)[0])
    df["risk_colour"] = df["heat_score"].apply(lambda s: analytics.classify_risk(s)[1])
    for col in ["shadow_economy_flag", "informal_construction_flag",
                "hyper_local_stress_flag"]:
        if col in df.columns:
            df[col + "_str"] = df[col].apply(lambda x: "YES" if x else "No")
    return df

def heat_badge(score: float) -> str:
    label, colour = analytics.classify_risk(score)
    return f'<span style="background:{colour};color:white;padding:3px 10px;border-radius:4px;font-weight:bold;">{label} — {score:.1f}</span>'

def _gov_id_from_name(name: str) -> int | None:
    govs = load_govs()
    for g in govs:
        if g["name"] == name:
            return g["id"]
    return None

def _nbh_names_for_gov(gov_id: int) -> list[str]:
    rows = load_nbh_for_gov(gov_id)
    return [r["neighborhood_name"] for r in rows] if rows else []

# ── Sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(
        "<div style='background:linear-gradient(90deg,#007A3D 33%,#fff 33%,#fff 66%,#CE1126 66%);height:9px;border-radius:4px;margin-bottom:12px;'></div>",
        unsafe_allow_html=True,
    )
    st.title("🇯🇴 Jordan Nowcaster")
    st.caption("Formal vs. Informal Economy Monitor")
    st.divider()

    view_mode = st.radio(
        "View Level",
        ["🗺️ National", "🏙️ Governorate", "📍 Neighborhood", "⚖️ Contrast"],
        horizontal=False,
    )

    govs     = load_govs()
    gov_names = [g["name"] for g in govs]
    selected_gov = None
    selected_nbh = None
    contrast_nbh_a = None
    contrast_nbh_b = None

    if view_mode != "🗺️ National":
        selected_gov = st.selectbox("Governorate", gov_names)
        gov_id       = _gov_id_from_name(selected_gov)

    if view_mode == "📍 Neighborhood":
        if gov_id:
            nbh_list = _nbh_names_for_gov(gov_id)
            if nbh_list:
                selected_nbh = st.selectbox("Neighborhood", nbh_list)
            else:
                st.warning("No neighborhood data yet — click Refresh below.")

    if view_mode == "⚖️ Contrast":
        st.markdown("**Compare Two Neighborhoods**")
        all_nbh_rows = load_all_nbh()
        all_nbh_names = sorted({r["neighborhood_name"] for r in all_nbh_rows}) if all_nbh_rows else []
        if len(all_nbh_names) >= 2:
            contrast_nbh_a = st.selectbox("Neighborhood A", all_nbh_names, index=0, key="ca")
            contrast_nbh_b = st.selectbox("Neighborhood B", all_nbh_names,
                                           index=min(1, len(all_nbh_names) - 1), key="cb")
        else:
            st.warning("Refresh data to load neighborhoods.")

    st.divider()

    # ── 2026 Live signals (neighborhood-specific when possible) ──────────────
    st.markdown("**2026 Live Signals**")
    dos  = load_dos_summary()

    if view_mode == "📍 Neighborhood" and selected_nbh:
        row_data = db.get_latest_data_by_neighborhood_name(selected_nbh)
        if row_data:
            nbh_type = row_data.get("neighborhood_type", "mixed")
            if nbh_type in ("informal", "refugee"):
                st.error(f"🔴 Hyper-informal zone: **{selected_nbh}**")
            if nbh_type == "border":
                st.warning(f"🚧 Cross-border trade zone: **{selected_nbh}**")
            if (row_data.get("cash_only_count") or 0) > analytics.NBH_AVG_CASH_ONLY * 1.4:
                st.error(f"💵 Cash surge detected in **{selected_nbh}** (loan postponement)")
            if (row_data.get("gold_listings_count") or 0) > analytics.NBH_AVG_GOLD * 1.5:
                st.warning(f"🥇 Gold flight signal in **{selected_nbh}**")
    else:
        st.info(f"📋 Permit spike: **+26%** (Jan-Feb 2026, DoS)")
        st.warning(f"🥇 Gold: **{dos.get('gold_price', 96.2)} JOD/gram** (May 2026)")
        st.error("💵 Loan postponement: Armed Forces & Public Security")

    st.divider()

    # ── Harvest controls ─────────────────────────────────────────────────────
    schedule = db.get_harvest_status()
    if schedule:
        hours_ago = float(schedule.get("hours_since_last") or 0)
        days_ago  = hours_ago / 24
        if days_ago > 7:
            st.warning(f"⚠️ Data is **{days_ago:.0f} days** old — weekly refresh due!")
        else:
            st.success(f"✅ Data refreshed **{days_ago:.1f}d** ago")
            if schedule.get("next_run_at"):
                try:
                    nxt = schedule["next_run_at"]
                    st.caption(f"Next auto-refresh: {nxt.strftime('%b %d') if hasattr(nxt, 'strftime') else str(nxt)[:10]}")
                except Exception:
                    pass

    if st.button("🔄 Refresh Neighborhood Data", use_container_width=True):
        with st.spinner("Running nested harvest across all 12 governorates…"):
            try:
                results = harvester.run_full_harvest(use_live=False)
                st.cache_data.clear()
                st.success(f"Harvested {len(results)} neighborhoods")
            except Exception as ex:
                st.error(f"Harvest error: {ex}")
        st.rerun()

    if st.button("📡 Fetch DoS Indicators", use_container_width=True):
        with st.spinner("Fetching from jdp.dos.gov.jo…"):
            dos_monitor.fetch_and_store_indicators()
            st.cache_data.clear()
        st.success("DoS indicators updated")
        st.rerun()

    st.divider()
    st.caption(f"Updated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}")

# ══════════════════════════════════════════════════════════════════════════════
# VIEWS
# ══════════════════════════════════════════════════════════════════════════════

gov_df = enrich_df(pd.DataFrame(load_latest_gov()))

if gov_df.empty:
    st.error("No governorate data found. Click 'Refresh' in the sidebar.")
    st.stop()

# ─────────────────────────────────────────────────────────────────────────────
# 1. NATIONAL VIEW
# ─────────────────────────────────────────────────────────────────────────────
if view_mode == "🗺️ National":
    st.title("Jordan National Economic Nowcaster")
    st.markdown("##### Formal vs. Informal Economy — All 12 Governorates")

    # KPI row
    c1, c2, c3, c4, c5 = st.columns(5)
    dos = load_dos_summary()
    with c1:
        st.metric("Avg Heat Score", f"{gov_df['heat_score'].mean():.1f}/100", delta="+3.2 vs last week", delta_color="inverse")
    with c2:
        st.metric("Shadow Economy Flags", int(gov_df["shadow_economy_flag"].sum()))
    with c3:
        st.metric("Informal Construction", int(gov_df["informal_construction_flag"].sum()))
    with c4:
        st.metric("CRITICAL Zones", int((gov_df["heat_score"] >= 70).sum()), delta_color="inverse")
    with c5:
        st.metric("Gold Price JOD/g", f"{dos.get('gold_price', 96.2):.1f}", delta="+12.4% YoY", delta_color="inverse")

    st.divider()

    col_map, col_rank = st.columns([1.4, 1])

    with col_map:
        st.subheader("Governorate Heat Map")
        fig_map = px.scatter_map(
            gov_df,
            lat="lat", lon="lon",
            size="heat_score", color="heat_score",
            color_continuous_scale=["#2ca02c", "#e7ba52", "#ff7f0e", "#d62728"],
            range_color=[0, 100],
            hover_name="name",
            hover_data={"heat_score": ":.1f", "shadow_economy_flag_str": True,
                        "informal_construction_flag_str": True,
                        "building_permits_count": True, "bank_transactions_count": True,
                        "ntl_value": ":.2f", "lat": False, "lon": False},
            labels={"heat_score": "Heat Score", "shadow_economy_flag_str": "Shadow Economy",
                    "informal_construction_flag_str": "Informal Construction",
                    "building_permits_count": "Building Permits",
                    "bank_transactions_count": "Bank Transactions", "ntl_value": "NTL"},
            zoom=6.0, center={"lat": 31.5, "lon": 36.2},
            map_style="carto-positron", size_max=42,
        )
        fig_map.update_layout(margin={"r": 0, "t": 0, "l": 0, "b": 0}, height=450,
                               coloraxis_colorbar=dict(title="Heat Score"))
        st.plotly_chart(fig_map, use_container_width=True)
        st.caption("👆 Switch to **Governorate** view in the sidebar to zoom into neighborhood-level data")

    with col_rank:
        st.subheader("Heat Score Ranking")
        df_s = gov_df.sort_values("heat_score", ascending=True)
        fig_bar = go.Figure(go.Bar(
            x=df_s["heat_score"], y=df_s["name"], orientation="h",
            marker_color=df_s["risk_colour"].tolist(),
            text=df_s["heat_score"].apply(lambda x: f"{x:.1f}"), textposition="outside",
        ))
        fig_bar.update_layout(height=450, margin=dict(l=0, r=40, t=10, b=10),
                               xaxis=dict(range=[0, 115], title="Heat Score (0–100)"),
                               yaxis=dict(title=""), plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_bar, use_container_width=True)

    st.divider()
    st.subheader("Shadow Economy Signal Matrix — Permits vs. Bank Activity")
    st.markdown(
        "**High permits + Low bank activity** → informal construction. "
        "**Mafraq** (top-left) is the 2026 case: 680 permits, 3,100 bank transactions, "
        "NTL spike showing unfinanced construction."
    )

    col_sc, col_flags = st.columns([1.3, 1])
    with col_sc:
        fig_sc = px.scatter(
            gov_df, x="bank_transactions_count", y="building_permits_count",
            size="ntl_value", color="heat_score",
            color_continuous_scale=["#2ca02c", "#e7ba52", "#ff7f0e", "#d62728"],
            range_color=[0, 100], hover_name="name", text="name",
            labels={"bank_transactions_count": "Bank Transactions Index",
                    "building_permits_count": "Building Permits",
                    "ntl_value": "NTL", "heat_score": "Heat Score"},
        )
        fig_sc.update_traces(textposition="top center", textfont_size=10)
        fig_sc.add_annotation(x=0.04, y=0.94, xref="paper", yref="paper",
                               text="⚠️ HIGH SHADOW<br>High permits, low banking",
                               showarrow=False, font=dict(color="#d62728", size=11))
        fig_sc.add_annotation(x=0.72, y=0.12, xref="paper", yref="paper",
                               text="✅ FORMAL ECONOMY",
                               showarrow=False, font=dict(color="#2ca02c", size=11))
        fig_sc.update_layout(height=380, margin=dict(l=0, r=0, t=10, b=0),
                              plot_bgcolor="rgba(248,248,248,0.5)")
        st.plotly_chart(fig_sc, use_container_width=True)

    with col_flags:
        st.markdown("**Active Risk Flags**")
        for _, row in gov_df.sort_values("heat_score", ascending=False).iterrows():
            sigs = analytics.get_signal_interpretation(row.to_dict())
            non_default = [s for s in sigs if not s.startswith("✅")]
            if non_default:
                with st.expander(f"**{row['name']}** — {row['heat_score']:.1f}"):
                    for sig in non_default:
                        st.markdown(sig)

    st.divider()
    col_p, col_g, col_c = st.columns(3)
    with col_p:
        st.markdown("**📋 Building Permit Spike**")
        df_p = gov_df.sort_values("building_permits_count", ascending=False)
        fig_p = px.bar(df_p, x="name", y="building_permits_count",
                       color="shadow_economy_flag", color_discrete_map={True: "#d62728", False: "#1f77b4"},
                       labels={"building_permits_count": "Permits", "name": ""})
        fig_p.update_layout(height=270, margin=dict(l=0, r=0, t=0, b=40),
                             showlegend=False, plot_bgcolor="rgba(0,0,0,0)")
        fig_p.update_xaxes(tickangle=45)
        st.plotly_chart(fig_p, use_container_width=True)
    with col_g:
        st.markdown("**🥇 Gold Listings (96.2 JOD/g)**")
        df_g = gov_df.sort_values("gold_listings_count", ascending=False)
        fig_g = px.bar(df_g, x="name", y="gold_listings_count",
                       color="gold_listings_count", color_continuous_scale="YlOrRd",
                       labels={"gold_listings_count": "Gold Listings", "name": ""})
        fig_g.update_layout(height=270, margin=dict(l=0, r=0, t=0, b=40),
                             coloraxis_showscale=False, plot_bgcolor="rgba(0,0,0,0)")
        fig_g.update_xaxes(tickangle=45)
        st.plotly_chart(fig_g, use_container_width=True)
    with col_c:
        st.markdown("**💵 Cash-Only & Barter**")
        df_c = gov_df.sort_values("cash_only_count", ascending=False).copy()
        barter_col = "barter_count" if "barter_count" in df_c.columns else None
        fig_c = go.Figure()
        fig_c.add_trace(go.Bar(name="Cash-Only", x=df_c["name"], y=df_c["cash_only_count"],
                                marker_color="#1f77b4"))
        if barter_col:
            fig_c.add_trace(go.Bar(name="Barter", x=df_c["name"], y=df_c[barter_col],
                                    marker_color="#e377c2"))
        fig_c.update_layout(barmode="stack", height=270, margin=dict(l=0, r=0, t=0, b=40),
                             legend=dict(orientation="h", y=1.1), plot_bgcolor="rgba(0,0,0,0)")
        fig_c.update_xaxes(tickangle=45)
        st.plotly_chart(fig_c, use_container_width=True)

    st.divider()
    st.subheader("📊 DoS Macroeconomic Dashboard")
    dos = load_dos_summary()
    dm1, dm2, dm3, dm4 = st.columns(4)
    with dm1: st.metric("GDP Growth", f"{dos.get('gdp_growth', 2.6):.1f}%", delta="+0.3pp vs 2025")
    with dm2: st.metric("CPI Index",  f"{dos.get('cpi', 108.4):.1f}",        delta="+4.2% YoY", delta_color="inverse")
    with dm3: st.metric("Nat'l Permits/mo", f"{dos.get('permits_national', 5040):,.0f}", delta="+26%", delta_color="inverse")
    with dm4: st.metric("Trade Balance", f"{dos.get('trade_balance', -624):.0f}M JOD", delta_color="inverse")
    dos_rows = db.get_latest_dos_indicators()
    if dos_rows:
        dos_display = pd.DataFrame(dos_rows)[["indicator_name", "indicator_value", "period", "fetched_at"]]
        dos_display.columns = ["Indicator", "Value", "Period", "Fetched At"]
        st.dataframe(dos_display, use_container_width=True, hide_index=True)
    else:
        st.info("Click **Fetch DoS Indicators** in the sidebar to load macroeconomic data.")

# ─────────────────────────────────────────────────────────────────────────────
# 2. GOVERNORATE VIEW — zoomable neighborhood heatmap
# ─────────────────────────────────────────────────────────────────────────────
elif view_mode == "🏙️ Governorate":
    gov_id   = _gov_id_from_name(selected_gov)
    gov_row  = gov_df[gov_df["name"] == selected_gov]
    gov_heat = float(gov_row["heat_score"].iloc[0]) if not gov_row.empty else 0
    label, colour = analytics.classify_risk(gov_heat)

    st.title(f"🏙️ {selected_gov} — Neighborhood Heatmap")
    st.markdown(
        f"Governorate Heat Score: {heat_badge(gov_heat)} "
        f"&nbsp;|&nbsp; Zoom and hover on the map to explore individual neighborhoods.",
        unsafe_allow_html=True,
    )
    st.divider()

    nbh_rows = load_nbh_for_gov(gov_id) if gov_id else []
    if not nbh_rows:
        st.warning("No neighborhood data loaded. Click **Refresh Neighborhood Data** in the sidebar.")
        st.stop()

    nbh_df = enrich_df(pd.DataFrame(nbh_rows))

    # Compute map center and zoom from neighborhood bounding box
    lat_min, lat_max = nbh_df["lat"].min(), nbh_df["lat"].max()
    lon_min, lon_max = nbh_df["lon"].min(), nbh_df["lon"].max()
    center_lat = (lat_min + lat_max) / 2
    center_lon = (lon_min + lon_max) / 2
    lat_span   = max(lat_max - lat_min, 0.05)
    zoom_level = max(7, min(12, round(8.5 - lat_span * 3)))

    # Neighborhood heatmap — zoomable
    st.subheader("Neighborhood Heat Map (Zoomable)")
    fig_nbh_map = px.scatter_map(
        nbh_df,
        lat="lat", lon="lon",
        size="heat_score",
        color="heat_score",
        color_continuous_scale=["#2ca02c", "#e7ba52", "#ff7f0e", "#d62728"],
        range_color=[0, 100],
        hover_name="neighborhood_name",
        hover_data={
            "heat_score": ":.1f",
            "neighborhood_type": True,
            "building_permits_count": True,
            "bank_transactions_count": True,
            "ntl_value": ":.2f",
            "spatial_permit_weight": ":.3f",
            "hyper_local_stress_flag": True,
            "lat": False, "lon": False,
        },
        labels={
            "heat_score": "Heat Score",
            "neighborhood_type": "Zone Type",
            "building_permits_count": "NTL-Weighted Permits",
            "bank_transactions_count": "Bank Transactions",
            "ntl_value": "NTL (nW/cm²/sr)",
            "spatial_permit_weight": "NTL Weight",
            "hyper_local_stress_flag": "Hyper-Local Stress",
        },
        text="neighborhood_name",
        zoom=zoom_level,
        center={"lat": center_lat, "lon": center_lon},
        map_style="carto-positron",
        size_max=45,
    )
    fig_nbh_map.update_traces(textposition="top center", textfont_size=11)
    fig_nbh_map.update_layout(
        margin={"r": 0, "t": 0, "l": 0, "b": 0},
        height=500,
        coloraxis_colorbar=dict(title="Heat Score"),
    )
    st.plotly_chart(fig_nbh_map, use_container_width=True)
    st.caption("🔍 Scroll to zoom · Click & drag to pan · Hover for signals · Switch to **Neighborhood** view for deep-dive")

    st.divider()

    # KPI row
    c1, c2, c3, c4 = st.columns(4)
    with c1: st.metric("Neighborhoods", len(nbh_df))
    with c2: st.metric("Hyper-Local Stress Flags", int(nbh_df.get("hyper_local_stress_flag", pd.Series([False]*len(nbh_df))).sum()))
    with c3: st.metric("Shadow Economy Flags",     int(nbh_df["shadow_economy_flag"].sum()))
    with c4: st.metric("Avg Neighborhood Score",   f"{nbh_df['heat_score'].mean():.1f}")

    st.divider()

    # Ranked neighborhood bar chart
    col_l, col_r = st.columns(2)
    with col_l:
        st.subheader("Neighborhood Ranking")
        nbh_s = nbh_df.sort_values("heat_score", ascending=True)
        fig_nbh_bar = go.Figure(go.Bar(
            x=nbh_s["heat_score"], y=nbh_s["neighborhood_name"], orientation="h",
            marker_color=nbh_s["risk_colour"].tolist(),
            text=nbh_s["heat_score"].apply(lambda x: f"{x:.1f}"), textposition="outside",
            customdata=nbh_s["neighborhood_type"],
            hovertemplate="%{y}<br>Heat Score: %{x:.1f}<br>Type: %{customdata}<extra></extra>",
        ))
        fig_nbh_bar.update_layout(height=420, margin=dict(l=0, r=40, t=10, b=10),
                                   xaxis=dict(range=[0, 115]), yaxis=dict(title=""),
                                   plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig_nbh_bar, use_container_width=True)

    with col_r:
        st.subheader("NTL-Weighted Permit Distribution")
        st.markdown(
            "Permits allocated spatially: `Nbh Permits = Gov Total × (Nbh NTL / Σ Gov NTL)`"
        )
        nbh_p = nbh_df.sort_values("building_permits_count", ascending=False)
        fig_permits = px.bar(
            nbh_p, x="neighborhood_name", y="building_permits_count",
            color="spatial_permit_weight",
            color_continuous_scale="Blues",
            labels={"building_permits_count": "NTL-Weighted Permits",
                    "neighborhood_name": "",
                    "spatial_permit_weight": "NTL Weight"},
            text="building_permits_count",
        )
        fig_permits.update_layout(height=420, margin=dict(l=0, r=0, t=10, b=60),
                                   plot_bgcolor="rgba(0,0,0,0)", coloraxis_showscale=True)
        fig_permits.update_xaxes(tickangle=45)
        st.plotly_chart(fig_permits, use_container_width=True)

    st.divider()

    # Informality signals matrix
    st.subheader("Informality Signals by Neighborhood")
    fig_mat = go.Figure()
    for metric, colour in [
        ("listing_urgency_count", "#1f77b4"),
        ("gold_listings_count",   "#e7ba52"),
        ("cash_only_count",       "#ff7f0e"),
        ("barter_count",          "#e377c2"),
    ]:
        if metric in nbh_df.columns:
            fig_mat.add_trace(go.Bar(
                name=metric.replace("_count", "").replace("_", " ").title(),
                x=nbh_df["neighborhood_name"],
                y=nbh_df[metric],
                marker_color=colour,
            ))
    fig_mat.update_layout(barmode="group", height=320,
                           margin=dict(l=0, r=0, t=10, b=60),
                           legend=dict(orientation="h", y=1.1),
                           plot_bgcolor="rgba(0,0,0,0)")
    fig_mat.update_xaxes(tickangle=45)
    st.plotly_chart(fig_mat, use_container_width=True)

    st.divider()
    st.subheader("Neighborhood Data Table")
    show_cols = {
        "neighborhood_name": "Neighborhood", "neighborhood_type": "Type",
        "heat_score": "Heat Score", "risk_label": "Risk",
        "ntl_value": "NTL", "building_permits_count": "Permits (NTL-weighted)",
        "bank_transactions_count": "Bank Tx", "listing_urgency_count": "Urgency",
        "gold_listings_count": "Gold", "cash_only_count": "Cash-Only",
        "barter_count": "Barter", "shadow_economy_flag_str": "Shadow Econ",
        "hyper_local_stress_flag_str": "Hyper-Stress",
    }
    available = {k: v for k, v in show_cols.items() if k in nbh_df.columns}
    disp = nbh_df[list(available.keys())].rename(columns=available).copy()
    if "Heat Score" in disp.columns:
        disp["Heat Score"] = disp["Heat Score"].round(1)
    if "NTL" in disp.columns:
        disp["NTL"] = disp["NTL"].round(2)

    def _colour_row(row):
        label = row.get("Risk", "")
        bg = {"CRITICAL": "#ffd0d0", "HIGH": "#ffe8d0", "MODERATE": "#fff8d0", "LOW": "#d0f0d0"}.get(label, "")
        return [f"background-color: {bg}" if bg else ""] * len(row)

    st.dataframe(disp.style.apply(_colour_row, axis=1), use_container_width=True, hide_index=True)

# ─────────────────────────────────────────────────────────────────────────────
# 3. NEIGHBORHOOD DEEP-DIVE
# ─────────────────────────────────────────────────────────────────────────────
elif view_mode == "📍 Neighborhood":
    gov_id = _gov_id_from_name(selected_gov)
    if not gov_id or not selected_nbh:
        st.warning("Select a governorate and neighborhood in the sidebar.")
        st.stop()

    nbh_rows = load_nbh_for_gov(gov_id)
    nbh_df   = pd.DataFrame(nbh_rows) if nbh_rows else pd.DataFrame()
    if nbh_df.empty:
        st.warning("No neighborhood data. Click Refresh in the sidebar.")
        st.stop()

    row = nbh_df[nbh_df["neighborhood_name"] == selected_nbh]
    if row.empty:
        st.warning(f"No data for {selected_nbh}.")
        st.stop()

    r        = row.iloc[0].to_dict()
    heat     = float(r["heat_score"])
    label, colour = analytics.classify_risk(heat)
    nbh_id   = int(r["nbh_id"])

    st.title(f"📍 {selected_nbh} — {selected_gov}")
    banner_bg = {"CRITICAL": "#d62728", "HIGH": "#ff7f0e", "MODERATE": "#d4a017", "LOW": "#2ca02c"}.get(label, "#666")
    st.markdown(
        f"""<div style="background:{banner_bg};color:white;padding:12px 20px;border-radius:8px;margin-bottom:16px">
        <b>Risk Level: {label}</b> &nbsp;|&nbsp; Heat Score: <b>{heat:.1f}/100</b>
        &nbsp;|&nbsp; Zone Type: <b>{r.get('neighborhood_type','?').upper()}</b>
        &nbsp;|&nbsp; Shadow Economy: <b>{"YES ⚠️" if r.get("shadow_economy_flag") else "No"}</b>
        &nbsp;|&nbsp; Hyper-Local Stress: <b>{"YES 🔴" if r.get("hyper_local_stress_flag") else "No"}</b>
        </div>""",
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    with c1: st.metric("NTL Radiance",    f"{r.get('ntl_value', 0):.2f}", help="nW/cm²/sr")
    with c2: st.metric("NTL Weight",      f"{r.get('spatial_permit_weight', 0):.3f}", help="Share of gov NTL → permit allocation weight")
    with c3: st.metric("Allocated Permits", f"{r.get('building_permits_count', 0):,}", help="NTL-weighted from gov total")
    with c4: st.metric("Bank Transactions", f"{r.get('bank_transactions_count', 0):,}")
    with c5: st.metric("Gold Listings",   f"{r.get('gold_listings_count', 0):,}")
    with c6: st.metric("Barter Listings", f"{r.get('barter_count', 0):,}", help="Currency-avoidance signal")

    st.divider()

    # Signal interpretation
    st.subheader("Signal Interpretation")
    signals = analytics.get_signal_interpretation(r, is_neighborhood=True)
    for sig in signals:
        if sig.startswith(("⚠️", "🔴", "🏗️", "🏕️")):
            st.error(sig)
        elif sig.startswith(("🥇", "💵", "🔄", "📋")):
            st.warning(sig)
        else:
            st.success(sig)

    # Spatial permit formula explainer
    with st.expander("ℹ️ How permits are allocated to this neighborhood"):
        gov_nbh_rows = nbh_df.copy()
        total_ntl = gov_nbh_rows["ntl_value"].sum() if "ntl_value" in gov_nbh_rows.columns else 1
        gov_total_permits = sum(gov_nbh_rows["building_permits_count"].fillna(0))
        st.markdown(f"""
**Formula:** `Neighborhood Permits = Gov Total Permits × (Neighborhood NTL / Σ Gov NTL)`

| | Value |
|---|---|
| Gov total permits | **{gov_total_permits:,}** |
| This neighborhood NTL | **{r.get('ntl_value', 0):.2f} nW/cm²/sr** |
| Total Gov NTL | **{total_ntl:.2f} nW/cm²/sr** |
| NTL weight | **{r.get('spatial_permit_weight', 0):.4f}** ({r.get('spatial_permit_weight', 0)*100:.1f}%) |
| → Allocated permits | **{r.get('building_permits_count', 0):,}** |
        """)

    st.divider()

    # Historical trends
    st.subheader("12-Week Historical Trends")
    history = load_nbh_history(nbh_id)
    if history:
        hist_df = pd.DataFrame(history)
        hist_df["recorded_at"] = pd.to_datetime(hist_df["recorded_at"])
        hist_df = hist_df.sort_values("recorded_at")

        cl, cr = st.columns(2)
        with cl:
            fig_hs = make_subplots(specs=[[{"secondary_y": True}]])
            fig_hs.add_trace(go.Scatter(x=hist_df["recorded_at"], y=hist_df["heat_score"],
                                         name="Heat Score", line=dict(color=colour, width=2.5)), secondary_y=False)
            fig_hs.add_trace(go.Scatter(x=hist_df["recorded_at"], y=hist_df["ntl_value"],
                                         name="NTL Radiance", line=dict(color="#1f77b4", dash="dot")), secondary_y=True)
            fig_hs.update_layout(title="Heat Score & NTL", height=300,
                                   margin=dict(l=0, r=0, t=40, b=0), plot_bgcolor="rgba(248,248,248,0.5)",
                                   legend=dict(orientation="h", y=-0.2))
            fig_hs.update_yaxes(title_text="Heat Score", secondary_y=False)
            fig_hs.update_yaxes(title_text="NTL", secondary_y=True)
            st.plotly_chart(fig_hs, use_container_width=True)

        with cr:
            fig_pm = make_subplots(specs=[[{"secondary_y": True}]])
            fig_pm.add_trace(go.Bar(x=hist_df["recorded_at"], y=hist_df["building_permits_count"],
                                     name="Permits (NTL-weighted)", marker_color="#ff7f0e", opacity=0.7), secondary_y=False)
            fig_pm.add_trace(go.Scatter(x=hist_df["recorded_at"], y=hist_df["bank_transactions_count"],
                                         name="Bank Transactions", line=dict(color="#2ca02c", width=2.5)), secondary_y=True)
            fig_pm.update_layout(title="Permits vs. Bank Activity", height=300,
                                   margin=dict(l=0, r=0, t=40, b=0), plot_bgcolor="rgba(248,248,248,0.5)",
                                   legend=dict(orientation="h", y=-0.2))
            st.plotly_chart(fig_pm, use_container_width=True)

        cl2, cr2 = st.columns(2)
        with cl2:
            fig_cash = px.area(hist_df, x="recorded_at", y=["cash_only_count", "barter_count"],
                               title="Cash-Only & Barter Trends",
                               labels={"recorded_at": "", "value": "Count", "variable": "Signal"},
                               color_discrete_map={"cash_only_count": "#1f77b4", "barter_count": "#e377c2"})
            fig_cash.update_layout(height=260, margin=dict(l=0, r=0, t=40, b=0),
                                    plot_bgcolor="rgba(248,248,248,0.5)")
            st.plotly_chart(fig_cash, use_container_width=True)

        with cr2:
            fig_gold = px.line(hist_df, x="recorded_at", y="gold_listings_count",
                               title="Gold Listings (Wealth-Flight Signal)",
                               labels={"recorded_at": "", "gold_listings_count": "Gold Listings"},
                               color_discrete_sequence=["#e7ba52"])
            fig_gold.update_layout(height=260, margin=dict(l=0, r=0, t=40, b=0),
                                    plot_bgcolor="rgba(248,248,248,0.5)")
            st.plotly_chart(fig_gold, use_container_width=True)

    st.divider()

    # Heat score radar
    st.subheader("Heat Score Components")
    res = analytics.compute_heat_score(
        float(r.get("ntl_value", 0)), int(r.get("listing_urgency_count", 0)),
        int(r.get("building_permits_count", 0)), int(r.get("bank_transactions_count", 1)),
        int(r.get("gold_listings_count", 0)), int(r.get("cash_only_count", 0)),
        is_neighborhood=True,
    )
    comps = res["components"]
    col_rad, col_tbl = st.columns([1, 1.2])
    with col_rad:
        fig_rad = go.Figure(go.Scatterpolar(
            r=[comps["ntl_score"], comps["urgency_score"], comps["permit_score"],
               comps["gold_score"], comps["cash_score"]],
            theta=["NTL", "Urgency", "Permits/Bank", "Gold", "Cash-Only"],
            fill="toself", marker_color=colour, line_color=colour,
        ))
        fig_rad.update_layout(polar=dict(radialaxis=dict(range=[0, 100])),
                               showlegend=False, height=300, margin=dict(l=20, r=20, t=20, b=20))
        st.plotly_chart(fig_rad, use_container_width=True)
    with col_tbl:
        comp_df = pd.DataFrame([
            {"Component": "NTL Radiance",        "Score": comps["ntl_score"],     "Weight": "20%"},
            {"Component": "Listing Urgency",      "Score": comps["urgency_score"], "Weight": "20%"},
            {"Component": "Permit / Bank Ratio",  "Score": comps["permit_score"],  "Weight": "25%"},
            {"Component": "Gold Listings",        "Score": comps["gold_score"],    "Weight": "15%"},
            {"Component": "Cash-Only Listings",   "Score": comps["cash_score"],    "Weight": "20%"},
        ])
        st.dataframe(
            comp_df, use_container_width=True, hide_index=True,
            column_config={"Score": st.column_config.ProgressColumn(
                "Score (0–100)", min_value=0, max_value=100, format="%.0f")},
        )

# ─────────────────────────────────────────────────────────────────────────────
# 4. CONTRAST TOOL — two-neighborhood side-by-side
# ─────────────────────────────────────────────────────────────────────────────
elif view_mode == "⚖️ Contrast":
    if not contrast_nbh_a or not contrast_nbh_b:
        st.warning("Select two neighborhoods in the sidebar to compare.")
        st.stop()
    if contrast_nbh_a == contrast_nbh_b:
        st.warning("Select two **different** neighborhoods to compare.")
        st.stop()

    row_a = db.get_latest_data_by_neighborhood_name(contrast_nbh_a)
    row_b = db.get_latest_data_by_neighborhood_name(contrast_nbh_b)

    if not row_a or not row_b:
        st.warning("One or both neighborhoods have no data. Click Refresh.")
        st.stop()

    st.title("⚖️ Neighborhood Contrast")
    st.markdown(f"### {contrast_nbh_a} vs. {contrast_nbh_b}")

    # Shadow Economy Gap
    gap_result = analytics.shadow_economy_gap(row_a, row_b)
    gap_colour = {"HIGH": "#d62728", "MODERATE": "#ff7f0e", "LOW": "#2ca02c"}[gap_result["severity"]]
    st.markdown(
        f"""<div style="background:{gap_colour};color:white;padding:12px 20px;border-radius:8px;margin-bottom:16px">
        <b>Shadow Economy Gap: {gap_result['severity']}</b> &nbsp;|&nbsp;
        Gap Score: <b>{gap_result['gap']:.1f}</b> &nbsp;|&nbsp;
        More Informal: <b>{gap_result['more_informal']}</b>
        &nbsp;(A={gap_result['index_a']:.1f} vs B={gap_result['index_b']:.1f})
        </div>""",
        unsafe_allow_html=True,
    )

    # KPI columns
    metrics = [
        ("Heat Score",         "heat_score",               ""),
        ("NTL Radiance",       "ntl_value",                " nW/cm²/sr"),
        ("Permits (NTL-wtd)", "building_permits_count",   ""),
        ("Bank Transactions",  "bank_transactions_count",  ""),
        ("Urgency Listings",   "listing_urgency_count",    ""),
        ("Gold Listings",      "gold_listings_count",       ""),
        ("Cash-Only",          "cash_only_count",           ""),
        ("Barter",             "barter_count",              ""),
    ]

    ca, cb = st.columns(2)
    heat_a = float(row_a.get("heat_score", 0))
    heat_b = float(row_b.get("heat_score", 0))
    label_a, colour_a = analytics.classify_risk(heat_a)
    label_b, colour_b = analytics.classify_risk(heat_b)

    with ca:
        st.markdown(
            f'<div style="background:{colour_a};color:white;padding:8px 16px;border-radius:6px;text-align:center;">'
            f'<b>{contrast_nbh_a}</b><br>{row_a.get("gov_name","")}<br>'
            f'{label_a} — {heat_a:.1f}</div>', unsafe_allow_html=True)
        st.markdown("")
        for lbl, field, unit in metrics:
            val = float(row_a.get(field) or 0)
            st.metric(lbl, f"{val:,.1f}{unit}")

    with cb:
        st.markdown(
            f'<div style="background:{colour_b};color:white;padding:8px 16px;border-radius:6px;text-align:center;">'
            f'<b>{contrast_nbh_b}</b><br>{row_b.get("gov_name","")}<br>'
            f'{label_b} — {heat_b:.1f}</div>', unsafe_allow_html=True)
        st.markdown("")
        for lbl, field, unit in metrics:
            val_a = float(row_a.get(field) or 0)
            val_b = float(row_b.get(field) or 0)
            delta = val_b - val_a
            st.metric(lbl, f"{val_b:,.1f}{unit}",
                      delta=f"{delta:+.1f} vs {contrast_nbh_a}",
                      delta_color="inverse" if field in ("heat_score", "cash_only_count",
                                                          "barter_count", "gold_listings_count") else "normal")

    st.divider()

    # Side-by-side radar comparison
    st.subheader("Component Radar Comparison")
    res_a = analytics.compute_heat_score(
        float(row_a.get("ntl_value") or 0), int(row_a.get("listing_urgency_count") or 0),
        int(row_a.get("building_permits_count") or 0), int(row_a.get("bank_transactions_count") or 1),
        int(row_a.get("gold_listings_count") or 0), int(row_a.get("cash_only_count") or 0),
        is_neighborhood=True,
    )
    res_b = analytics.compute_heat_score(
        float(row_b.get("ntl_value") or 0), int(row_b.get("listing_urgency_count") or 0),
        int(row_b.get("building_permits_count") or 0), int(row_b.get("bank_transactions_count") or 1),
        int(row_b.get("gold_listings_count") or 0), int(row_b.get("cash_only_count") or 0),
        is_neighborhood=True,
    )
    theta = ["NTL", "Urgency", "Permits/Bank", "Gold", "Cash-Only"]

    fig_radar = go.Figure()
    fig_radar.add_trace(go.Scatterpolar(
        r=[res_a["components"][k] for k in ["ntl_score", "urgency_score", "permit_score", "gold_score", "cash_score"]],
        theta=theta, fill="toself", name=contrast_nbh_a, marker_color=colour_a,
    ))
    fig_radar.add_trace(go.Scatterpolar(
        r=[res_b["components"][k] for k in ["ntl_score", "urgency_score", "permit_score", "gold_score", "cash_score"]],
        theta=theta, fill="toself", name=contrast_nbh_b, marker_color=colour_b,
        opacity=0.75,
    ))
    fig_radar.update_layout(polar=dict(radialaxis=dict(range=[0, 100])),
                             showlegend=True, height=380,
                             legend=dict(orientation="h", y=-0.1),
                             margin=dict(l=40, r=40, t=20, b=40))
    st.plotly_chart(fig_radar, use_container_width=True)

    st.divider()

    # Bar comparison chart
    st.subheader("Signal-by-Signal Comparison")
    compare_metrics = [
        ("Urgency Listings",  "listing_urgency_count"),
        ("Gold Listings",     "gold_listings_count"),
        ("Cash-Only",         "cash_only_count"),
        ("Barter",            "barter_count"),
        ("Permits (wtd.)",    "building_permits_count"),
        ("Bank Transactions", "bank_transactions_count"),
        ("NTL × 10",          "ntl_value"),
    ]
    labels = [m[0] for m in compare_metrics]
    vals_a = [float(row_a.get(m[1]) or 0) * (10 if m[1] == "ntl_value" else 1) for m in compare_metrics]
    vals_b = [float(row_b.get(m[1]) or 0) * (10 if m[1] == "ntl_value" else 1) for m in compare_metrics]

    fig_comp = go.Figure()
    fig_comp.add_trace(go.Bar(name=contrast_nbh_a, x=labels, y=vals_a, marker_color=colour_a))
    fig_comp.add_trace(go.Bar(name=contrast_nbh_b, x=labels, y=vals_b, marker_color=colour_b, opacity=0.8))
    fig_comp.update_layout(barmode="group", height=340,
                            margin=dict(l=0, r=0, t=10, b=40),
                            legend=dict(orientation="h", y=1.05),
                            plot_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig_comp, use_container_width=True)

    st.divider()

    # Signal interpretations side-by-side
    sig_a = analytics.get_signal_interpretation(
        {**row_a, "neighborhood_name": contrast_nbh_a}, is_neighborhood=True)
    sig_b = analytics.get_signal_interpretation(
        {**row_b, "neighborhood_name": contrast_nbh_b}, is_neighborhood=True)

    sa_col, sb_col = st.columns(2)
    with sa_col:
        st.markdown(f"**Signals — {contrast_nbh_a}**")
        for s in sig_a:
            if s.startswith(("⚠️", "🔴", "🏗️")):
                st.error(s)
            elif s.startswith(("🥇", "💵", "🔄")):
                st.warning(s)
            else:
                st.success(s)
    with sb_col:
        st.markdown(f"**Signals — {contrast_nbh_b}**")
        for s in sig_b:
            if s.startswith(("⚠️", "🔴", "🏗️")):
                st.error(s)
            elif s.startswith(("🥇", "💵", "🔄")):
                st.warning(s)
            else:
                st.success(s)

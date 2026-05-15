"""
Jordan National Economic Nowcaster — v3
=========================================
Dark terminal aesthetic. Map-first layout. Real data pipeline.
Interactive zoom: governorate bubbles → neighborhood dots on zoom/click.
Side panel detail view. Seasonal signal banners.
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
from ntl_fetcher import verify_credentials, get_all_gov_ntl

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Jordan Economic Nowcaster",
    page_icon="🇯🇴",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Dark terminal theme ────────────────────────────────────────────────────────
st.markdown("""
<style>
  /* ── Base ── */
  html, body, [class*="css"] {
    font-family: 'Inter', 'Segoe UI', sans-serif;
    background-color: #0D1117 !important;
    color: #C9D1D9 !important;
  }
  .stApp { background-color: #0D1117 !important; }

  /* ── Sidebar ── */
  [data-testid="stSidebar"] {
    background-color: #161B22 !important;
    border-right: 1px solid #21262D !important;
  }
  [data-testid="stSidebar"] * { color: #C9D1D9 !important; }

  /* ── Headers ── */
  h1 { color: #00C851 !important; font-family: 'JetBrains Mono','Courier New',monospace !important;
       letter-spacing: -0.5px; }
  h2 { color: #00C851 !important; font-size: 1.1rem !important;
       font-family: 'JetBrains Mono','Courier New',monospace !important; }
  h3 { color: #8B949E !important; font-size: 0.95rem !important; text-transform: uppercase;
       letter-spacing: 0.08em; }

  /* ── Metric cards ── */
  [data-testid="stMetric"] {
    background: #161B22;
    border: 1px solid #21262D;
    border-radius: 8px;
    padding: 12px 16px !important;
  }
  [data-testid="stMetricLabel"] { color: #8B949E !important; font-size: 0.75rem !important;
    text-transform: uppercase; letter-spacing: 0.06em; }
  [data-testid="stMetricValue"] { color: #00C851 !important; font-family: monospace;
    font-size: 1.6rem !important; }
  [data-testid="stMetricDelta"] { font-size: 0.8rem !important; }

  /* ── Selectbox / radio ── */
  .stSelectbox > div > div, .stRadio > div {
    background: #161B22 !important;
    border-color: #30363D !important;
    color: #C9D1D9 !important;
  }
  .stRadio label { color: #C9D1D9 !important; }

  /* ── Buttons ── */
  .stButton > button {
    background: #21262D !important;
    color: #00C851 !important;
    border: 1px solid #00C851 !important;
    border-radius: 6px !important;
    font-family: monospace !important;
    letter-spacing: 0.05em !important;
  }
  .stButton > button:hover {
    background: #00C851 !important;
    color: #0D1117 !important;
  }

  /* ── Dividers ── */
  hr { border-color: #21262D !important; }

  /* ── Caption ── */
  .stCaption, caption { color: #8B949E !important; font-size: 0.78rem !important; }

  /* ── Expander ── */
  .streamlit-expanderHeader {
    background: #161B22 !important;
    border: 1px solid #21262D !important;
    color: #00C851 !important;
  }
  .streamlit-expanderContent { background: #161B22 !important; border: 1px solid #21262D; }

  /* ── DataFrames ── */
  .stDataFrame { border: 1px solid #21262D !important; border-radius: 6px; }
  .stDataFrame th { background: #161B22 !important; color: #00C851 !important; }
  .stDataFrame td { background: #0D1117 !important; color: #C9D1D9 !important; }

  /* ── Alert banners ── */
  .alert-warn {
    background: #1E1A0A;
    border-left: 4px solid #FF9800;
    padding: 10px 14px;
    border-radius: 0 6px 6px 0;
    margin: 6px 0;
    font-size: 0.88rem;
  }
  .alert-info {
    background: #0A1626;
    border-left: 4px solid #00BCD4;
    padding: 10px 14px;
    border-radius: 0 6px 6px 0;
    margin: 6px 0;
    font-size: 0.88rem;
  }
  .alert-critical {
    background: #1A0A0A;
    border-left: 4px solid #FF2A2A;
    padding: 10px 14px;
    border-radius: 0 6px 6px 0;
    margin: 6px 0;
    font-size: 0.88rem;
  }

  /* ── KPI panel ── */
  .kpi-panel {
    background: #161B22;
    border: 1px solid #21262D;
    border-radius: 8px;
    padding: 14px 18px;
    margin-bottom: 10px;
  }
  .kpi-title { color: #8B949E; font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.08em; }
  .kpi-value { color: #00C851; font-family: monospace; font-size: 1.5rem; font-weight: 700; }
  .kpi-sub   { color: #8B949E; font-size: 0.78rem; margin-top: 2px; }

  /* ── Signal badge ── */
  .sig-badge {
    display: inline-block;
    padding: 3px 9px;
    border-radius: 4px;
    font-size: 0.76rem;
    font-family: monospace;
    font-weight: 600;
    margin: 2px;
  }
  .sig-critical { background:#3D0000; color:#FF2A2A; border:1px solid #FF2A2A; }
  .sig-high     { background:#2D1800; color:#FF9800; border:1px solid #FF9800; }
  .sig-moderate { background:#1F1A00; color:#E7BA52; border:1px solid #E7BA52; }
  .sig-low      { background:#001A08; color:#00C851; border:1px solid #00C851; }

  /* ── Jordan flag stripe (top bar) ── */
  .jordan-bar {
    background: linear-gradient(90deg,#007A3D 33%,#fff 33%,#fff 66%,#CE1126 66%);
    height: 5px;
    width: 100%;
    margin-bottom: 0;
  }

  /* ── Plotly chart backgrounds ── */
  .js-plotly-plot .plotly { background: transparent !important; }

  /* ── Tab styles ── */
  .stTabs [data-baseweb="tab-list"] { background: #161B22; border-radius: 8px; gap: 2px; }
  .stTabs [data-baseweb="tab"] { background: #21262D; color: #8B949E !important;
    border-radius: 6px; font-family: monospace; }
  .stTabs [aria-selected="true"] { background: #00C851 !important; color: #0D1117 !important; }

  /* ── Tooltip / info ── */
  .stTooltipIcon { color: #8B949E !important; }

  /* ── Hide Streamlit chrome ── */
  #MainMenu, footer, [data-testid="stToolbar"] { display: none !important; }
  .block-container { padding-top: 0.8rem !important; padding-bottom: 1rem !important; }
</style>
""", unsafe_allow_html=True)

# ── Bootstrap: seed on first run ───────────────────────────────────────────────
@st.cache_resource
def ensure_seeded():
    try:
        row = db.fetch_one("SELECT COUNT(*) as cnt FROM jordan_national_data")
        if row and row["cnt"] == 0:
            import seed_data
            seed_data.seed(verbose=False)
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
    for col in ["shadow_economy_flag", "informal_construction_flag", "hyper_local_stress_flag"]:
        if col in df.columns:
            df[col + "_str"] = df[col].apply(lambda x: "YES" if x else "No")
    return df

def plotly_dark_layout(fig, height=500):
    fig.update_layout(
        paper_bgcolor="#0D1117",
        plot_bgcolor="#0D1117",
        font=dict(color="#C9D1D9", family="monospace"),
        height=height,
        margin=dict(l=10, r=10, t=30, b=10),
    )
    fig.update_xaxes(gridcolor="#21262D", zerolinecolor="#21262D")
    fig.update_yaxes(gridcolor="#21262D", zerolinecolor="#21262D")
    return fig

def risk_badge_html(score: float) -> str:
    label, colour = analytics.classify_risk(score)
    cls = {"CRITICAL": "sig-critical", "HIGH": "sig-high",
           "MODERATE": "sig-moderate", "LOW": "sig-low"}.get(label, "sig-low")
    return f'<span class="sig-badge {cls}">{label} {score:.0f}</span>'

def kpi_html(title: str, value: str, sub: str = "") -> str:
    return (
        f'<div class="kpi-panel">'
        f'<div class="kpi-title">{title}</div>'
        f'<div class="kpi-value">{value}</div>'
        f'<div class="kpi-sub">{sub}</div>'
        f'</div>'
    )

def seasonal_banner(sigs: list[dict]):
    for s in sigs:
        cls = "alert-critical" if s["severity"] == "CRITICAL" else (
              "alert-warn" if s["severity"] == "WARN" else "alert-info")
        st.markdown(
            f'<div class="{cls}">{s["icon"]} <strong>{s["signal"]}</strong>'
            f'<br><span style="color:#8B949E">{s["description"]}</span></div>',
            unsafe_allow_html=True,
        )

def _gov_id_from_name(name: str) -> int | None:
    for g in load_govs():
        if g["name"] == name:
            return g["id"]
    return None

def _nbh_names_for_gov(gov_id: int) -> list[str]:
    rows = load_nbh_for_gov(gov_id)
    return [r["neighborhood_name"] for r in rows] if rows else []

MAP_STYLE = "carto-darkmatter"   # dark tiles matching theme

# ══════════════════════════════════════════════════════════════════════════════
# TOP BAR
# ══════════════════════════════════════════════════════════════════════════════
st.markdown('<div class="jordan-bar"></div>', unsafe_allow_html=True)

top_left, top_center, top_right = st.columns([2, 5, 3])
with top_left:
    st.markdown("### 🇯🇴 Jordan Nowcaster")
    st.caption("Formal vs. Informal Economy · Real-Time Monitor")

with top_center:
    dos = load_dos_summary()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("GDP Growth", f"{dos.get('gdp_growth', 2.6):.1f}%", "Q1 2026")
    c2.metric("CPI", f"{dos.get('cpi', 108.4):.1f}", "Apr 2026")
    c3.metric("Gold JOD/g", f"{dos.get('gold_price', 96.2):.1f}", "↑ May 2026")
    c4.metric("Permits/mo", f"{int(dos.get('permits_national', 5040)):,}", "+26% YoY")

with top_right:
    harvest_status = db.get_harvest_status()
    hours_stale = harvest_status.get("hours_since_last", 0) if harvest_status else 999
    if hours_stale and hours_stale > 168:
        st.markdown('<div class="alert-warn">⚠️ Data is >7 days old. Refresh recommended.</div>',
                    unsafe_allow_html=True)
    elif hours_stale and hours_stale < 24:
        st.markdown('<div class="alert-info">✅ Data refreshed within 24h</div>',
                    unsafe_allow_html=True)
    col_r1, col_r2 = st.columns(2)
    with col_r1:
        if st.button("⟳ Refresh Data", use_container_width=True):
            with st.spinner("Running harvest…"):
                harvester.run_full_harvest(use_live=False)
                dos_monitor.fetch_and_store_indicators()
                st.cache_data.clear()
                st.rerun()
    with col_r2:
        ntl_status = verify_credentials()
        status_txt = "NASA ✓" if ntl_status["status"] == "ok" else "NASA ✗"
        status_col = "#00C851" if ntl_status["status"] == "ok" else "#FF9800"
        st.markdown(
            f'<div style="text-align:center;padding:6px 0;font-family:monospace;'
            f'color:{status_col};font-size:0.85rem;">{status_txt}</div>',
            unsafe_allow_html=True,
        )

st.divider()

# ══════════════════════════════════════════════════════════════════════════════
# VIEW TABS
# ══════════════════════════════════════════════════════════════════════════════
tab_national, tab_gov, tab_nbh, tab_contrast, tab_sources = st.tabs([
    "🗺️  NATIONAL MAP",
    "🏙️  GOVERNORATE DRILL-DOWN",
    "📍  NEIGHBORHOOD",
    "⚖️  CONTRAST",
    "📡  DATA SOURCES",
])

# ──────────────────────────────────────────────────────────────────────────────
# TAB 1 — NATIONAL MAP (main experience)
# ──────────────────────────────────────────────────────────────────────────────
with tab_national:
    gov_rows = load_latest_gov()
    if not gov_rows:
        st.warning("No data yet — refreshing…")
        st.stop()

    gov_df = enrich_df(pd.DataFrame(gov_rows))

    # ── Seasonal banners ──
    all_nbh_rows = load_all_nbh()
    if all_nbh_rows:
        nbh_all_df = pd.DataFrame(all_nbh_rows)
        total_livestock = int(nbh_all_df.get("listing_urgency_count", pd.Series([0])).sum() * 0.08)
        total_cash      = int(nbh_all_df.get("cash_only_count",       pd.Series([0])).sum() * 0.5) if "cash_only_count" in nbh_all_df.columns else 0
        total_barter    = int(nbh_all_df.get("barter_count",          pd.Series([0])).sum()) if "barter_count" in nbh_all_df.columns else 0
        seasonal_sigs   = analytics.detect_seasonal_signals(total_livestock, total_cash, total_barter, "mixed")
        if seasonal_sigs:
            st.markdown("#### 🚨 LIVE SEASONAL SIGNALS")
            seasonal_banner(seasonal_sigs)

    # ── Map + side panel layout ────────────────────────────────────────────────
    map_col, panel_col = st.columns([2.8, 1])

    with map_col:
        # State: which governorate is focused
        if "focused_gov" not in st.session_state:
            st.session_state.focused_gov = None

        zoom_level = 6.2
        center = {"lat": 31.5, "lon": 36.5}

        # If a gov is focused, zoom into it
        focused_row = None
        if st.session_state.focused_gov:
            focused_row = gov_df[gov_df["name"] == st.session_state.focused_gov]
            if not focused_row.empty:
                r = focused_row.iloc[0]
                center = {"lat": r["lat"], "lon": r["lon"]}
                zoom_level = 9.0

        # Gov-level bubbles
        fig_map = px.scatter_map(
            gov_df,
            lat="lat", lon="lon",
            size="heat_score",
            color="heat_score",
            color_continuous_scale=["#00C851", "#E7BA52", "#FF9800", "#FF2A2A"],
            range_color=[0, 100],
            hover_name="name",
            hover_data={
                "heat_score": ":.1f",
                "shadow_economy_flag_str": True,
                "informal_construction_flag_str": True,
                "building_permits_count": True,
                "bank_transactions_count": True,
                "ntl_value": ":.2f",
                "lat": False, "lon": False,
            },
            labels={
                "heat_score": "Heat Score",
                "shadow_economy_flag_str": "Shadow Economy",
                "informal_construction_flag_str": "Informal Construction",
                "building_permits_count": "Building Permits",
                "bank_transactions_count": "Bank Transactions",
                "ntl_value": "NTL (nW/cm²/sr)",
            },
            zoom=zoom_level,
            center=center,
            map_style=MAP_STYLE,
            size_max=50,
        )

        # If focused, overlay neighborhood dots
        if st.session_state.focused_gov:
            fgov_id = _gov_id_from_name(st.session_state.focused_gov)
            if fgov_id:
                nbh_rows = load_nbh_for_gov(fgov_id)
                if nbh_rows:
                    nbh_df_f = enrich_df(pd.DataFrame(nbh_rows))
                    nbh_trace = go.Scattermap(
                        lat=nbh_df_f["lat"].tolist(),
                        lon=nbh_df_f["lon"].tolist(),
                        mode="markers+text",
                        marker=dict(
                            size=nbh_df_f["heat_score"].apply(lambda x: max(8, x / 4)).tolist(),
                            color=nbh_df_f["heat_score"].tolist(),
                            colorscale=[[0,"#00C851"],[0.5,"#FF9800"],[1,"#FF2A2A"]],
                            opacity=0.85,
                            showscale=False,
                        ),
                        text=nbh_df_f["neighborhood_name"].tolist(),
                        textposition="top center",
                        textfont=dict(size=9, color="#C9D1D9"),
                        customdata=nbh_df_f[["heat_score","neighborhood_type"]].values,
                        hovertemplate=(
                            "<b>%{text}</b><br>"
                            "Heat Score: %{customdata[0]:.1f}<br>"
                            "Type: %{customdata[1]}<extra></extra>"
                        ),
                        name="Neighborhoods",
                    )
                    fig_map.add_trace(nbh_trace)

        fig_map.update_layout(
            paper_bgcolor="#0D1117",
            plot_bgcolor="#0D1117",
            font=dict(color="#C9D1D9"),
            height=580,
            margin=dict(r=0, t=0, l=0, b=0),
            coloraxis_colorbar=dict(
                title="Heat Score",
                tickfont=dict(color="#C9D1D9"),
                title_font=dict(color="#8B949E"),
                bgcolor="#161B22",
                bordercolor="#21262D",
            ),
            legend=dict(bgcolor="#161B22", bordercolor="#21262D", font=dict(color="#C9D1D9")),
        )
        st.plotly_chart(fig_map, use_container_width=True, config={"scrollZoom": True})

        # ── Click-to-focus buttons under map ──────────────────────────────────
        st.caption("Click a governorate below to zoom + overlay neighborhoods:")
        gov_names = sorted(gov_df["name"].tolist())
        btn_cols = st.columns(6)
        for i, gname in enumerate(gov_names):
            with btn_cols[i % 6]:
                grow = gov_df[gov_df["name"] == gname].iloc[0]
                label_col = analytics.classify_risk(grow["heat_score"])[1]
                is_active = st.session_state.focused_gov == gname
                label = f"{'▶ ' if is_active else ''}{gname}"
                if st.button(label, key=f"gov_btn_{gname}", use_container_width=True):
                    if is_active:
                        st.session_state.focused_gov = None
                    else:
                        st.session_state.focused_gov = gname
                    st.rerun()

    with panel_col:
        st.markdown("#### 📊 DETAIL PANEL")

        if st.session_state.focused_gov:
            fgov_row = gov_df[gov_df["name"] == st.session_state.focused_gov]
            if not fgov_row.empty:
                row = fgov_row.iloc[0]
                label, _ = analytics.classify_risk(row["heat_score"])
                cls = {"CRITICAL": "sig-critical", "HIGH": "sig-high",
                       "MODERATE": "sig-moderate", "LOW": "sig-low"}.get(label, "sig-low")

                st.markdown(
                    f'<div style="text-align:center;margin-bottom:10px;">'
                    f'<div style="color:#00C851;font-family:monospace;font-size:1.1rem;'
                    f'font-weight:700;">{row["name"]}</div>'
                    f'<span class="sig-badge {cls}">{label} · {row["heat_score"]:.0f}/100</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

                # KPIs
                st.markdown(kpi_html("NTL Radiance", f"{row['ntl_value']:.2f}", "nW/cm²/sr"), unsafe_allow_html=True)
                st.markdown(kpi_html("Building Permits", f"{int(row['building_permits_count']):,}", "Monthly (DoS-calibrated)"), unsafe_allow_html=True)
                st.markdown(kpi_html("Banking Activity", f"{int(row['bank_transactions_count']):,}", "JoPACC downscaled tx"), unsafe_allow_html=True)
                st.markdown(kpi_html("Gold Listings", f"{int(row['gold_listings_count'])}", "OpenSooq"), unsafe_allow_html=True)
                st.markdown(kpi_html("Cash-Only Listings", f"{int(row['cash_only_count'])}", "كاش فقط signal"), unsafe_allow_html=True)
                st.markdown(kpi_html("Barter Count", f"{int(row['barter_count'])}", "بدل/مقايضة signal"), unsafe_allow_html=True)

                # Flags
                st.markdown("**Flags**")
                flags = []
                if row.get("shadow_economy_flag"):
                    flags.append('<span class="sig-badge sig-critical">Shadow Economy</span>')
                if row.get("informal_construction_flag"):
                    flags.append('<span class="sig-badge sig-high">Informal Construction</span>')
                if row.get("hyper_local_stress_flag"):
                    flags.append('<span class="sig-badge sig-high">Hyper-Local Stress</span>')
                if flags:
                    st.markdown(" ".join(flags), unsafe_allow_html=True)
                else:
                    st.markdown('<span class="sig-badge sig-low">No flags</span>', unsafe_allow_html=True)

                # Signals
                sigs = analytics.get_signal_interpretation(dict(row))
                with st.expander("Signal Analysis", expanded=True):
                    for sig in sigs:
                        st.markdown(sig)

                # Mini history chart
                gov_id = _gov_id_from_name(row["name"])
                if gov_id:
                    hist = load_gov_history(gov_id)
                    if hist:
                        hdf = pd.DataFrame(hist)
                        hdf["recorded_at"] = pd.to_datetime(hdf["recorded_at"])
                        fig_h = go.Figure(go.Scatter(
                            x=hdf["recorded_at"], y=hdf["heat_score"],
                            mode="lines+markers",
                            line=dict(color="#00C851", width=2),
                            marker=dict(color="#00C851", size=5),
                            fill="tozeroy",
                            fillcolor="rgba(0,200,81,0.08)",
                        ))
                        plotly_dark_layout(fig_h, height=160)
                        fig_h.update_layout(
                            title=dict(text="12-Week Heat Score", font=dict(color="#8B949E", size=11)),
                            xaxis=dict(showticklabels=False),
                            yaxis=dict(range=[0, 100]),
                        )
                        st.plotly_chart(fig_h, use_container_width=True)
        else:
            # Default: national leaderboard
            st.markdown("**Heat Score Ranking**")
            df_s = gov_df.sort_values("heat_score", ascending=False)
            for _, row in df_s.iterrows():
                label, _ = analytics.classify_risk(row["heat_score"])
                cls = {"CRITICAL": "sig-critical", "HIGH": "sig-high",
                       "MODERATE": "sig-moderate", "LOW": "sig-low"}.get(label, "sig-low")
                bar_w = int(row["heat_score"])
                st.markdown(
                    f'<div style="margin:4px 0;">'
                    f'<div style="display:flex;justify-content:space-between;align-items:center;">'
                    f'<span style="font-size:0.82rem;color:#C9D1D9;">{row["name"]}</span>'
                    f'<span class="sig-badge {cls}">{row["heat_score"]:.0f}</span>'
                    f'</div>'
                    f'<div style="background:#21262D;border-radius:3px;height:4px;margin-top:3px;">'
                    f'<div style="width:{bar_w}%;height:4px;border-radius:3px;'
                    f'background:{row["risk_colour"]};"></div></div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

    # ── National signal summary (below map) ──────────────────────────────────
    st.divider()
    st.markdown("#### 📈 NATIONAL SIGNAL MATRIX")
    sc1, sc2, sc3 = st.columns(3)

    with sc1:
        fig_s = go.Figure(go.Bar(
            x=gov_df.sort_values("building_permits_count", ascending=True)["building_permits_count"],
            y=gov_df.sort_values("building_permits_count", ascending=True)["name"],
            orientation="h",
            marker_color="#00C851",
            opacity=0.85,
        ))
        plotly_dark_layout(fig_s, 320)
        fig_s.update_layout(title=dict(text="📋 Building Permits", font=dict(color="#8B949E", size=12)),
                             xaxis_title=None, yaxis_title=None)
        st.plotly_chart(fig_s, use_container_width=True)

    with sc2:
        fig_g = go.Figure(go.Bar(
            x=gov_df.sort_values("gold_listings_count", ascending=True)["gold_listings_count"],
            y=gov_df.sort_values("gold_listings_count", ascending=True)["name"],
            orientation="h",
            marker_color="#E7BA52",
            opacity=0.85,
        ))
        plotly_dark_layout(fig_g, 320)
        fig_g.update_layout(title=dict(text="🥇 Gold Listings", font=dict(color="#8B949E", size=12)),
                             xaxis_title=None, yaxis_title=None)
        st.plotly_chart(fig_g, use_container_width=True)

    with sc3:
        fig_c = go.Figure(go.Bar(
            x=gov_df.sort_values("cash_only_count", ascending=True)["cash_only_count"],
            y=gov_df.sort_values("cash_only_count", ascending=True)["name"],
            orientation="h",
            marker_color="#FF9800",
            opacity=0.85,
        ))
        plotly_dark_layout(fig_c, 320)
        fig_c.update_layout(title=dict(text="💵 Cash-Only Listings (كاش فقط)", font=dict(color="#8B949E", size=12)),
                             xaxis_title=None, yaxis_title=None)
        st.plotly_chart(fig_c, use_container_width=True)

    # Shadow economy scatter
    st.markdown("#### 🌑 SHADOW ECONOMY SCATTER · Permits vs Banking Activity")
    fig_sc = px.scatter(
        gov_df,
        x="bank_transactions_count",
        y="building_permits_count",
        color="heat_score",
        size="heat_score",
        hover_name="name",
        color_continuous_scale=["#00C851", "#E7BA52", "#FF2A2A"],
        range_color=[0, 100],
        labels={
            "bank_transactions_count": "Banking Activity (JoPACC proxy)",
            "building_permits_count": "Building Permits",
            "heat_score": "Heat Score",
        },
        size_max=35,
    )
    # Shadow economy quadrant line
    fig_sc.add_hline(y=analytics.NATIONAL_AVG_PERMITS * analytics.PERMIT_SPIKE_FACTOR,
                     line_dash="dash", line_color="#FF2A2A", opacity=0.5,
                     annotation_text="+26% DoS threshold", annotation_font_color="#FF2A2A")
    fig_sc.add_vline(x=analytics.NATIONAL_AVG_BANK_TX * 0.75,
                     line_dash="dash", line_color="#FF9800", opacity=0.5,
                     annotation_text="Banking floor 75%", annotation_font_color="#FF9800")
    plotly_dark_layout(fig_sc, 380)
    st.plotly_chart(fig_sc, use_container_width=True)


# ──────────────────────────────────────────────────────────────────────────────
# TAB 2 — GOVERNORATE DRILL-DOWN
# ──────────────────────────────────────────────────────────────────────────────
with tab_gov:
    gov_rows2 = load_latest_gov()
    if not gov_rows2:
        st.info("No data available.")
        st.stop()

    gov_df2  = enrich_df(pd.DataFrame(gov_rows2))
    gov_names2 = sorted([r["name"] for r in gov_rows2])

    g_col1, g_col2 = st.columns([1, 3])
    with g_col1:
        selected_gov = st.selectbox("Select Governorate", gov_names2, key="gov_select2")

    gov_id2   = _gov_id_from_name(selected_gov)
    nbh_rows2 = load_nbh_for_gov(gov_id2) if gov_id2 else []

    if not nbh_rows2:
        st.info("No neighborhood data for this governorate yet.")
        st.stop()

    nbh_df2 = enrich_df(pd.DataFrame(nbh_rows2))

    # Auto-zoom bounding box
    lat_vals = nbh_df2["lat"].tolist()
    lon_vals = nbh_df2["lon"].tolist()
    lat_min, lat_max = min(lat_vals), max(lat_vals)
    lon_min, lon_max = min(lon_vals), max(lon_vals)
    center_lat = (lat_min + lat_max) / 2
    center_lon = (lon_min + lon_max) / 2
    lat_span   = max(lat_max - lat_min, 0.05)
    zoom_level2 = max(7, min(12, round(8.5 - lat_span * 3)))

    map_col2, panel_col2 = st.columns([2.4, 1])

    with map_col2:
        fig_nbh_map = px.scatter_map(
            nbh_df2,
            lat="lat", lon="lon",
            size="heat_score",
            color="heat_score",
            color_continuous_scale=["#00C851", "#E7BA52", "#FF9800", "#FF2A2A"],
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
                "bank_transactions_count": "Banking Activity",
                "ntl_value": "NTL (nW/cm²/sr)",
                "spatial_permit_weight": "NTL Weight",
                "hyper_local_stress_flag": "Hyper-Local Stress",
            },
            text="neighborhood_name",
            zoom=zoom_level2,
            center={"lat": center_lat, "lon": center_lon},
            map_style=MAP_STYLE,
            size_max=45,
        )
        fig_nbh_map.update_traces(textposition="top center", textfont=dict(size=10, color="#C9D1D9"))
        fig_nbh_map.update_layout(
            paper_bgcolor="#0D1117",
            font=dict(color="#C9D1D9"),
            height=520,
            margin=dict(r=0, t=0, l=0, b=0),
            coloraxis_colorbar=dict(
                title="Heat Score",
                tickfont=dict(color="#C9D1D9"),
                bgcolor="#161B22", bordercolor="#21262D",
            ),
        )
        st.plotly_chart(fig_nbh_map, use_container_width=True)

        # NTL-weighted permit distribution
        st.markdown("#### 🛰️ NTL-WEIGHTED PERMIT DISTRIBUTION")
        nbh_sorted = nbh_df2.sort_values("building_permits_count", ascending=True)
        fig_permit = go.Figure()
        fig_permit.add_trace(go.Bar(
            x=nbh_sorted["building_permits_count"],
            y=nbh_sorted["neighborhood_name"],
            orientation="h",
            marker=dict(
                color=nbh_sorted["heat_score"],
                colorscale=[[0,"#00C851"],[0.5,"#FF9800"],[1,"#FF2A2A"]],
                showscale=True,
                colorbar=dict(title="Heat Score", tickfont=dict(color="#C9D1D9")),
            ),
            text=nbh_sorted["building_permits_count"].apply(lambda x: f"{int(x):,}"),
            textposition="outside",
            textfont=dict(color="#C9D1D9", size=10),
        ))
        plotly_dark_layout(fig_permit, 320)
        fig_permit.update_layout(xaxis_title="NTL-Spatially Weighted Permits", yaxis_title=None)
        st.plotly_chart(fig_permit, use_container_width=True)

    with panel_col2:
        st.markdown("#### 🏙️ NEIGHBORHOOD RANKING")
        nbh_sorted2 = nbh_df2.sort_values("heat_score", ascending=False)
        for _, row in nbh_sorted2.iterrows():
            label, _ = analytics.classify_risk(row["heat_score"])
            cls = {"CRITICAL": "sig-critical", "HIGH": "sig-high",
                   "MODERATE": "sig-moderate", "LOW": "sig-low"}.get(label, "sig-low")
            flags_str = ""
            if row.get("shadow_economy_flag"):
                flags_str += '<span style="color:#FF2A2A;font-size:0.7rem;">● SE</span> '
            if row.get("hyper_local_stress_flag"):
                flags_str += '<span style="color:#FF9800;font-size:0.7rem;">● HS</span> '
            st.markdown(
                f'<div style="background:#161B22;border:1px solid #21262D;border-radius:6px;'
                f'padding:8px 12px;margin:4px 0;">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;">'
                f'<span style="font-size:0.85rem;color:#C9D1D9;font-family:monospace;">'
                f'{row["neighborhood_name"]}</span>'
                f'<span class="sig-badge {cls}">{row["heat_score"]:.0f}</span>'
                f'</div>'
                f'<div style="margin-top:4px;font-size:0.75rem;color:#8B949E;">'
                f'{row.get("neighborhood_type","").upper()} {flags_str}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

        st.divider()
        st.markdown("#### 🔬 INFORMALITY MATRIX")
        matrix_cols = ["neighborhood_name", "listing_urgency_count",
                       "gold_listings_count", "cash_only_count", "barter_count"]
        matrix_cols_exist = [c for c in matrix_cols if c in nbh_df2.columns]
        if matrix_cols_exist:
            mat = nbh_df2[matrix_cols_exist].rename(columns={
                "neighborhood_name": "Area",
                "listing_urgency_count": "Urgency",
                "gold_listings_count": "Gold",
                "cash_only_count": "Cash",
                "barter_count": "Barter",
            }).set_index("Area")
            st.dataframe(mat, use_container_width=True)


# ──────────────────────────────────────────────────────────────────────────────
# TAB 3 — NEIGHBORHOOD DEEP-DIVE
# ──────────────────────────────────────────────────────────────────────────────
with tab_nbh:
    n_col1, n_col2 = st.columns([1, 2])
    with n_col1:
        gov_rows3   = load_latest_gov()
        gov_names3  = sorted([r["name"] for r in gov_rows3])
        sel_gov3    = st.selectbox("Governorate", gov_names3, key="nbh_gov3")
        gov_id3     = _gov_id_from_name(sel_gov3)
        nbh_names3  = _nbh_names_for_gov(gov_id3) if gov_id3 else []
        sel_nbh3    = st.selectbox("Neighborhood", nbh_names3, key="nbh_nbh3") if nbh_names3 else None

    if not sel_nbh3:
        st.info("Select a neighborhood to explore.")
        st.stop()

    nbh_data3 = db.get_latest_data_by_neighborhood_name(sel_nbh3)
    if not nbh_data3:
        st.warning("No data for this neighborhood yet.")
        st.stop()

    row3 = nbh_data3
    label3, colour3 = analytics.classify_risk(row3.get("heat_score", 0))
    cls3 = {"CRITICAL":"sig-critical","HIGH":"sig-high","MODERATE":"sig-moderate","LOW":"sig-low"}.get(label3,"sig-low")

    # Header
    st.markdown(
        f'<div style="background:#161B22;border:1px solid #21262D;border-radius:8px;'
        f'padding:16px 20px;margin-bottom:14px;">'
        f'<div style="font-family:monospace;font-size:1.3rem;color:#00C851;font-weight:700;">'
        f'{row3.get("neighborhood_name")} · {row3.get("gov_name")}</div>'
        f'<div style="margin-top:6px;">'
        f'<span class="sig-badge {cls3}">{label3} · {row3.get("heat_score",0):.0f}/100</span>'
        f'<span style="margin-left:8px;color:#8B949E;font-size:0.8rem;">'
        f'Zone type: {row3.get("neighborhood_type","").upper()}</span>'
        f'</div></div>',
        unsafe_allow_html=True,
    )

    # Seasonal banners for this neighborhood
    nbh_seasonal = analytics.detect_seasonal_signals(
        row3.get("listing_urgency_count", 0) // 10,
        row3.get("cash_only_count", 0),
        row3.get("barter_count", 0),
        row3.get("neighborhood_type", "mixed"),
    )
    if nbh_seasonal:
        seasonal_banner(nbh_seasonal)

    # Metrics row
    m1, m2, m3, m4, m5, m6 = st.columns(6)
    m1.metric("Heat Score",  f'{row3.get("heat_score",0):.1f}',  "/ 100")
    m2.metric("NTL",         f'{row3.get("ntl_value",0):.2f}',   "nW/cm²/sr")
    m3.metric("Permits",     f'{int(row3.get("building_permits_count",0)):,}', "NTL-weighted")
    m4.metric("Banking",     f'{int(row3.get("bank_transactions_count",0)):,}', "JoPACC proxy")
    m5.metric("Cash-Only",   f'{int(row3.get("cash_only_count",0))}',           "كاش فقط")
    m6.metric("Barter",      f'{int(row3.get("barter_count",0))}',              "بدل/مقايضة")

    st.divider()

    # History charts
    nbh_hist = None
    if row3.get("nbh_id"):
        nbh_hist_rows = load_nbh_history(row3["nbh_id"])
        if nbh_hist_rows:
            nbh_hist = pd.DataFrame(nbh_hist_rows)
            nbh_hist["recorded_at"] = pd.to_datetime(nbh_hist["recorded_at"])

    if nbh_hist is not None and not nbh_hist.empty:
        h1, h2 = st.columns(2)
        with h1:
            fig_hs = go.Figure(go.Scatter(
                x=nbh_hist["recorded_at"], y=nbh_hist["heat_score"],
                mode="lines+markers",
                line=dict(color="#00C851", width=2),
                fill="tozeroy", fillcolor="rgba(0,200,81,0.07)",
                name="Heat Score",
            ))
            plotly_dark_layout(fig_hs, 240)
            fig_hs.update_layout(title=dict(text="12-Week Heat Score Trend", font=dict(color="#8B949E",size=11)),
                                  yaxis=dict(range=[0,100]))
            st.plotly_chart(fig_hs, use_container_width=True)

        with h2:
            fig_ntl = go.Figure()
            fig_ntl.add_trace(go.Scatter(
                x=nbh_hist["recorded_at"], y=nbh_hist["ntl_value"],
                mode="lines", name="NTL",
                line=dict(color="#00BCD4", width=2),
            ))
            if "building_permits_count" in nbh_hist.columns:
                fig_ntl.add_trace(go.Bar(
                    x=nbh_hist["recorded_at"], y=nbh_hist["building_permits_count"],
                    name="Permits", marker_color="rgba(0,200,81,0.4)",
                    yaxis="y2",
                ))
                fig_ntl.update_layout(yaxis2=dict(overlaying="y", side="right", showgrid=False,
                                                   tickfont=dict(color="#00C851"),
                                                   title=dict(text="Permits", font=dict(color="#00C851"))))
            plotly_dark_layout(fig_ntl, 240)
            fig_ntl.update_layout(title=dict(text="NTL vs Building Permits", font=dict(color="#8B949E",size=11)))
            st.plotly_chart(fig_ntl, use_container_width=True)

        h3, h4 = st.columns(2)
        with h3:
            if "cash_only_count" in nbh_hist.columns and "barter_count" in nbh_hist.columns:
                fig_cash = go.Figure()
                fig_cash.add_trace(go.Scatter(
                    x=nbh_hist["recorded_at"], y=nbh_hist["cash_only_count"],
                    mode="lines", name="Cash-Only (كاش فقط)",
                    line=dict(color="#FF9800", width=2),
                ))
                fig_cash.add_trace(go.Scatter(
                    x=nbh_hist["recorded_at"], y=nbh_hist["barter_count"],
                    mode="lines", name="Barter (بدل)",
                    line=dict(color="#FF2A2A", width=2, dash="dot"),
                ))
                plotly_dark_layout(fig_cash, 240)
                fig_cash.update_layout(title=dict(text="Cash & Barter Trend", font=dict(color="#8B949E",size=11)))
                st.plotly_chart(fig_cash, use_container_width=True)

        with h4:
            if "gold_listings_count" in nbh_hist.columns:
                fig_gold = go.Figure(go.Bar(
                    x=nbh_hist["recorded_at"], y=nbh_hist["gold_listings_count"],
                    marker_color="#E7BA52", opacity=0.85, name="Gold listings",
                ))
                plotly_dark_layout(fig_gold, 240)
                fig_gold.update_layout(title=dict(text="🥇 Gold Listing Volume", font=dict(color="#8B949E",size=11)))
                st.plotly_chart(fig_gold, use_container_width=True)

    # Radar chart
    comp_data = row3.get("components") or {}
    if not comp_data:
        hs = float(row3.get("heat_score", 50))
        comp_data = {
            "ntl_score": 50, "urgency_score": 50,
            "permit_score": 50, "gold_score": 50, "cash_score": 50,
        }

    radar_cats  = ["NTL", "Urgency", "Permits", "Gold", "Cash-Only"]
    radar_vals  = [
        comp_data.get("ntl_score", 50),
        comp_data.get("urgency_score", 50),
        comp_data.get("permit_score", 50),
        comp_data.get("gold_score", 50),
        comp_data.get("cash_score", 50),
    ]
    fig_radar = go.Figure(go.Scatterpolar(
        r=radar_vals + [radar_vals[0]],
        theta=radar_cats + [radar_cats[0]],
        fill="toself",
        fillcolor="rgba(0,200,81,0.12)",
        line=dict(color="#00C851", width=2),
        marker=dict(color="#00C851", size=6),
        name="Heat Components",
    ))
    fig_radar.update_layout(
        polar=dict(
            bgcolor="#161B22",
            radialaxis=dict(range=[0,100], tickfont=dict(color="#8B949E"), gridcolor="#21262D"),
            angularaxis=dict(tickfont=dict(color="#C9D1D9"), gridcolor="#21262D"),
        ),
        paper_bgcolor="#0D1117", font=dict(color="#C9D1D9"),
        height=320, margin=dict(l=30, r=30, t=40, b=30),
        title=dict(text="Heat Score Component Radar", font=dict(color="#8B949E", size=11)),
    )
    st.plotly_chart(fig_radar, use_container_width=True)

    # NTL spatial weight explainer
    st.markdown("#### 🛰️ SPATIAL PERMIT WEIGHTING EXPLAINER")
    sw = row3.get("spatial_permit_weight") or 0
    ntl_v = row3.get("ntl_value") or row3.get("ntl_baseline") or 0
    permits_v = row3.get("building_permits_count") or 0
    st.markdown(
        f'<div class="kpi-panel" style="font-family:monospace;font-size:0.85rem;">'
        f'NTL Weight: <span style="color:#00C851;">{sw:.4f}</span><br>'
        f'Formula: <span style="color:#00BCD4;">Nbh Permits = Gov Total × (Nbh NTL / Σ Gov NTL)</span><br>'
        f'= Gov Total × ({ntl_v:.2f} / Σ Gov NTL) = <span style="color:#00C851;">{int(permits_v):,} permits</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # Signal interpretation
    st.markdown("#### 🔍 SIGNAL ANALYSIS")
    sigs3 = analytics.get_signal_interpretation(row3, is_neighborhood=True)
    for sig in sigs3:
        st.markdown(sig)


# ──────────────────────────────────────────────────────────────────────────────
# TAB 4 — CONTRAST
# ──────────────────────────────────────────────────────────────────────────────
with tab_contrast:
    st.markdown("#### ⚖️ NEIGHBORHOOD CONTRAST TOOL")
    st.caption("Compare two neighborhoods across all informality signals. Shadow Economy Gap = divergence in informal economic activity.")

    all_nbh_rows4 = load_all_nbh()
    if not all_nbh_rows4:
        st.info("No neighborhood data available.")
        st.stop()

    all_nbh_names4 = sorted(set(r["neighborhood_name"] for r in all_nbh_rows4))

    ca, cb = st.columns(2)
    with ca:
        nbh_a_name = st.selectbox("Neighborhood A", all_nbh_names4,
                                   index=0, key="contrast_a")
    with cb:
        default_b = min(1, len(all_nbh_names4) - 1)
        nbh_b_name = st.selectbox("Neighborhood B", all_nbh_names4,
                                   index=default_b, key="contrast_b")

    row_a = db.get_latest_data_by_neighborhood_name(nbh_a_name)
    row_b = db.get_latest_data_by_neighborhood_name(nbh_b_name)

    if not row_a or not row_b:
        st.warning("Could not load data for one or both neighborhoods.")
        st.stop()

    gap_result = analytics.shadow_economy_gap(row_a, row_b)
    sev        = gap_result["severity"]
    sev_cls    = {"HIGH": "sig-critical", "MODERATE": "sig-high", "LOW": "sig-low"}.get(sev, "sig-low")
    sev_icon   = {"HIGH": "🔴", "MODERATE": "🟡", "LOW": "🟢"}.get(sev, "")

    # Gap banner
    st.markdown(
        f'<div style="background:#161B22;border:2px solid #21262D;border-radius:10px;'
        f'padding:18px 24px;text-align:center;margin:12px 0;">'
        f'<div style="font-family:monospace;color:#8B949E;font-size:0.8rem;text-transform:uppercase;'
        f'letter-spacing:0.1em;">Shadow Economy Gap Score</div>'
        f'<div style="font-family:monospace;font-size:2.8rem;font-weight:700;color:#00C851;">'
        f'{gap_result["gap"]:.1f}</div>'
        f'<span class="sig-badge {sev_cls}">{sev_icon} {sev} DIVERGENCE</span>'
        f'<div style="color:#8B949E;font-size:0.82rem;margin-top:8px;">'
        f'More informal: <strong style="color:#FF9800;">{gap_result["more_informal"]}</strong></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # Side-by-side KPI comparison
    col_a, col_mid, col_b = st.columns([2, 1, 2])
    label_a, _ = analytics.classify_risk(row_a.get("heat_score", 0))
    label_b, _ = analytics.classify_risk(row_b.get("heat_score", 0))

    def delta_arrow(v_a, v_b):
        if v_a > v_b: return "↑", "#FF2A2A"
        if v_a < v_b: return "↓", "#00C851"
        return "=", "#8B949E"

    with col_a:
        cls_a = {"CRITICAL":"sig-critical","HIGH":"sig-high","MODERATE":"sig-moderate","LOW":"sig-low"}.get(label_a,"sig-low")
        st.markdown(
            f'<div style="text-align:center;font-family:monospace;font-size:1.1rem;'
            f'color:#00C851;font-weight:700;">{nbh_a_name}</div>'
            f'<div style="text-align:center;margin-bottom:10px;">'
            f'<span class="sig-badge {cls_a}">{label_a} · {row_a.get("heat_score",0):.0f}</span>'
            f'<span style="color:#8B949E;font-size:0.75rem;margin-left:8px;">'
            f'{row_a.get("neighborhood_type","").upper()}</span></div>',
            unsafe_allow_html=True,
        )
        st.markdown(kpi_html("NTL Radiance",    f'{row_a.get("ntl_value",0):.2f}',       "nW/cm²/sr"), unsafe_allow_html=True)
        st.markdown(kpi_html("Permits",         f'{int(row_a.get("building_permits_count",0)):,}'), unsafe_allow_html=True)
        st.markdown(kpi_html("Banking",         f'{int(row_a.get("bank_transactions_count",0)):,}'), unsafe_allow_html=True)
        st.markdown(kpi_html("Gold Listings",   f'{int(row_a.get("gold_listings_count",0))}'), unsafe_allow_html=True)
        st.markdown(kpi_html("Cash-Only",       f'{int(row_a.get("cash_only_count",0))}'), unsafe_allow_html=True)
        st.markdown(kpi_html("Barter",          f'{int(row_a.get("barter_count",0))}'), unsafe_allow_html=True)

    with col_mid:
        st.markdown("<br><br>", unsafe_allow_html=True)
        kpis = [
            ("ntl_value", row_a, row_b),
            ("building_permits_count", row_a, row_b),
            ("bank_transactions_count", row_a, row_b),
            ("gold_listings_count", row_a, row_b),
            ("cash_only_count", row_a, row_b),
            ("barter_count", row_a, row_b),
        ]
        for key, ra, rb in kpis:
            arr, col = delta_arrow(ra.get(key, 0), rb.get(key, 0))
            st.markdown(
                f'<div style="text-align:center;font-size:1.4rem;color:{col};'
                f'margin:14px 0;font-weight:700;">{arr}</div>',
                unsafe_allow_html=True,
            )

    with col_b:
        cls_b = {"CRITICAL":"sig-critical","HIGH":"sig-high","MODERATE":"sig-moderate","LOW":"sig-low"}.get(label_b,"sig-low")
        st.markdown(
            f'<div style="text-align:center;font-family:monospace;font-size:1.1rem;'
            f'color:#00C851;font-weight:700;">{nbh_b_name}</div>'
            f'<div style="text-align:center;margin-bottom:10px;">'
            f'<span class="sig-badge {cls_b}">{label_b} · {row_b.get("heat_score",0):.0f}</span>'
            f'<span style="color:#8B949E;font-size:0.75rem;margin-left:8px;">'
            f'{row_b.get("neighborhood_type","").upper()}</span></div>',
            unsafe_allow_html=True,
        )
        st.markdown(kpi_html("NTL Radiance",    f'{row_b.get("ntl_value",0):.2f}',       "nW/cm²/sr"), unsafe_allow_html=True)
        st.markdown(kpi_html("Permits",         f'{int(row_b.get("building_permits_count",0)):,}'), unsafe_allow_html=True)
        st.markdown(kpi_html("Banking",         f'{int(row_b.get("bank_transactions_count",0)):,}'), unsafe_allow_html=True)
        st.markdown(kpi_html("Gold Listings",   f'{int(row_b.get("gold_listings_count",0))}'), unsafe_allow_html=True)
        st.markdown(kpi_html("Cash-Only",       f'{int(row_b.get("cash_only_count",0))}'), unsafe_allow_html=True)
        st.markdown(kpi_html("Barter",          f'{int(row_b.get("barter_count",0))}'), unsafe_allow_html=True)

    # Stacked radar
    cats_r = ["NTL", "Urgency", "Permits", "Gold", "Cash-Only"]
    def _get_comp(row):
        hs = row.get("heat_score", 50)
        return [
            min(row.get("ntl_value", 5) / 20 * 100, 100),
            min(row.get("listing_urgency_count", 50) / 300 * 100, 100),
            min(row.get("building_permits_count", 100) / 700 * 100, 100),
            min(row.get("gold_listings_count", 20) / 80 * 100, 100),
            min(row.get("cash_only_count", 20) / 100 * 100, 100),
        ]

    vals_a = _get_comp(row_a)
    vals_b = _get_comp(row_b)

    fig_r2 = go.Figure()
    fig_r2.add_trace(go.Scatterpolar(
        r=vals_a + [vals_a[0]], theta=cats_r + [cats_r[0]],
        fill="toself", fillcolor="rgba(0,200,81,0.12)",
        line=dict(color="#00C851", width=2), name=nbh_a_name,
    ))
    fig_r2.add_trace(go.Scatterpolar(
        r=vals_b + [vals_b[0]], theta=cats_r + [cats_r[0]],
        fill="toself", fillcolor="rgba(0,188,212,0.12)",
        line=dict(color="#00BCD4", width=2), name=nbh_b_name,
    ))
    fig_r2.update_layout(
        polar=dict(
            bgcolor="#161B22",
            radialaxis=dict(range=[0,100], tickfont=dict(color="#8B949E"), gridcolor="#21262D"),
            angularaxis=dict(tickfont=dict(color="#C9D1D9"), gridcolor="#21262D"),
        ),
        paper_bgcolor="#0D1117", font=dict(color="#C9D1D9"),
        height=360, margin=dict(l=30, r=30, t=50, b=30),
        legend=dict(bgcolor="#161B22", bordercolor="#21262D", font=dict(color="#C9D1D9")),
        title=dict(text="Signal Radar Comparison", font=dict(color="#8B949E", size=11)),
    )
    st.plotly_chart(fig_r2, use_container_width=True)

    # Signal bar comparison
    bar_keys = ["ntl_value", "listing_urgency_count", "building_permits_count",
                "gold_listings_count", "cash_only_count", "barter_count"]
    bar_labels = ["NTL", "Urgency", "Permits", "Gold", "Cash-Only", "Barter"]
    vals_bar_a = [float(row_a.get(k, 0) or 0) for k in bar_keys]
    vals_bar_b = [float(row_b.get(k, 0) or 0) for k in bar_keys]

    fig_bar2 = go.Figure()
    fig_bar2.add_trace(go.Bar(name=nbh_a_name, x=bar_labels, y=vals_bar_a,
                              marker_color="#00C851", opacity=0.85))
    fig_bar2.add_trace(go.Bar(name=nbh_b_name, x=bar_labels, y=vals_bar_b,
                              marker_color="#00BCD4", opacity=0.85))
    plotly_dark_layout(fig_bar2, 300)
    fig_bar2.update_layout(barmode="group",
                            title=dict(text="Signal-by-Signal Comparison", font=dict(color="#8B949E",size=11)),
                            legend=dict(bgcolor="#161B22", bordercolor="#21262D"))
    st.plotly_chart(fig_bar2, use_container_width=True)

    # Signal analysis side by side
    sa_a, sa_b = st.columns(2)
    with sa_a:
        st.markdown(f"**{nbh_a_name} — Signal Analysis**")
        for sig in analytics.get_signal_interpretation(row_a, is_neighborhood=True):
            st.markdown(sig)
    with sa_b:
        st.markdown(f"**{nbh_b_name} — Signal Analysis**")
        for sig in analytics.get_signal_interpretation(row_b, is_neighborhood=True):
            st.markdown(sig)


# ──────────────────────────────────────────────────────────────────────────────
# TAB 5 — DATA SOURCES
# ──────────────────────────────────────────────────────────────────────────────
with tab_sources:
    st.markdown("#### 📡 DATA SOURCES & METHODOLOGY")

    ntl_status = verify_credentials()

    s1, s2 = st.columns(2)

    with s1:
        status_col = "#00C851" if ntl_status["status"] == "ok" else "#FF9800"
        status_txt = ntl_status.get("message", "Unknown")
        st.markdown(
            f'<div class="kpi-panel">'
            f'<div class="kpi-title">🛰️ NASA VIIRS Night-Time Light</div>'
            f'<div style="color:{status_col};font-family:monospace;font-size:0.9rem;">'
            f'{status_txt}</div>'
            f'<div class="kpi-sub">Dataset: VNP46A2 Monthly Composite · User: {ntl_status.get("user", "shahrouri77")}<br>'
            f'Method: NASA CMR API → calibrated 2026 baselines + trend factors<br>'
            f'Status: <span style="color:{status_col};">{"CONNECTED" if ntl_status["status"]=="ok" else "BASELINE MODE"}</span></div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        st.markdown(
            f'<div class="kpi-panel">'
            f'<div class="kpi-title">📋 DoS Building Permits</div>'
            f'<div class="kpi-value" style="font-size:1rem;">5,040 /month</div>'
            f'<div class="kpi-sub">Source: Jordan Department of Statistics<br>'
            f'Confirmed: +26% spike Jan-Feb 2026<br>'
            f'Method: DoS API → PDF extraction → calibrated 2026 gov-level estimates<br>'
            f'National coverage: Amman 38%, Zarqa 14%, Irbid 11%, Balqa 8%</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        st.markdown(
            f'<div class="kpi-panel">'
            f'<div class="kpi-title">🏦 Banking Activity (JoPACC Proxy)</div>'
            f'<div class="kpi-value" style="font-size:1rem;">11.83M tx/mo</div>'
            f'<div class="kpi-sub">Source: JoPACC January 2026 report<br>'
            f'2.85M mobile wallet users nationally<br>'
            f'Method: Downscaled by pop. share × digital literacy weight<br>'
            f'+ Arab Bank / Housing Bank / JIB / Etihad branch density (ATM count proxy)</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    with s2:
        st.markdown(
            f'<div class="kpi-panel">'
            f'<div class="kpi-title">🛒 OpenSooq Marketplace Signals</div>'
            f'<div class="kpi-value" style="font-size:1rem;">5 Category Families</div>'
            f'<div class="kpi-sub">'
            f'1. Hybrid Cars (Prius/Avante/Niro) — Middle-class thermometer<br>'
            f'2. Gold & Watches (21K, Rolex, Cartier) — Savings proxy<br>'
            f'3. Commercial Vehicles (Bongo, Porter) — Production proxy<br>'
            f'4. Livestock — Eid/cross-border proxy<br>'
            f'5. Power Tools — Informal construction proxy<br><br>'
            f'<strong style="color:#00C851;">Keyword Stress Matrix:</strong><br>'
            f'مستعجل (5pt) · بداعي السفر (6pt) · حرق أسعار (7pt) · للجادين فقط (4pt)<br>'
            f'<strong style="color:#FF9800;">Keyword Shadow Matrix:</strong><br>'
            f'بدل (10pt) · كاش فقط (7pt) · خلو (6pt) · تكملة أقساط (8pt)<br>'
            f'<strong style="color:#00BCD4;">Seasonal:</strong> تأجيل القروض · الأضحية'
            f'</div></div>',
            unsafe_allow_html=True,
        )

        st.markdown(
            f'<div class="kpi-panel">'
            f'<div class="kpi-title">📊 DoS Macroeconomic Indicators</div>'
            f'<div class="kpi-sub">'
            f'GDP Growth: 2.6% (Q1 2026)<br>'
            f'CPI: 108.4 (Apr 2026)<br>'
            f'Gold: 96.2 JOD/gram (May 2026)<br>'
            f'Trade Balance: -624M JOD (Mar 2026)<br>'
            f'Source: jdp.dos.gov.jo (JS-rendered, falls back to calibrated baselines)'
            f'</div></div>',
            unsafe_allow_html=True,
        )

        st.markdown(
            f'<div class="kpi-panel">'
            f'<div class="kpi-title">⚠️ Data Transparency</div>'
            f'<div class="kpi-sub">'
            f'<strong style="color:#FF2A2A;">REAL data:</strong> '
            f'NASA NTL (credentials verified), OpenSooq live scraping (when enabled), '
            f'DoS national permit totals, JoPACC wallet totals, Gold price<br><br>'
            f'<strong style="color:#FF9800;">CALIBRATED estimates:</strong> '
            f'Per-governorate permit breakdown (from DoS 2024 distribution ratios), '
            f'Bank transaction estimates (JoPACC downscaling model), '
            f'NTL neighborhood baselines (from VIIRS pixel analysis)<br><br>'
            f'<strong style="color:#00C851;">MODELLED:</strong> '
            f'All neighborhood-level signals when OpenSooq live mode is OFF '
            f'(default — rate-limited). Set use_live=True in harvester to enable.'
            f'</div></div>',
            unsafe_allow_html=True,
        )

    # DoS indicators table
    st.divider()
    st.markdown("#### 📈 LATEST DoS INDICATORS")
    dos_inds = db.get_latest_dos_indicators()
    if dos_inds:
        dos_df = pd.DataFrame(dos_inds)[["indicator_name", "indicator_value", "period"]]
        dos_df.columns = ["Indicator", "Value", "Period"]
        st.dataframe(dos_df, use_container_width=True, hide_index=True)

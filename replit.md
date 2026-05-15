# Jordan National Economic Nowcaster

A BI application to monitor the formal vs. informal economy across all 12 governorates of Jordan and their neighborhoods, using satellite NTL radiance, OpenSooq marketplace pressure, spatial permit weighting, and official DoS statistics.

## Run & Operate

- `cd artifacts/jordan-nowcaster && streamlit run app.py` — run the Streamlit dashboard (port 5000)
- `python artifacts/jordan-nowcaster/seed_data.py` — re-seed the database (safe to re-run when empty)
- `python artifacts/jordan-nowcaster/harvester_marketplace.py` — run the OpenSooq scraper manually
- Required env: `DATABASE_URL` — Postgres connection string (auto-set by Replit)

## Stack

- Python 3.11
- Streamlit 1.45 — dashboard UI
- PostgreSQL + psycopg2 — data persistence
- Plotly 5.24 — interactive charts and maps (scatter_map, not scatter_mapbox)
- BeautifulSoup4 + requests — OpenSooq nested scraper

## Where things live

- `artifacts/jordan-nowcaster/app.py` — main Streamlit dashboard (4-view architecture)
- `artifacts/jordan-nowcaster/analytics.py` — Heat Score, spatial weighting, hyper-local stress, shadow economy gap
- `artifacts/jordan-nowcaster/geography.py` — 12 governorates × 45 neighborhoods with coords, types, NTL baselines
- `artifacts/jordan-nowcaster/harvester_marketplace.py` — nested scraper: gov → neighborhood loop
- `artifacts/jordan-nowcaster/dos_monitor.py` — DoS jdp.dos.gov.jo macroeconomic indicator fetcher
- `artifacts/jordan-nowcaster/db.py` — database helpers (gov-level + neighborhood-level queries)
- `artifacts/jordan-nowcaster/seed_data.py` — seeds 12-week history at both governorate and neighborhood levels

## Database tables

- `governorates` — 12 governorates with coords
- `geographic_hierarchy` — 45 neighborhoods (gov → district mapping) with type + NTL baseline
- `jordan_national_data` — all data points (governorate-level: neighborhood_id IS NULL; neighborhood-level: neighborhood_id IS NOT NULL)
- `scraper_runs` — harvest audit log
- `dos_indicators` — DoS macroeconomic snapshots
- `harvest_schedule` — weekly tracking (last_run_at, next_run_at, status)

## Dashboard views

1. **National** — governorate heat map, ranking bar, shadow economy scatter, 3×permit/gold/cash signal charts, DoS macro dashboard
2. **Governorate** — zoomable neighborhood heatmap (auto-zoom to bounding box), NTL-weighted permit distribution chart, informality signals matrix
3. **Neighborhood** — deep-dive with 12-week trends, NTL spatial weighting explainer, radar component breakdown, hyper-local stress flag
4. **Contrast** — side-by-side two-neighborhood comparison, Shadow Economy Gap score, stacked radar, signal-by-signal bar chart

## Analytics

- **Heat Score** (0–100): NTL 20% + Urgency 20% + Permit/Bank ratio 25% + Gold 15% + Cash-only 20%
- **Shadow Economy flag**: permits > 1.26× national avg AND bank_tx < 75% of avg
- **Informal Construction flag**: NTL elevated (+15%) AND bank_tx depressed
- **Hyper-Local Stress flag**: neighborhood urgency > 1.5× parent governorate average
- **Spatial permit weighting**: `Nbh Permits = Gov Total × (Nbh NTL / Σ Gov NTL)`
- **Shadow Economy Gap**: informality index difference between two neighborhoods for contrast view

## 2026 Signals

- +26% building permit spike (DoS Jan-Feb 2026)
- Gold at 96.2 JOD/gram (May 2026)
- Armed Forces / Public Security loan postponement → cash-only surge

## Neighborhood typology

| Type       | Urgency | Cash | Barter | Car price | Bank activity |
|------------|---------|------|--------|-----------|---------------|
| wealthy    | Low     | Low  | Low    | High      | High          |
| commercial | Med     | Med  | Low    | Med-high  | High          |
| industrial | High    | High | Med    | Low       | Med           |
| informal   | V.high  | V.high | High | Low      | Low           |
| refugee    | High    | V.high | V.high | Low     | V.low         |
| border     | High    | High | High   | Med       | Low           |
| rural      | Low     | Med  | Med    | Low       | Low           |
| tourism    | Med     | Med  | Low    | High      | Med           |

## Gotchas

- Streamlit config is in `.streamlit/config.toml` — do not change server.port (5000).
- `seed_data.py` only seeds when `jordan_national_data` is empty.
- Live scraping from OpenSooq is rate-limited — `use_live=False` is the default.
- DoS portal at jdp.dos.gov.jo is JS-rendered; direct scraping falls back to 2026 simulated baselines automatically.
- Weekly tracking: `harvest_schedule` table tracks last/next run. The sidebar shows staleness warnings.
- Use `px.scatter_map` (not `scatter_mapbox`) with `map_style=` (not `mapbox_style=`) — Plotly 5.22+ deprecation.

## User preferences

_Populate as you build — explicit user instructions worth remembering across sessions._

# Jordan National Economic Nowcaster

A BI application to monitor the formal vs. informal economy across all 12 governorates of Jordan, using satellite NTL radiance, OpenSooq marketplace pressure, and official DoS statistics.

## Run & Operate

- `cd artifacts/jordan-nowcaster && streamlit run app.py` — run the Streamlit dashboard (port 5000)
- `python artifacts/jordan-nowcaster/seed_data.py` — re-seed the database with 2026 baseline data
- `python artifacts/jordan-nowcaster/harvester_marketplace.py` — run the OpenSooq scraper manually
- Required env: `DATABASE_URL` — Postgres connection string (auto-set by Replit)

## Stack

- Python 3.11
- Streamlit 1.45 — dashboard UI
- PostgreSQL + psycopg2 — data persistence
- Plotly — interactive charts and maps
- BeautifulSoup4 + requests — OpenSooq scraper

## Where things live

- `artifacts/jordan-nowcaster/app.py` — main Streamlit dashboard (source of truth for UI)
- `artifacts/jordan-nowcaster/analytics.py` — Heat Score engine & shadow economy detection logic
- `artifacts/jordan-nowcaster/harvester_marketplace.py` — OpenSooq scraper for 12 governorates
- `artifacts/jordan-nowcaster/db.py` — database helpers
- `artifacts/jordan-nowcaster/seed_data.py` — seeds 12-week historical baseline data
- Database tables: `governorates`, `jordan_national_data`, `scraper_runs`

## Architecture decisions

- Heat Score is a weighted composite (NTL 20%, Urgency 20%, Permit/Bank ratio 25%, Gold 15%, Cash-only 20%) normalised against 2026 national DoS baselines.
- Shadow Economy flag triggers when permits exceed the 26% national spike AND bank transactions are below 75% of national average — the core Mafraq signal.
- Informal Construction flag triggers when NTL is elevated (+15% above baseline) AND bank activity is depressed (no mortgage records).
- Scraper has a live mode (real OpenSooq HTTP requests) and a simulation fallback with deterministic, governorate-calibrated data — simulation is the default to avoid rate-limiting.
- Historical data covers 12 weekly snapshots seeded at startup, with progressive trend curves for the permit spike, gold surge, and cash liquidity events.

## Product

- National Overview: heat map, bar ranking, scatter (permits vs bank TX), signal matrix for all 12 governorates.
- Governorate Deep-Dive: selectable via sidebar — shows KPIs, risk banner, 12-week trend charts, Heat Score component radar, and vs. national-average metrics.
- Live 2026 signals integrated: 26% permit spike (DoS Jan-Feb 2026), gold at 96.2 JOD/gram, Armed Forces loan postponement cash surge.

## User preferences

_Populate as you build — explicit user instructions worth remembering across sessions._

## Gotchas

- Streamlit config is in `artifacts/jordan-nowcaster/.streamlit/config.toml` — do not change server.port (5000).
- `seed_data.py` checks for existing rows before seeding; safe to run multiple times.
- Live scraping from OpenSooq is rate-limited — use `use_live=False` (default) in development.
- `pnpm-workspace` Node/TypeScript tooling is separate from the Python Streamlit app.

## Pointers

- See the `pnpm-workspace` skill for workspace structure, TypeScript setup, and package details

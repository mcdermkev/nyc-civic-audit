# Per-Borough Reporter Building Tables

This directory contains five human-readable CSVs—one per New York City borough—exported directly from the frozen v3 citywide holdout outputs and frozen Bronx discovery outputs (`src/export_reporter_csvs.py`, zero analysis recomputation).

## Files

- `manhattan_buildings.csv` — 5,569 buildings (5,463 LL84 filers + 106 pre-1940 truly-delinquent non-filers)
- `brooklyn_buildings.csv` — 3,927 buildings (3,845 LL84 filers + 82 pre-1940 truly-delinquent non-filers)
- `queens_buildings.csv` — 2,121 buildings (2,086 LL84 filers + 35 pre-1940 truly-delinquent non-filers)
- `bronx_buildings.csv` — 3,438 buildings (3,324 LL84 filers + 114 pre-1940 truly-delinquent non-filers; discovery borough)
- `staten_island_buildings.csv` — 71 buildings (71 LL84 filers + 0 pre-1940 truly-delinquent non-filers)

> **Staten Island underpowered status:** Staten Island (`71` included buildings, `11` pre-1940 filers, `2` identifying owner portfolios, `0` pre-1940 truly-delinquent non-filers) falls below the pre-registered power cutoffs (`< 50` pre-1940 filers or `< 15` identifying owner portfolios) and was excluded from hypothesis falsification counts. Its buildings are reported here in full rather than hidden.

## Row Universe & Sort Order

- **One row per building** (unique 7-digit NYC Building Identification Number, `bin`), combining:
  1. **All** included single-building multifamily CY2024 Local Law 84 filers across all construction eras (`delinquent_non_filer = false`; filterable to pre-1940 peers via `year_built`), and
  2. Verified `truly_delinquent` **pre-1940** single-building multifamily buildings on the DOB 2026 Covered Buildings List that did not file CY2024 LL84 (`delinquent_non_filer = true`, after excluding alias filings, active vacates/demolitions, and exempt/disputed properties).
- **Sort order:** Highest hazard first (`class_c_per_unit` descending, tie-broken by `open_class_c_count` descending, then `bin` ascending).

## Columns

| Column | Description |
|---|---|
| `street_address` | Street address from NYC PLUTO (`address_1` fallback if blank). |
| `bbl` | 10-digit Borough-Block-Lot identifier. |
| `bin` | 7-digit NYC Building Identification Number. |
| `registered_owner` | Latest HPD registration `CorporateOwner`/`IndividualOwner` (or `HeadOfficer` if absent); falls back to PLUTO `ownername` when HPD registration is missing. |
| `managing_agent` | Latest HPD registration `Agent` (or `SiteManager` if absent); blank if unregistered or unlisted. |
| `year_built` | PLUTO construction year (blank when PLUTO records `0` / unknown). |
| `delinquent_non_filer` | `true` marks the verified pre-1940 truly-delinquent DOB CBL LL84 non-filer cohort; `false` covers all included CY2024 LL84 filers across all eras (filterable via `year_built`). |
| `open_class_c_count` | Count of open HPD Class C (immediately hazardous) violations. |
| `class_c_per_unit` | Open Class C violations per residential unit, formatted to 4 decimal places. |

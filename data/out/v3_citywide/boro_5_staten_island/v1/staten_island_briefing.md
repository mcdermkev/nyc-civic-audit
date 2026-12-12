# Bronx Pilot Briefing Pack — NYC Energy-Waste vs. Housing-Hazard Audit (CY2024)

- **Generated UTC:** `2026-12-12T20:43:43Z`
- **LL84 Calendar Year:** **CY2024** (Socrata `5zyy-y8am`)
- **HPD Violations Source:** Socrata `wvxf-dwi5` (`boroid = 2`, BIN-level aggregation only)
- **PLUTO Source:** Socrata `64uk-42ks` (`borough = 'BX'`, `numbldgs = 1` lock)
- **Scope & Causality Guardrail:** This is a deterministic **association audit**, not a causal estimate. Owner/operator quality is a known confounder not fully controllable in public administrative data.

## 1. Sample Reconciliation (Fail-Closed)

- Raw Bronx LL84 Multifamily rows (CY2024): **369**
- Included single-building BINs (`bronx_bin_audit.parquet`): **71**
- Campus / multi-BIN / multi-building-lot rows (`bronx_campus_ledger.parquet`): **286**

| Exclusion / Inclusion Reason | Row Count |
|---|---:|
| `campus_parent_or_child` | 270 |
| `included` | 71 |
| `multi_bin_string` | 12 |
| `duplicate_bin_in_ll84` | 8 |
| `pluto_multi_building_lot` | 4 |
| `missing_site_eui` | 2 |
| `zero_or_missing_units` | 2 |

## 2. Primary Hypothesis Test: Top-Decile Site EUI (>= P90) vs. IQR Peers (P25–P75)

Outcome: **Open Class C violations per residential unit** (two-sided Mann-Whitney U and 10,000-draw permutation test, seed=42).

| Cohort (`borough × era`) | N Top / N IQR | Top Median (IQR) | Peer Median (IQR) | Top Mean / Unit | Peer Mean / Unit | Rate Ratio (Mean) | Mann-Whitney p | Perm p (10k) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `all_eras` | 8 / 35 | 0.3745 (0.3293) | 0.0152 (0.0684) | 0.3310 | 0.0632 | 5.24x | 0.003849 | 0.0002 |
| `pre-1940` | 2 / 5 | 0.2964 (0.2751) | 0.1176 (0.1578) | 0.2964 | 0.5179 | 0.57x | 1 | 0.8603 |
| `1940-1979` | 3 / 15 | 0.4038 (0.2088) | 0.0357 (0.0581) | 0.4145 | 0.0714 | 5.81x | 0.01267 | 0.002 |
| `1980+` | 3 / 14 | 0.0952 (0.1844) | 0.0000 (0.0427) | 0.1547 | 0.0261 | 5.93x | 0.1947 | 0.0408 |

## 3. 25% Pivot Threshold & Data-Quality Audit

- Apparent top-decile threshold in raw Bronx MF (`site_eui > 0`): **159.62 kBtu/ft²** (N = 22)
- Campus / multi-BIN / multi-building-lot rows in apparent top decile: **22**
- Implausible Site EUI (`> 1000 kBtu/ft²`) in apparent top decile: **6**
- Strict defect share (campus/multi + `> 1000` EUI): **100.0%** (threshold: **25%**)
- Pivot condition triggered: **YES**

## 4. Record-Level Anomaly & Top-Overlap Citations

### Top Included Single-Building BINs by Open Class C / Unit (Top-Decile EUI)

| BIN | BBL | Address | Era | Units | Site EUI | Open Class C (Active / No-Access) | Class C / Unit |
|---|---|---|---:|---:|---:|---:|---:|
| `5000077` | `5000080019` | 299 ST MARKS PLACE | 1940-1979 | 70 | 141.5 | 44.0 (36.0 / 8.0) | 0.629 |
| `5000134` | `5000150001` | 141 ST MARKS PLACE | pre-1940 | 42 | 126.8 | 24.0 (24.0 / 0.0) | 0.571 |
| `5001505` | `5000640003` | 155 PROSPECT AVENUE | pre-1940 | 30 | 105.1 | 14.0 (1.0 / 13.0) | 0.467 |
| `5026363` | `5011360237` | 40 WILLOW ROAD WEST | 1940-1979 | 52 | 122.7 | 21.0 (2.0 / 19.0) | 0.404 |
| `5043212` | `5028670266` | 220 OSGOOD AVENUE | 1940-1979 | 84 | 103.2 | 29.0 (29.0 / 0.0) | 0.345 |
| `5000096` | `5000110020` | 60 HAMILTON AVENUE | 1940-1979 | 109 | 124.6 | 23.0 (23.0 / 0.0) | 0.211 |
| `5006886` | `5002517501` | 200 HART BOULEVARD | pre-1940 | 47 | 134.4 | 1.0 (1.0 / 0.0) | 0.021 |
| `5000091` | `5000100019` | 36 HAMILTON AVENUE | 1940-1979 | 120 | 104.9 | 0.0 (0.0 / 0.0) | 0.000 |

### Largest Campus / Multi-BIN Rows Quarantined to `bronx_campus_ledger.parquet`

| LL84 Property ID | Parent ID | Exclusion Reason | Raw BINs | PLUTO `numbldgs` | Site EUI |
|---|---|---|---|---:|---:|
| `33594144` | `60603493` | `campus_parent_or_child` | `5164280` | 52 | 7782928.0 |
| `33594146` | `60603493` | `campus_parent_or_child` | `5112688` | 52 | 7385251.0 |
| `33594148` | `60603493` | `campus_parent_or_child` | `5109139` | 52 | 7110620.0 |
| `33594028` | `60603493` | `campus_parent_or_child` | `5112687` | 52 | 6691124.0 |
| `33626260` | `15923269` | `campus_parent_or_child` | `5158948` | 45 | 1135.3 |
| `6621656` | `11533308` | `campus_parent_or_child` | `5109690` | 46 | 1048.2 |
| `2630976` | `15923269` | `campus_parent_or_child` | `5117034` | 45 | 913.3 |
| `2630977` | `15923269` | `campus_parent_or_child` | `5117035` | 45 | 808.9 |

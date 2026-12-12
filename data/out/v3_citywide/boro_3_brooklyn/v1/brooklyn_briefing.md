# Bronx Pilot Briefing Pack — NYC Energy-Waste vs. Housing-Hazard Audit (CY2024)

- **Generated UTC:** `2026-12-12T20:17:40Z`
- **LL84 Calendar Year:** **CY2024** (Socrata `5zyy-y8am`)
- **HPD Violations Source:** Socrata `wvxf-dwi5` (`boroid = 2`, BIN-level aggregation only)
- **PLUTO Source:** Socrata `64uk-42ks` (`borough = 'BX'`, `numbldgs = 1` lock)
- **Scope & Causality Guardrail:** This is a deterministic **association audit**, not a causal estimate. Owner/operator quality is a known confounder not fully controllable in public administrative data.

## 1. Sample Reconciliation (Fail-Closed)

- Raw Bronx LL84 Multifamily rows (CY2024): **6,437**
- Included single-building BINs (`bronx_bin_audit.parquet`): **3,845**
- Campus / multi-BIN / multi-building-lot rows (`bronx_campus_ledger.parquet`): **2,002**

| Exclusion / Inclusion Reason | Row Count |
|---|---:|
| `included` | 3,845 |
| `campus_parent_or_child` | 1,697 |
| `duplicate_bin_in_ll84` | 338 |
| `multi_bin_string` | 185 |
| `missing_site_eui` | 161 |
| `pluto_multi_building_lot` | 120 |
| `missing_pluto_match` | 46 |
| `zero_or_missing_units` | 42 |
| `implausible_site_eui_le0_or_gt1000` | 3 |

## 2. Primary Hypothesis Test: Top-Decile Site EUI (>= P90) vs. IQR Peers (P25–P75)

Outcome: **Open Class C violations per residential unit** (two-sided Mann-Whitney U and 10,000-draw permutation test, seed=42).

| Cohort (`borough × era`) | N Top / N IQR | Top Median (IQR) | Peer Median (IQR) | Top Mean / Unit | Peer Mean / Unit | Rate Ratio (Mean) | Mann-Whitney p | Perm p (10k) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `all_eras` | 386 / 1927 | 0.2372 (0.4424) | 0.0667 (0.2244) | 0.3961 | 0.1797 | 2.20x | 3.215e-28 | 9.999e-05 |
| `pre-1940` | 213 / 1056 | 0.2857 (0.4771) | 0.1471 (0.3278) | 0.4323 | 0.2727 | 1.59x | 7.638e-09 | 9.999e-05 |
| `1940-1979` | 65 / 321 | 0.1458 (0.2119) | 0.0700 (0.1914) | 0.2069 | 0.1411 | 1.47x | 0.007089 | 0.0108 |
| `1980+` | 110 / 548 | 0.0046 (0.0685) | 0.0000 (0.0257) | 0.0568 | 0.0414 | 1.37x | 0.0001833 | 0.3767 |

## 3. 25% Pivot Threshold & Data-Quality Audit

- Apparent top-decile threshold in raw Bronx MF (`site_eui > 0`): **106.30 kBtu/ft²** (N = 552)
- Campus / multi-BIN / multi-building-lot rows in apparent top decile: **212**
- Implausible Site EUI (`> 1000 kBtu/ft²`) in apparent top decile: **26**
- Strict defect share (campus/multi + `> 1000` EUI): **38.6%** (threshold: **25%**)
- Pivot condition triggered: **YES**

## 4. Record-Level Anomaly & Top-Overlap Citations

### Top Included Single-Building BINs by Open Class C / Unit (Top-Decile EUI)

| BIN | BBL | Address | Era | Units | Site EUI | Open Class C (Active / No-Access) | Class C / Unit |
|---|---|---|---:|---:|---:|---:|---:|
| `3179459` | `3067030073` | 1362 OCEAN AVENUE | pre-1940 | 48 | 104.2 | 208.0 (128.0 / 80.0) | 4.333 |
| `3012492` | `3007690047` | 861 48 STREET | pre-1940 | 32 | 107.6 | 118.0 (75.0 / 43.0) | 3.688 |
| `3119766` | `3051900075` | 2505 BEDFORD AVENUE | pre-1940 | 48 | 119.1 | 163.0 (156.0 / 7.0) | 3.396 |
| `3036857` | `3013790013` | 1460 STERLING PLACE | pre-1940 | 35 | 103.4 | 111.0 (58.0 / 53.0) | 3.171 |
| `3037805` | `3014030048` | 318 ROCHESTER AVENUE | pre-1940 | 34 | 103.2 | 88.0 (70.0 / 18.0) | 2.588 |
| `3116155` | `3050630009` | 55 EAST 21 STREET | pre-1940 | 60 | 117.6 | 151.0 (43.0 / 108.0) | 2.517 |
| `3035257` | `3013280016` | 150 LEFFERTS AVENUE | pre-1940 | 53 | 162.2 | 124.0 (60.0 / 64.0) | 2.340 |
| `3196508` | `3072630124` | 2822 BRIGHTON 8 STREET | pre-1940 | 38 | 142.1 | 87.0 (86.0 / 1.0) | 2.289 |
| `3106506` | `3047910051` | 361 MAPLE STREET | pre-1940 | 36 | 113.2 | 81.0 (61.0 / 20.0) | 2.250 |
| `3127878` | `3054220019` | 84 LAWRENCE AVENUE | pre-1940 | 35 | 121.1 | 75.0 (23.0 / 52.0) | 2.143 |

### Largest Campus / Multi-BIN Rows Quarantined to `bronx_campus_ledger.parquet`

| LL84 Property ID | Parent ID | Exclusion Reason | Raw BINs | PLUTO `numbldgs` | Site EUI |
|---|---|---|---|---:|---:|
| `33177270` | `26533142` | `campus_parent_or_child` | `3393923` | 1 | 2779802.0 |
| `6769334` | `3129370` | `campus_parent_or_child` | `3344007` | 76 | 2461281.0 |
| `33731777` | `2800545` | `campus_parent_or_child` | `3326019` | 21 | 2423211.0 |
| `6768838` | `2677895` | `campus_parent_or_child` | `3322039` | 6 | 2107024.0 |
| `6768920` | `12874864` | `campus_parent_or_child` | `3328882` | 32 | 1849109.0 |
| `6769559` | `3129370` | `campus_parent_or_child` | `3343978` | 76 | 1845519.0 |
| `6769572` | `3129370` | `campus_parent_or_child` | `3343991` | 76 | 1803873.0 |
| `6769350` | `3129370` | `campus_parent_or_child` | `3344021` | 76 | 1668125.0 |

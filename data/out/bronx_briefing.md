# Bronx Pilot Briefing Pack — NYC Energy-Waste vs. Housing-Hazard Audit (CY2024)

- **Generated UTC:** `2026-12-11T21:27:34Z`
- **LL84 Calendar Year:** **CY2024** (Socrata `5zyy-y8am`)
- **HPD Violations Source:** Socrata `wvxf-dwi5` (`boroid = 2`, BIN-level aggregation only)
- **PLUTO Source:** Socrata `64uk-42ks` (`borough = 'BX'`, `numbldgs = 1` lock)
- **Scope & Causality Guardrail:** This is a deterministic **association audit**, not a causal estimate. Owner/operator quality is a known confounder not fully controllable in public administrative data.

## 1. Sample Reconciliation (Fail-Closed)

- Raw Bronx LL84 Multifamily rows (CY2024): **4,899**
- Included single-building BINs (`bronx_bin_audit.parquet`): **3,324**
- Campus / multi-BIN / multi-building-lot rows (`bronx_campus_ledger.parquet`): **1,157**

| Exclusion / Inclusion Reason | Row Count |
|---|---:|
| `included` | 3,324 |
| `campus_parent_or_child` | 995 |
| `duplicate_bin_in_ll84` | 227 |
| `missing_site_eui` | 134 |
| `multi_bin_string` | 116 |
| `pluto_multi_building_lot` | 46 |
| `missing_pluto_match` | 38 |
| `zero_or_missing_units` | 12 |
| `implausible_site_eui_le0_or_gt1000` | 7 |

## 2. Primary Hypothesis Test: Top-Decile Site EUI (>= P90) vs. IQR Peers (P25–P75)

Outcome: **Open Class C violations per residential unit** (two-sided Mann-Whitney U and 10,000-draw permutation test, seed=42).

| Cohort (`borough × era`) | N Top / N IQR | Top Median (IQR) | Peer Median (IQR) | Top Mean / Unit | Peer Mean / Unit | Rate Ratio (Mean) | Mann-Whitney p | Perm p (10k) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `all_eras` | 333 / 1665 | 0.3548 (0.6179) | 0.1842 (0.3645) | 0.5632 | 0.3354 | 1.68x | 8.892e-13 | 9.999e-05 |
| `pre-1940` | 228 / 1143 | 0.4089 (0.6094) | 0.2500 (0.4253) | 0.6061 | 0.4047 | 1.50x | 4.316e-06 | 9.999e-05 |
| `1940-1979` | 49 / 242 | 0.2124 (0.3994) | 0.0896 (0.2300) | 0.3045 | 0.2227 | 1.37x | 0.01188 | 0.3219 |
| `1980+` | 56 / 279 | 0.0728 (0.2473) | 0.0682 (0.1611) | 0.2083 | 0.1908 | 1.09x | 0.4394 | 0.8524 |

## 3. 25% Pivot Threshold & Data-Quality Audit

- Apparent top-decile threshold in raw Bronx MF (`site_eui > 0`): **120.00 kBtu/ft²** (N = 424)
- Campus / multi-BIN / multi-building-lot rows in apparent top decile: **152**
- Implausible Site EUI (`> 1000 kBtu/ft²`) in apparent top decile: **2**
- Strict defect share (campus/multi + `> 1000` EUI): **36.3%** (threshold: **25%**)
- Pivot condition triggered: **YES**

## 4. Record-Level Anomaly & Top-Overlap Citations

### Top Included Single-Building BINs by Open Class C / Unit (Top-Decile EUI)

| BIN | BBL | Address | Era | Units | Site EUI | Open Class C (Active / No-Access) | Class C / Unit |
|---|---|---|---:|---:|---:|---:|---:|
| `2011547` | `2030500020` | 2268 WASHINGTON AVENUE | pre-1940 | 20 | 152.6 | 185.0 (124.0 / 61.0) | 9.250 |
| `2008982` | `2028780009` | 1482 MONTGOMERY AVENUE | pre-1940 | 52 | 118.3 | 228.0 (223.0 / 5.0) | 4.385 |
| `2008217` | `2028500067` | 65 EAST 175 STREET | pre-1940 | 49 | 114.5 | 179.0 (127.0 / 52.0) | 3.653 |
| `2002734` | `2024560037` | 1060 SHERIDAN AVENUE | pre-1940 | 31 | 385.7 | 111.0 (109.0 / 2.0) | 3.581 |
| `2011631` | `2030530074` | 2334 WASHINGTON AVENUE | pre-1940 | 32 | 131.5 | 109.0 (77.0 / 32.0) | 3.406 |
| `2007987` | `2028320004` | 1410 GRAND CONCOURSE | pre-1940 | 35 | 155.4 | 109.0 (109.0 / 0.0) | 3.114 |
| `2008226` | `2028510029` | 1857 WALTON AVENUE | pre-1940 | 44 | 214.5 | 131.0 (67.0 / 64.0) | 2.977 |
| `2013017` | `2031120025` | 770 GARDEN STREET | pre-1940 | 52 | 126.1 | 125.0 (124.0 / 1.0) | 2.404 |
| `2005452` | `2027030014` | 938 INTERVALE AVENUE | pre-1940 | 27 | 134.7 | 62.0 (62.0 / 0.0) | 2.296 |
| `2014646` | `2032130085` | 2487 GRAND AVENUE | pre-1940 | 41 | 136.1 | 87.0 (58.0 / 29.0) | 2.122 |

### Largest Campus / Multi-BIN Rows Quarantined to `bronx_campus_ledger.parquet`

| LL84 Property ID | Parent ID | Exclusion Reason | Raw BINs | PLUTO `numbldgs` | Site EUI |
|---|---|---|---|---:|---:|
| `16077974` | `5980307` | `campus_parent_or_child` | `2009925` | 1 | 715.1 |
| `4036590` | `58030792` | `campus_parent_or_child` | `2091924` | 5 | 563.1 |
| `16089237` | `16089257` | `campus_parent_or_child` | `2091009` | 2 | 412.8 |
| `33932413` | `2831155` | `campus_parent_or_child` | `2080423` | 1 | 375.4 |
| `3128121` | `2831126` | `campus_parent_or_child` | `2092082; 2092083; 2092084; 2092085; 2092` | 5 | 371.8 |
| `2817012` | `6437848` | `campus_parent_or_child` | `2015493` | 1 | 370.1 |
| `5980307` | `5980307` | `campus_parent_or_child` | `2009925;2009926` | NULL | 367.0 |
| `6690445` | `18936793` | `campus_parent_or_child` | `2016993` | 1 | 341.6 |

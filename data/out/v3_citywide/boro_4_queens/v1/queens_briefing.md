# Bronx Pilot Briefing Pack — NYC Energy-Waste vs. Housing-Hazard Audit (CY2024)

- **Generated UTC:** `2026-12-12T20:17:39Z`
- **LL84 Calendar Year:** **CY2024** (Socrata `5zyy-y8am`)
- **HPD Violations Source:** Socrata `wvxf-dwi5` (`boroid = 2`, BIN-level aggregation only)
- **PLUTO Source:** Socrata `64uk-42ks` (`borough = 'BX'`, `numbldgs = 1` lock)
- **Scope & Causality Guardrail:** This is a deterministic **association audit**, not a causal estimate. Owner/operator quality is a known confounder not fully controllable in public administrative data.

## 1. Sample Reconciliation (Fail-Closed)

- Raw Bronx LL84 Multifamily rows (CY2024): **6,904**
- Included single-building BINs (`bronx_bin_audit.parquet`): **2,086**
- Campus / multi-BIN / multi-building-lot rows (`bronx_campus_ledger.parquet`): **4,490**

| Exclusion / Inclusion Reason | Row Count |
|---|---:|
| `campus_parent_or_child` | 4,069 |
| `included` | 2,086 |
| `pluto_multi_building_lot` | 311 |
| `duplicate_bin_in_ll84` | 236 |
| `multi_bin_string` | 110 |
| `missing_site_eui` | 59 |
| `missing_pluto_match` | 21 |
| `zero_or_missing_units` | 8 |
| `implausible_site_eui_le0_or_gt1000` | 4 |

## 2. Primary Hypothesis Test: Top-Decile Site EUI (>= P90) vs. IQR Peers (P25–P75)

Outcome: **Open Class C violations per residential unit** (two-sided Mann-Whitney U and 10,000-draw permutation test, seed=42).

| Cohort (`borough × era`) | N Top / N IQR | Top Median (IQR) | Peer Median (IQR) | Top Mean / Unit | Peer Mean / Unit | Rate Ratio (Mean) | Mann-Whitney p | Perm p (10k) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `all_eras` | 210 / 1046 | 0.1017 (0.2685) | 0.0335 (0.1154) | 0.2257 | 0.1106 | 2.04x | 2.07e-09 | 9.999e-05 |
| `pre-1940` | 70 / 346 | 0.1645 (0.2866) | 0.0709 (0.1965) | 0.2715 | 0.1772 | 1.53x | 0.002674 | 0.0212 |
| `1940-1979` | 87 / 432 | 0.0714 (0.1736) | 0.0345 (0.0955) | 0.1595 | 0.0885 | 1.80x | 0.001889 | 0.0013 |
| `1980+` | 54 / 265 | 0.0000 (0.0445) | 0.0000 (0.0506) | 0.0622 | 0.0634 | 0.98x | 0.5708 | 0.9636 |

## 3. 25% Pivot Threshold & Data-Quality Audit

- Apparent top-decile threshold in raw Bronx MF (`site_eui > 0`): **108.50 kBtu/ft²** (N = 330)
- Campus / multi-BIN / multi-building-lot rows in apparent top decile: **185**
- Implausible Site EUI (`> 1000 kBtu/ft²`) in apparent top decile: **39**
- Strict defect share (campus/multi + `> 1000` EUI): **56.4%** (threshold: **25%**)
- Pivot condition triggered: **YES**

## 4. Record-Level Anomaly & Top-Overlap Citations

### Top Included Single-Building BINs by Open Class C / Unit (Top-Decile EUI)

| BIN | BBL | Address | Era | Units | Site EUI | Open Class C (Active / No-Access) | Class C / Unit |
|---|---|---|---:|---:|---:|---:|---:|
| `4029761` | `4012820185` | 37-06 72 STREET | pre-1940 | 50 | 122.5 | 88.0 (83.0 / 5.0) | 1.760 |
| `4210567` | `4098430029` | 170-49 CEDARCROFT ROAD | pre-1940 | 66 | 103.2 | 103.0 (85.0 / 18.0) | 1.561 |
| `4184178` | `4089300098` | 88-20 WOODHAVEN BOULEVARD | pre-1940 | 38 | 106.8 | 54.0 (41.0 / 13.0) | 1.421 |
| `4034861` | `4014220029` | 32-50 93 STREET | pre-1940 | 39 | 116.9 | 55.0 (31.0 / 24.0) | 1.410 |
| `4222362` | `4104610057` | 88-73 193 STREET | pre-1940 | 62 | 100.9 | 69.0 (36.0 / 33.0) | 1.113 |
| `4205553` | `4096000040` | 120-11 109 AVENUE | 1940-1979 | 36 | 129.2 | 40.0 (15.0 / 25.0) | 1.111 |
| `4048752` | `4019830052` | 102-43 CORONA AVENUE | pre-1940 | 41 | 102.3 | 45.0 (33.0 / 12.0) | 1.098 |
| `4007355` | `4005850029` | 34-08 30 STREET | pre-1940 | 45 | 107.3 | 47.0 (42.0 / 5.0) | 1.044 |
| `4267203` | `4123340273` | 114-05 170 STREET | 1940-1979 | 77 | 105.7 | 78.0 (74.0 / 4.0) | 1.013 |
| `4037519` | `4015180044` | 42-54 JUDGE STREET | pre-1940 | 41 | 127.7 | 40.0 (40.0 / 0.0) | 0.976 |

### Largest Campus / Multi-BIN Rows Quarantined to `bronx_campus_ledger.parquet`

| LL84 Property ID | Parent ID | Exclusion Reason | Raw BINs | PLUTO `numbldgs` | Site EUI |
|---|---|---|---|---:|---:|
| `33158452` | `21323618` | `campus_parent_or_child` | `4431965` | 4 | 5254486.0 |
| `33617032` | `33616884` | `campus_parent_or_child` | `4431807` | 10 | 4958371.0 |
| `33617005` | `33616884` | `campus_parent_or_child` | `4432188` | 10 | 4546872.0 |
| `33616915` | `33616884` | `campus_parent_or_child` | `4432186` | 10 | 4175622.0 |
| `33616908` | `33616884` | `campus_parent_or_child` | `4432184` | 10 | 4016923.0 |
| `33617025` | `33616884` | `campus_parent_or_child` | `4432190` | 10 | 3818689.0 |
| `33927712` | `4042487` | `campus_parent_or_child` | `4431268` | 4 | 3409608.0 |
| `33619105` | `4042487` | `campus_parent_or_child` | `4431270` | 4 | 3409604.0 |

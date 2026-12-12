# Bronx Pilot Briefing Pack — NYC Energy-Waste vs. Housing-Hazard Audit (CY2024)

- **Generated UTC:** `2026-12-12T20:17:41Z`
- **LL84 Calendar Year:** **CY2024** (Socrata `5zyy-y8am`)
- **HPD Violations Source:** Socrata `wvxf-dwi5` (`boroid = 2`, BIN-level aggregation only)
- **PLUTO Source:** Socrata `64uk-42ks` (`borough = 'BX'`, `numbldgs = 1` lock)
- **Scope & Causality Guardrail:** This is a deterministic **association audit**, not a causal estimate. Owner/operator quality is a known confounder not fully controllable in public administrative data.

## 1. Sample Reconciliation (Fail-Closed)

- Raw Bronx LL84 Multifamily rows (CY2024): **8,013**
- Included single-building BINs (`bronx_bin_audit.parquet`): **5,463**
- Campus / multi-BIN / multi-building-lot rows (`bronx_campus_ledger.parquet`): **1,868**

| Exclusion / Inclusion Reason | Row Count |
|---|---:|
| `included` | 5,463 |
| `campus_parent_or_child` | 1,621 |
| `duplicate_bin_in_ll84` | 475 |
| `multi_bin_string` | 148 |
| `missing_site_eui` | 103 |
| `pluto_multi_building_lot` | 99 |
| `zero_or_missing_units` | 67 |
| `missing_pluto_match` | 34 |
| `implausible_site_eui_le0_or_gt1000` | 3 |

## 2. Primary Hypothesis Test: Top-Decile Site EUI (>= P90) vs. IQR Peers (P25–P75)

Outcome: **Open Class C violations per residential unit** (two-sided Mann-Whitney U and 10,000-draw permutation test, seed=42).

| Cohort (`borough × era`) | N Top / N IQR | Top Median (IQR) | Peer Median (IQR) | Top Mean / Unit | Peer Mean / Unit | Rate Ratio (Mean) | Mann-Whitney p | Perm p (10k) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `all_eras` | 547 / 2739 | 0.0625 (0.2826) | 0.0000 (0.0386) | 0.2209 | 0.0761 | 2.90x | 1.708e-50 | 9.999e-05 |
| `pre-1940` | 338 / 1690 | 0.1396 (0.3712) | 0.0000 (0.0788) | 0.2867 | 0.1086 | 2.64x | 7.941e-41 | 9.999e-05 |
| `1940-1979` | 93 / 463 | 0.0000 (0.0336) | 0.0000 (0.0185) | 0.0859 | 0.0303 | 2.84x | 0.1836 | 0.008799 |
| `1980+` | 118 / 583 | 0.0000 (0.0244) | 0.0000 (0.0081) | 0.0598 | 0.0278 | 2.15x | 0.04447 | 0.014 |

## 3. 25% Pivot Threshold & Data-Quality Audit

- Apparent top-decile threshold in raw Bronx MF (`site_eui > 0`): **113.08 kBtu/ft²** (N = 717)
- Campus / multi-BIN / multi-building-lot rows in apparent top decile: **257**
- Implausible Site EUI (`> 1000 kBtu/ft²`) in apparent top decile: **6**
- Strict defect share (campus/multi + `> 1000` EUI): **36.1%** (threshold: **25%**)
- Pivot condition triggered: **YES**

## 4. Record-Level Anomaly & Top-Overlap Citations

### Top Included Single-Building BINs by Open Class C / Unit (Top-Decile EUI)

| BIN | BBL | Address | Era | Units | Site EUI | Open Class C (Active / No-Access) | Class C / Unit |
|---|---|---|---:|---:|---:|---:|---:|
| `1055057` | `1018250063` | 1917 ADAM C POWELL BLVD | pre-1940 | 31 | 220.1 | 79.0 (79.0 / 0.0) | 2.548 |
| `1059691` | `1019820005` | 543 WEST 125 STREET | pre-1940 | 43 | 135.6 | 98.0 (34.0 / 64.0) | 2.279 |
| `1055052` | `1018250045` | 120 WEST 116 STREET | pre-1940 | 38 | 173.4 | 76.0 (65.0 / 11.0) | 2.000 |
| `1063944` | `1021657501` | 601 WEST 181ST STREET | pre-1940 | 12 | 203.0 | 23.0 (23.0 / 0.0) | 1.917 |
| `1062060` | `1020800059` | 3612 BROADWAY | pre-1940 | 21 | 117.1 | 36.0 (26.0 / 10.0) | 1.714 |
| `1058485` | `1019260061` | 208 ST NICHOLAS AVENUE | pre-1940 | 20 | 127.4 | 31.0 (20.0 / 11.0) | 1.550 |
| `1004507` | `1003770026` | 390 EAST 8 STREET | pre-1940 | 36 | 122.7 | 53.0 (37.0 / 16.0) | 1.472 |
| `1087254` | `1004570128` | 29 EAST 2 STREET | 1980+ | 54 | 141.5 | 77.0 (70.0 / 7.0) | 1.426 |
| `1053860` | `1017290049` | 30 WEST 132 STREET | pre-1940 | 10 | 147.6 | 14.0 (14.0 / 0.0) | 1.400 |
| `1061959` | `1020780011` | 543 WEST 146 STREET | pre-1940 | 43 | 134.0 | 60.0 (58.0 / 2.0) | 1.395 |

### Largest Campus / Multi-BIN Rows Quarantined to `bronx_campus_ledger.parquet`

| LL84 Property ID | Parent ID | Exclusion Reason | Raw BINs | PLUTO `numbldgs` | Site EUI |
|---|---|---|---|---:|---:|
| `10877213` | `2682647` | `campus_parent_or_child` | `Not Available` | 1 | 4322905.0 |
| `7530286` | `20660629` | `campus_parent_or_child` | `1046423` | 1 | 1404.3 |
| `2557741` | `3616164` | `campus_parent_or_child` | `1083599` | 3 | 1174.7 |
| `57374494` | `57377492` | `campus_parent_or_child` | `1078414` | 4 | 1129.2 |
| `11346504` | `4972273` | `campus_parent_or_child` | `1081084` | 8 | 803.7 |
| `11346673` | `4972273` | `campus_parent_or_child` | `1081085` | 8 | 803.7 |
| `11345245` | `4972273` | `campus_parent_or_child` | `1081082` | 8 | 803.7 |
| `11345063` | `4972273` | `campus_parent_or_child` | `1081080` | 8 | 803.6 |

# v1 Mystery Forensics Report (CY2024 Bronx)

## 1. `duplicate_bin_in_ll84` Forensics (227 Excluded Rows across 225 BINs)

- Distinct BINs with >1 clean LL84 row: **225** (227 excluded rows)
- BINs with Site EUI difference > 0.01: **189** | > 10% relative diff: **81**
- Median |Δ EUI|: **4.80**, Max |Δ EUI|: **302.50**

| Classification | BINs | Excluded Rows |
|---|---:|---:|
| `distinct_pid_split_mixed_use_or_gfa` | 140 | 140 |
| `distinct_pid_diff_eui_same_gfa` | 49 | 51 |
| `distinct_pid_identical_eui` | 36 | 36 |

- **Pre-1940 Rate Ratio Sensitivity:** kept = **1.498x**, alternate = **1.485x**, averaged = **1.478x**
- **BBL/BIN Borough Mismatch Detected:** 1 row(s) in v1 `bronx_bin_audit` (`property_id=9783302`, `101 Lincoln Ave`, Bronx BBL `2023160001` vs Brooklyn BIN `3256588`).

## 2. Campus Ledger Profile (`bronx_campus_ledger.parquet`, 1,157 Rows)

- Campus ledger raw GFA: **231.50M sq ft** (48.3% of 479.56M raw MF GFA); deduplicated campus GFA (excluding child rows whose parent is present): **137.59M sq ft**

| Campus Type | Rows | Sum GFA (M sq ft) | EUI NULL | EUI <= 0 | 0–500 | 500–1000 | > 1000 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `campus_child_only` | 724 | 94.82 | 495 | 1 | 226 | 2 | 0 |
| `campus_parent_self` | 216 | 96.38 | 4 | 0 | 212 | 0 | 0 |
| `multi_bin_string_only` | 116 | 13.59 | 13 | 1 | 102 | 0 | 0 |
| `ll84_multi_bldg_only` | 55 | 21.22 | 1 | 0 | 54 | 0 | 0 |
| `pluto_multi_building_lot_only` | 46 | 5.48 | 3 | 0 | 43 | 0 | 0 |

## 3. Clarified 25% Pivot Decomposition (424 Apparent Top-Decile Rows >= 120.00 kBtu/ft²)

- **Structural campus/multi-building rollups:** **152 / 424 (35.8%)**
- **Non-campus apparent top-decile rows:** **272**
  - True meter error (`EUI > 1000`): **2**
  - Meter anomaly (`500 < EUI <= 1000`): **4**
  - GFA discrepancy (`|LL84_GFA - PLUTO.bldgarea| / PLUTO > 15%`): **42**
  - Non-campus union of meter/GFA defects: **10 / 272 (3.7% of non-campus; 2.4% of all 424)**

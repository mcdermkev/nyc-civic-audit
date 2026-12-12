# RT-1b Non-Filer Delinquency Verification

- **Exact reconciliation:** `473` (single-bldg MF) + `1802` (campus) + `159` (other) = **`2,434`** total CBL LL84 non-filers.

## 1. Verification of the 178 `pre-1940` Single-Building MF Non-Filers

- Original `pre-1940` non-filer mean open Class C/unit (v2): **0.8555**

| Classification | Buildings | Units | Open Class C | Mean / Unit | Median / Unit | HPD Registered |
|---|---:|---:|---:|---:|---:|---:|
| `truly_delinquent` | 114 | 5,380 | 5,409 | 1.0512 | 0.5903 | 114 |
| `exempt_disputed` | 42 | 1,909 | 654 | 0.3996 | 0.2154 | 41 |
| `inactive` | 14 | 691 | 674 | 1.0462 | 0.8750 | 14 |
| `filed_under_alias` | 8 | 467 | 132 | 0.1270 | 0.0000 | 2 |

- **`truly_delinquent` ONLY (`n=114`) vs `pre-1940` IQR filers (`0.3924`):** mean = **1.0512**, RR = **2.60x** (MW `p = 3.727e-11`, perm `p = 9.999e-05`); vs Top-Decile filers (`0.6044`): RR = **1.73x** (MW `p = 0.001352`).

## 2. Profile of the 276 `1980+` Single-Building MF Non-Filers

| Profile Bucket | Buildings | Mean Class C / Unit | HPD Registered | Filed CY2025 |
|---|---:|---:|---:|---:|
| `first_year_construction_lag_2024_plus` | 118 | 0.0199 | 60 | 59 |
| `recent_build_2020_2023` | 83 | 0.0186 | 29 | 62 |
| `filed_under_alias_bbl` | 45 | 0.0016 | 3 | 43 |
| `public_or_institutional` | 19 | 0.2662 | 14 | 12 |
| `other_1980_plus_nonfiler` | 9 | 0.0839 | 4 | 7 |
| `condo_or_coop` | 2 | 0.0926 | 2 | 2 |

## 3. Labeling the 159 Non-Filers Neither Single-Building MF nor Campus

| Bucket | BINs | Total Open Class C | BBL in CY2024 LL84 |
|---|---:|---:|---:|
| `single_bldg_0_res_units_nonres_W` | 51 | 0 | 20 |
| `single_bldg_0_res_units_nonres_E` | 25 | 0 | 5 |
| `single_bldg_0_res_units_nonres_O` | 11 | 0 | 7 |
| `single_bldg_0_res_units_nonres_H` | 9 | 0 | 0 |
| `single_bldg_0_res_units_nonres_K` | 8 | 0 | 0 |
| `single_bldg_0_res_units_nonres_Y` | 7 | 0 | 6 |
| `single_bldg_0_res_units_nonres_G` | 7 | 0 | 0 |
| `single_bldg_0_res_units_nonres_F` | 7 | 0 | 1 |
| `no_pluto_match` | 6 | 2 | 1 |
| `single_bldg_0_res_units_nonres_M` | 6 | 0 | 0 |
| `single_bldg_0_res_units_condo_comm_R` | 5 | 0 | 2 |
| `single_bldg_0_res_units_nonres_P` | 5 | 0 | 0 |
| `single_bldg_0_res_units_other` | 5 | 0 | 1 |
| `single_bldg_0_res_units_nonres_I` | 3 | 0 | 0 |
| `pluto_numbldgs_0_vacant_or_unbuilt` | 3 | 0 | 3 |
| `single_bldg_1_or_2_units` | 1 | 0 | 0 |

# RT-1b Non-Filer Delinquency Verification

- **Exact reconciliation:** `439` (single-bldg MF) + `804` (campus) + `446` (other) = **`1,689`** total CBL LL84 non-filers.

## 1. Verification of the 178 `pre-1940` Single-Building MF Non-Filers

- Original `pre-1940` non-filer mean open Class C/unit (v2): **0.5046**

| Classification | Buildings | Units | Open Class C | Mean / Unit | Median / Unit | HPD Registered |
|---|---:|---:|---:|---:|---:|---:|
| `truly_delinquent` | 106 | 4,812 | 1,554 | 0.3687 | 0.1310 | 103 |
| `exempt_disputed` | 73 | 1,818 | 1,614 | 0.9557 | 0.4000 | 61 |
| `filed_under_alias` | 40 | 2,738 | 38 | 0.0346 | 0.0000 | 5 |
| `inactive` | 8 | 650 | 117 | 0.5398 | 0.0491 | 5 |

- **`truly_delinquent` ONLY (`n=106`) vs `pre-1940` IQR filers (`0.3924`):** mean = **0.3687**, RR = **3.39x** (MW `p = 2.245e-14`, perm `p = 9.999e-05`); vs Top-Decile filers (`0.6044`): RR = **1.29x** (MW `p = 0.8656`).

## 2. Profile of the 276 `1980+` Single-Building MF Non-Filers

| Profile Bucket | Buildings | Mean Class C / Unit | HPD Registered | Filed CY2025 |
|---|---:|---:|---:|---:|
| `first_year_construction_lag_2024_plus` | 79 | 0.0040 | 27 | 32 |
| `filed_under_alias_bbl` | 52 | 0.0006 | 7 | 44 |
| `recent_build_2020_2023` | 31 | 0.0000 | 12 | 26 |
| `condo_or_coop` | 10 | 0.0183 | 8 | 8 |
| `public_or_institutional` | 9 | 0.0051 | 7 | 4 |
| `other_1980_plus_nonfiler` | 5 | 0.1156 | 4 | 4 |

## 3. Labeling the 159 Non-Filers Neither Single-Building MF nor Campus

| Bucket | BINs | Total Open Class C | BBL in CY2024 LL84 |
|---|---:|---:|---:|
| `single_bldg_0_res_units_nonres_O` | 104 | 0 | 28 |
| `single_bldg_0_res_units_other` | 84 | 3 | 12 |
| `single_bldg_0_res_units_nonres_H` | 51 | 80 | 14 |
| `single_bldg_0_res_units_nonres_W` | 34 | 0 | 12 |
| `no_pluto_match` | 27 | 27 | 2 |
| `single_bldg_0_res_units_nonres_K` | 25 | 0 | 5 |
| `single_bldg_0_res_units_nonres_P` | 20 | 1 | 2 |
| `single_bldg_0_res_units_nonres_G` | 19 | 0 | 0 |
| `single_bldg_0_res_units_nonres_I` | 18 | 0 | 3 |
| `single_bldg_0_res_units_nonres_Y` | 16 | 0 | 7 |
| `single_bldg_0_res_units_condo_comm_R` | 15 | 48 | 3 |
| `single_bldg_0_res_units_nonres_M` | 11 | 0 | 1 |
| `single_bldg_1_or_2_units` | 10 | 3 | 2 |
| `single_bldg_0_res_units_nonres_E` | 9 | 0 | 1 |
| `single_bldg_0_res_units_nonres_F` | 2 | 0 | 0 |
| `pluto_numbldgs_0_vacant_or_unbuilt` | 1 | 0 | 0 |

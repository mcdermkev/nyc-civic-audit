# RT-1b Non-Filer Delinquency Verification

- **Exact reconciliation:** `568` (single-bldg MF) + `1745` (campus) + `465` (other) = **`2,778`** total CBL LL84 non-filers.

## 1. Verification of the 178 `pre-1940` Single-Building MF Non-Filers

- Original `pre-1940` non-filer mean open Class C/unit (v2): **0.4427**

| Classification | Buildings | Units | Open Class C | Mean / Unit | Median / Unit | HPD Registered |
|---|---:|---:|---:|---:|---:|---:|
| `truly_delinquent` | 82 | 3,472 | 1,481 | 0.5252 | 0.3386 | 80 |
| `inactive` | 46 | 2,013 | 595 | 0.2926 | 0.0000 | 5 |
| `filed_under_alias` | 13 | 537 | 72 | 0.1382 | 0.0000 | 3 |
| `exempt_disputed` | 9 | 260 | 304 | 0.8979 | 0.0000 | 4 |

- **`truly_delinquent` ONLY (`n=82`) vs `pre-1940` IQR filers (`0.3924`):** mean = **0.5252**, RR = **1.93x** (MW `p = 1.658e-06`, perm `p = 9.999e-05`); vs Top-Decile filers (`0.6044`): RR = **1.21x** (MW `p = 0.3156`).

## 2. Profile of the 276 `1980+` Single-Building MF Non-Filers

| Profile Bucket | Buildings | Mean Class C / Unit | HPD Registered | Filed CY2025 |
|---|---:|---:|---:|---:|
| `first_year_construction_lag_2024_plus` | 163 | 0.0052 | 94 | 86 |
| `filed_under_alias_bbl` | 100 | 0.0065 | 11 | 100 |
| `recent_build_2020_2023` | 97 | 0.0015 | 52 | 67 |
| `condo_or_coop` | 16 | 0.1192 | 14 | 13 |
| `other_1980_plus_nonfiler` | 12 | 0.0356 | 6 | 5 |
| `public_or_institutional` | 2 | 0.0326 | 2 | 2 |

## 3. Labeling the 159 Non-Filers Neither Single-Building MF nor Campus

| Bucket | BINs | Total Open Class C | BBL in CY2024 LL84 |
|---|---:|---:|---:|
| `single_bldg_0_res_units_nonres_E` | 78 | 0 | 27 |
| `single_bldg_0_res_units_nonres_W` | 71 | 0 | 32 |
| `single_bldg_0_res_units_nonres_O` | 57 | 0 | 16 |
| `single_bldg_0_res_units_other` | 54 | 13 | 3 |
| `single_bldg_0_res_units_nonres_I` | 43 | 1 | 34 |
| `no_pluto_match` | 31 | 0 | 8 |
| `single_bldg_0_res_units_nonres_M` | 28 | 0 | 3 |
| `single_bldg_0_res_units_nonres_K` | 25 | 2 | 10 |
| `single_bldg_0_res_units_nonres_F` | 22 | 0 | 1 |
| `single_bldg_0_res_units_nonres_H` | 15 | 21 | 3 |
| `single_bldg_0_res_units_nonres_G` | 12 | 0 | 2 |
| `single_bldg_0_res_units_nonres_Y` | 10 | 0 | 7 |
| `single_bldg_0_res_units_nonres_P` | 9 | 0 | 6 |
| `single_bldg_0_res_units_condo_comm_R` | 6 | 0 | 0 |
| `single_bldg_1_or_2_units` | 2 | 0 | 0 |
| `pluto_numbldgs_0_vacant_or_unbuilt` | 2 | 0 | 1 |

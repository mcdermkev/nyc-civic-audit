# RT-1b Non-Filer Delinquency Verification

- **Exact reconciliation:** `281` (single-bldg MF) + `2714` (campus) + `402` (other) = **`3,397`** total CBL LL84 non-filers.

## 1. Verification of the 178 `pre-1940` Single-Building MF Non-Filers

- Original `pre-1940` non-filer mean open Class C/unit (v2): **0.5928**

| Classification | Buildings | Units | Open Class C | Mean / Unit | Median / Unit | HPD Registered |
|---|---:|---:|---:|---:|---:|---:|
| `truly_delinquent` | 35 | 1,747 | 1,029 | 0.7452 | 0.2619 | 34 |
| `filed_under_alias` | 9 | 2,387 | 0 | 0.0000 | 0.0000 | 1 |

- **`truly_delinquent` ONLY (`n=35`) vs `pre-1940` IQR filers (`0.3924`):** mean = **0.7452**, RR = **4.20x** (MW `p = 0.0005387`, perm `p = 9.999e-05`); vs Top-Decile filers (`0.6044`): RR = **2.74x** (MW `p = 0.1317`).

## 2. Profile of the 276 `1980+` Single-Building MF Non-Filers

| Profile Bucket | Buildings | Mean Class C / Unit | HPD Registered | Filed CY2025 |
|---|---:|---:|---:|---:|
| `first_year_construction_lag_2024_plus` | 81 | 0.0062 | 38 | 35 |
| `recent_build_2020_2023` | 69 | 0.0057 | 29 | 51 |
| `condo_or_coop` | 29 | 0.0816 | 22 | 18 |
| `filed_under_alias_bbl` | 18 | 0.0000 | 3 | 17 |
| `other_1980_plus_nonfiler` | 9 | 0.0593 | 4 | 3 |
| `public_or_institutional` | 2 | 0.0278 | 1 | 2 |

## 3. Labeling the 159 Non-Filers Neither Single-Building MF nor Campus

| Bucket | BINs | Total Open Class C | BBL in CY2024 LL84 |
|---|---:|---:|---:|
| `single_bldg_0_res_units_nonres_W` | 109 | 0 | 77 |
| `single_bldg_0_res_units_nonres_E` | 66 | 0 | 20 |
| `single_bldg_0_res_units_other` | 46 | 1 | 4 |
| `single_bldg_0_res_units_nonres_O` | 32 | 0 | 4 |
| `single_bldg_0_res_units_nonres_F` | 24 | 0 | 2 |
| `single_bldg_0_res_units_nonres_H` | 24 | 0 | 7 |
| `single_bldg_0_res_units_nonres_K` | 20 | 0 | 5 |
| `single_bldg_0_res_units_nonres_M` | 15 | 0 | 6 |
| `no_pluto_match` | 14 | 9 | 3 |
| `single_bldg_0_res_units_nonres_G` | 14 | 0 | 3 |
| `single_bldg_0_res_units_nonres_Y` | 13 | 0 | 2 |
| `single_bldg_0_res_units_nonres_I` | 11 | 0 | 4 |
| `single_bldg_0_res_units_condo_comm_R` | 6 | 0 | 0 |
| `single_bldg_0_res_units_nonres_P` | 5 | 0 | 1 |
| `single_bldg_1_or_2_units` | 3 | 1 | 0 |

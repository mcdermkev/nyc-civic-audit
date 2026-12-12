# RT-3 Physics Falsification Report

## 1. GFA Discrepancy Audit (`|LL84_GFA - PLUTO.bldgarea| / PLUTO > 15%`)

- Flagged denominator-discrepancy buildings: **369 / 2,086**
- Owner-clustered NB GLM IRR (with flagged): **1.616** (p=3.927e-05) | (without flagged): **1.705** (p=2.602e-05)

## 2. Thermal vs. Electric EUI Split (All Eras & Pre-1940)

| Exposure | Era | Outcome | Top Mean | IQR Mean | Rate Ratio | MW p | Perm p |
|---|---|---|---:|---:|---:|---:|---:|
| `thermal_eui` | `all_eras` | `all_open_c` | 0.2426 | 0.1071 | 2.26x | 5.632e-13 | 9.999e-05 |
| `thermal_eui` | `all_eras` | `thermal_c` | 0.0228 | 0.0142 | 1.61x | 0.0008918 | 0.0034 |
| `thermal_eui` | `all_eras` | `nonthermal_c` | 0.2151 | 0.0908 | 2.37x | 3.338e-12 | 9.999e-05 |
| `thermal_eui` | `pre-1940` | `all_open_c` | 0.2781 | 0.1749 | 1.59x | 0.00159 | 0.0123 |
| `thermal_eui` | `pre-1940` | `thermal_c` | 0.0246 | 0.0180 | 1.36x | 0.2934 | 0.3075 |
| `thermal_eui` | `pre-1940` | `nonthermal_c` | 0.2490 | 0.1541 | 1.62x | 0.001908 | 0.0113 |
| `electric_eui` | `all_eras` | `all_open_c` | 0.0681 | 0.1377 | 0.49x | 4.458e-16 | 0.0002 |
| `electric_eui` | `all_eras` | `thermal_c` | 0.0139 | 0.0165 | 0.84x | 0.009342 | 0.3848 |
| `electric_eui` | `all_eras` | `nonthermal_c` | 0.0523 | 0.1184 | 0.44x | 1.194e-17 | 9.999e-05 |
| `electric_eui` | `pre-1940` | `all_open_c` | 0.1676 | 0.1872 | 0.90x | 0.5635 | 0.6109 |
| `electric_eui` | `pre-1940` | `thermal_c` | 0.0229 | 0.0172 | 1.33x | 0.311 | 0.3575 |
| `electric_eui` | `pre-1940` | `nonthermal_c` | 0.1406 | 0.1667 | 0.84x | 0.3963 | 0.4486 |

## 3. Oil Delivery Sawtooth Check (CY2024 vs CY2025)

- Oil-heated audit buildings: **402** (2-yr panel: **359**)
- `delivery_timing_artifact` (>40% YoY thermal swing & <15% electric swing): **55**
- Pre-1940 2-yr averaged thermal EUI: RR = **1.96x** (MW p=0.0003686)

## 4. Prospective Time Split (CY2024 EUI -> CY2025–2026 Newly Issued Class C Incidence)

- Newly issued CY2025–2026 Class C violations across audit BINs: **22,331** (vs pre-2025 legacy open stock: **8,453**)
- Owner-clustered NB GLM (CY2025–2026 incidence ~ CY2024 Site EUI): IRR = **1.379** (p=0.006656)
- Owner-clustered NB GLM (CY2025–2026 incidence ~ CY2024 Thermal EUI): IRR = **1.490** (p=0.00133)

# RT-3 Physics Falsification Report

## 1. GFA Discrepancy Audit (`|LL84_GFA - PLUTO.bldgarea| / PLUTO > 15%`)

- Flagged denominator-discrepancy buildings: **16 / 71**
- Owner-clustered NB GLM IRR (with flagged): **3.517** (p=0.02567) | (without flagged): **2.265** (p=0.2886)

## 2. Thermal vs. Electric EUI Split (All Eras & Pre-1940)

| Exposure | Era | Outcome | Top Mean | IQR Mean | Rate Ratio | MW p | Perm p |
|---|---|---|---:|---:|---:|---:|---:|
| `thermal_eui` | `all_eras` | `all_open_c` | 0.3308 | 0.0616 | 5.37x | 0.005096 | 0.0003 |
| `thermal_eui` | `all_eras` | `thermal_c` | 0.0241 | 0.0076 | 3.17x | 0.3784 | 0.1172 |
| `thermal_eui` | `all_eras` | `nonthermal_c` | 0.3049 | 0.0513 | 5.95x | 0.005262 | 0.0003 |
| `thermal_eui` | `pre-1940` | `all_open_c` | 0.2964 | 0.5179 | 0.57x | 1 | 0.8528 |
| `thermal_eui` | `pre-1940` | `thermal_c` | 0.0000 | 0.1147 | N/A | 0.2854 | 0.5675 |
| `thermal_eui` | `pre-1940` | `nonthermal_c` | 0.2964 | 0.2764 | 1.07x | 1 | 0.9524 |
| `electric_eui` | `all_eras` | `all_open_c` | 0.0760 | 0.1783 | 0.43x | 0.2396 | 0.4295 |
| `electric_eui` | `all_eras` | `thermal_c` | 0.0091 | 0.0301 | 0.30x | 0.7409 | 0.4652 |
| `electric_eui` | `all_eras` | `nonthermal_c` | 0.0669 | 0.1289 | 0.52x | 0.4353 | 0.4938 |
| `electric_eui` | `pre-1940` | `all_open_c` | 1.1279 | 0.2398 | 4.70x | 1 | 0.2798 |
| `electric_eui` | `pre-1940` | `thermal_c` | 0.2674 | 0.0035 | 76.22x | 0.4687 | 0.2798 |
| `electric_eui` | `pre-1940` | `nonthermal_c` | 0.5581 | 0.2363 | 2.36x | 1 | 0.5614 |

## 3. Oil Delivery Sawtooth Check (CY2024 vs CY2025)

- Oil-heated audit buildings: **8** (2-yr panel: **8**)
- `delivery_timing_artifact` (>40% YoY thermal swing & <15% electric swing): **0**
- Pre-1940 2-yr averaged thermal EUI: RR = **0.57x** (MW p=1)

## 4. Prospective Time Split (CY2024 EUI -> CY2025–2026 Newly Issued Class C Incidence)

- Newly issued CY2025–2026 Class C violations across audit BINs: **1,222** (vs pre-2025 legacy open stock: **184**)
- Owner-clustered NB GLM (CY2025–2026 incidence ~ CY2024 Site EUI): IRR = **1.894** (p=0.2084)
- Owner-clustered NB GLM (CY2025–2026 incidence ~ CY2024 Thermal EUI): IRR = **1.304** (p=0.5975)

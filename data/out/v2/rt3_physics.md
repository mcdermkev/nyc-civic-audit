# RT-3 Physics Falsification Report

## 1. GFA Discrepancy Audit (`|LL84_GFA - PLUTO.bldgarea| / PLUTO > 15%`)

- Flagged denominator-discrepancy buildings: **186 / 3,324**
- Owner-clustered NB GLM IRR (with flagged): **1.345** (p=4.347e-05) | (without flagged): **1.304** (p=0.0004453)

## 2. Thermal vs. Electric EUI Split (All Eras & Pre-1940)

| Exposure | Era | Outcome | Top Mean | IQR Mean | Rate Ratio | MW p | Perm p |
|---|---|---|---:|---:|---:|---:|---:|
| `thermal_eui` | `all_eras` | `all_open_c` | 0.5769 | 0.3241 | 1.78x | 6.05e-16 | 9.999e-05 |
| `thermal_eui` | `all_eras` | `thermal_c` | 0.0666 | 0.0452 | 1.47x | 0.002906 | 0.1034 |
| `thermal_eui` | `all_eras` | `nonthermal_c` | 0.4992 | 0.2751 | 1.81x | 9.629e-17 | 9.999e-05 |
| `thermal_eui` | `pre-1940` | `all_open_c` | 0.6118 | 0.4010 | 1.53x | 4.031e-06 | 0.0002 |
| `thermal_eui` | `pre-1940` | `thermal_c` | 0.0719 | 0.0483 | 1.49x | 0.1577 | 0.0033 |
| `thermal_eui` | `pre-1940` | `nonthermal_c` | 0.5294 | 0.3484 | 1.52x | 1.849e-06 | 9.999e-05 |
| `electric_eui` | `all_eras` | `all_open_c` | 0.2936 | 0.4034 | 0.73x | 9.116e-07 | 0.0031 |
| `electric_eui` | `all_eras` | `thermal_c` | 0.0406 | 0.0583 | 0.70x | 2.349e-05 | 0.1896 |
| `electric_eui` | `all_eras` | `nonthermal_c` | 0.2489 | 0.3399 | 0.73x | 7.641e-07 | 0.0005999 |
| `electric_eui` | `pre-1940` | `all_open_c` | 0.4439 | 0.4569 | 0.97x | 0.8698 | 0.753 |
| `electric_eui` | `pre-1940` | `thermal_c` | 0.0541 | 0.0570 | 0.95x | 0.3933 | 0.7399 |
| `electric_eui` | `pre-1940` | `nonthermal_c` | 0.3859 | 0.3945 | 0.98x | 0.8361 | 0.8034 |

## 3. Oil Delivery Sawtooth Check (CY2024 vs CY2025)

- Oil-heated audit buildings: **669** (2-yr panel: **581**)
- `delivery_timing_artifact` (>40% YoY thermal swing & <15% electric swing): **114**
- Pre-1940 2-yr averaged thermal EUI: RR = **1.65x** (MW p=8.736e-10)

## 4. Prospective Time Split (CY2024 EUI -> CY2025–2026 Newly Issued Class C Incidence)

- Newly issued CY2025–2026 Class C violations across audit BINs: **97,606** (vs pre-2025 legacy open stock: **30,894**)
- Owner-clustered NB GLM (CY2025–2026 incidence ~ CY2024 Site EUI): IRR = **1.328** (p=0.0002767)
- Owner-clustered NB GLM (CY2025–2026 incidence ~ CY2024 Thermal EUI): IRR = **1.367** (p=0.0001433)

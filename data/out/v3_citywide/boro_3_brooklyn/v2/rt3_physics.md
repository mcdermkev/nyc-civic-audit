# RT-3 Physics Falsification Report

## 1. GFA Discrepancy Audit (`|LL84_GFA - PLUTO.bldgarea| / PLUTO > 15%`)

- Flagged denominator-discrepancy buildings: **659 / 3,845**
- Owner-clustered NB GLM IRR (with flagged): **1.516** (p=4.292e-08) | (without flagged): **1.428** (p=1.415e-05)

## 2. Thermal vs. Electric EUI Split (All Eras & Pre-1940)

| Exposure | Era | Outcome | Top Mean | IQR Mean | Rate Ratio | MW p | Perm p |
|---|---|---|---:|---:|---:|---:|---:|
| `thermal_eui` | `all_eras` | `all_open_c` | 0.4274 | 0.1781 | 2.40x | 1.015e-38 | 9.999e-05 |
| `thermal_eui` | `all_eras` | `thermal_c` | 0.0422 | 0.0220 | 1.92x | 8.044e-15 | 9.999e-05 |
| `thermal_eui` | `all_eras` | `nonthermal_c` | 0.3800 | 0.1532 | 2.48x | 6.038e-40 | 9.999e-05 |
| `thermal_eui` | `pre-1940` | `all_open_c` | 0.4745 | 0.2701 | 1.76x | 3.665e-11 | 9.999e-05 |
| `thermal_eui` | `pre-1940` | `thermal_c` | 0.0492 | 0.0285 | 1.73x | 5.871e-06 | 0.0004 |
| `thermal_eui` | `pre-1940` | `nonthermal_c` | 0.4201 | 0.2372 | 1.77x | 5.259e-11 | 9.999e-05 |
| `electric_eui` | `all_eras` | `all_open_c` | 0.0463 | 0.2391 | 0.19x | 1.439e-54 | 9.999e-05 |
| `electric_eui` | `all_eras` | `thermal_c` | 0.0132 | 0.0272 | 0.49x | 7.661e-14 | 0.0003 |
| `electric_eui` | `all_eras` | `nonthermal_c` | 0.0322 | 0.2082 | 0.15x | 5.683e-60 | 9.999e-05 |
| `electric_eui` | `pre-1940` | `all_open_c` | 0.1779 | 0.3465 | 0.51x | 3.351e-18 | 9.999e-05 |
| `electric_eui` | `pre-1940` | `thermal_c` | 0.0257 | 0.0358 | 0.72x | 7.504e-05 | 0.08099 |
| `electric_eui` | `pre-1940` | `nonthermal_c` | 0.1495 | 0.3050 | 0.49x | 2.854e-20 | 9.999e-05 |

## 3. Oil Delivery Sawtooth Check (CY2024 vs CY2025)

- Oil-heated audit buildings: **362** (2-yr panel: **329**)
- `delivery_timing_artifact` (>40% YoY thermal swing & <15% electric swing): **23**
- Pre-1940 2-yr averaged thermal EUI: RR = **1.87x** (MW p=6.833e-15)

## 4. Prospective Time Split (CY2024 EUI -> CY2025–2026 Newly Issued Class C Incidence)

- Newly issued CY2025–2026 Class C violations across audit BINs: **56,615** (vs pre-2025 legacy open stock: **20,150**)
- Owner-clustered NB GLM (CY2025–2026 incidence ~ CY2024 Site EUI): IRR = **1.737** (p=5.983e-11)
- Owner-clustered NB GLM (CY2025–2026 incidence ~ CY2024 Thermal EUI): IRR = **1.828** (p=8.473e-13)

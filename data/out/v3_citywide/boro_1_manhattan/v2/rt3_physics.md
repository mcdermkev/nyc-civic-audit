# RT-3 Physics Falsification Report

## 1. GFA Discrepancy Audit (`|LL84_GFA - PLUTO.bldgarea| / PLUTO > 15%`)

- Flagged denominator-discrepancy buildings: **1169 / 5,463**
- Owner-clustered NB GLM IRR (with flagged): **1.490** (p=2.433e-05) | (without flagged): **1.527** (p=2.173e-05)

## 2. Thermal vs. Electric EUI Split (All Eras & Pre-1940)

| Exposure | Era | Outcome | Top Mean | IQR Mean | Rate Ratio | MW p | Perm p |
|---|---|---|---:|---:|---:|---:|---:|
| `thermal_eui` | `all_eras` | `all_open_c` | 0.2481 | 0.0622 | 3.99x | 7.407e-84 | 9.999e-05 |
| `thermal_eui` | `all_eras` | `thermal_c` | 0.0333 | 0.0104 | 3.22x | 8.406e-33 | 9.999e-05 |
| `thermal_eui` | `all_eras` | `nonthermal_c` | 0.2116 | 0.0508 | 4.17x | 7.918e-87 | 9.999e-05 |
| `thermal_eui` | `pre-1940` | `all_open_c` | 0.3183 | 0.0977 | 3.26x | 1.431e-56 | 9.999e-05 |
| `thermal_eui` | `pre-1940` | `thermal_c` | 0.0439 | 0.0150 | 2.93x | 3.19e-25 | 9.999e-05 |
| `thermal_eui` | `pre-1940` | `nonthermal_c` | 0.2706 | 0.0812 | 3.33x | 1.381e-55 | 9.999e-05 |
| `electric_eui` | `all_eras` | `all_open_c` | 0.0509 | 0.1101 | 0.46x | 3.568e-14 | 0.0003 |
| `electric_eui` | `all_eras` | `thermal_c` | 0.0113 | 0.0174 | 0.65x | 3.857e-05 | 0.06979 |
| `electric_eui` | `all_eras` | `nonthermal_c` | 0.0380 | 0.0914 | 0.42x | 1.359e-16 | 9.999e-05 |
| `electric_eui` | `pre-1940` | `all_open_c` | 0.1004 | 0.1586 | 0.63x | 1.635e-05 | 0.006299 |
| `electric_eui` | `pre-1940` | `thermal_c` | 0.0194 | 0.0237 | 0.82x | 0.1788 | 0.4264 |
| `electric_eui` | `pre-1940` | `nonthermal_c` | 0.0790 | 0.1332 | 0.59x | 4.108e-07 | 0.0016 |

## 3. Oil Delivery Sawtooth Check (CY2024 vs CY2025)

- Oil-heated audit buildings: **1,231** (2-yr panel: **1,120**)
- `delivery_timing_artifact` (>40% YoY thermal swing & <15% electric swing): **172**
- Pre-1940 2-yr averaged thermal EUI: RR = **3.09x** (MW p=9.626e-59)

## 4. Prospective Time Split (CY2024 EUI -> CY2025–2026 Newly Issued Class C Incidence)

- Newly issued CY2025–2026 Class C violations across audit BINs: **33,544** (vs pre-2025 legacy open stock: **13,845**)
- Owner-clustered NB GLM (CY2025–2026 incidence ~ CY2024 Site EUI): IRR = **1.517** (p=0.0001009)
- Owner-clustered NB GLM (CY2025–2026 incidence ~ CY2024 Thermal EUI): IRR = **1.454** (p=0.0003115)

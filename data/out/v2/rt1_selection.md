# RT-1 Selection Bias Report — Non-Filers & Complaint Yield

## 1. DOB CBL 2026 LL84-Covered Non-Filer Audit (Bronx)

- Bronx CBL 2026 LL84-covered BINs (`Col E = 'Y'`): **8,942**
- Filed in CY2024 LL84 (single or multi-BIN): **6,508** | Non-filers: **2,434**
- Non-filer single-building PLUTO lots (`numbldgs=1`, `unitsres>=3`): **473** | Campus (`numbldgs>1`): **1,802** (open Class C = 2,204)

| Era | Non-Filer Mean (N) | IQR Filer Mean (N) | Non-Filer / IQR | MW p | Top-Decile Filer Mean (N) | Non-Filer / Top |
|---|---:|---:|---:|---:|---:|---:|
| `all_eras` | 0.3624 (473) | 0.3354 (1665) | 1.08x | 1.175e-29 | 0.5632 (333) | 0.64x |
| `pre-1940` | 0.8555 (178) | 0.3924 (1149) | 2.18x | 2.066e-07 | 0.6044 (298) | 1.42x |
| `1940-1979` | 0.4831 (19) | 0.2265 (277) | 2.13x | 0.8973 | 0.2759 (21) | 1.75x |
| `1980+` | 0.0361 (276) | 0.1872 (239) | 0.19x | 5.759e-47 | 0.1174 (14) | 0.31x |

## 2. HPD Complaint Yield (`ygpa-z7cr`) & Unobserved Buildings

- Bronx problem rows: **5,235,756** | Duplicate-excluded: **907,701** | Mapped via 1:1 `building_id->BIN`: **5,157,005**
- Quarantined `building_id->BIN` conflicts: **164** | BIN agreement with `ygpa-z7cr.bin`: **99.89%**
- Unobserved audit buildings (`0` open Class C AND `0` complaints): **38**

| Era | Top Yield/Complaint (N) | IQR Yield/Complaint (N) | Yield RR | MW p | Excl-Unobserved Class C/Unit RR | MW p |
|---|---:|---:|---:|---:|---:|---:|
| `all_eras` | 0.1085 (330) | 0.0754 (1657) | 1.44x | 3.14e-06 | 1.68x | 6.558e-13 |
| `pre-1940` | 0.1081 (297) | 0.0755 (1147) | 1.43x | 1.046e-05 | 1.54x | 4.048e-08 |
| `1940-1979` | 0.1587 (20) | 0.0712 (275) | 2.23x | 0.05062 | 1.27x | 0.2337 |
| `1980+` | 0.0408 (13) | 0.0795 (235) | 0.51x | 0.1193 | 0.63x | 0.1505 |

# Campus-Tier Profile (Deduplicated, Zero Double-Counting)

- **Raw `bronx_campus_ledger.parquet` rows:** **2,002** -> deduplicated to **671** unique campus/BBL entities (**3,451** distinct Bronx BINs).
- **Deduplicated GFA:** **165.73M sq ft** (reconciles to v2 `137.59M` sq ft baseline).
- **Deduplicated Residential Units:** **145,831** | **BIN-Summed Open Class C:** **8,902** (pooled = **0.0610** / unit).
- **Campus CBL LL84 Non-Filer Share:** **313 / 2,280** (13.7%).

## 1. Campus Tier Breakdown

| Campus Tier | Entities | LL84 Rows | BBLs | BINs | Dedup GFA (M) | Units | Open Class C | Mean / Unit | Pooled / Unit | Median EUI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `campus_parent_group` | 310 | 1612 | 566 | 1954 | 105.5 | 91,260 | 4,181 | 0.1072 | 0.0458 | 70.2 |
| `multi_bin_string` | 167 | 176 | 166 | 513 | 19.05 | 15,643 | 1,915 | 0.1127 | 0.1224 | 53.4 |
| `ll84_multi_bldg` | 118 | 124 | 123 | 679 | 32.26 | 29,847 | 2,050 | 0.0602 | 0.0687 | 66.1 |
| `pluto_multi_building_lot` | 68 | 68 | 68 | 190 | 5.74 | 5,278 | 613 | 0.1478 | 0.1161 | 62.8 |
| `orphan_campus_child` | 8 | 22 | 82 | 115 | 3.18 | 3,803 | 143 | 0.0491 | 0.0376 | 30.6 |

## 2. Campus-Level Top-Decile EUI (`>= P90`) vs. IQR Peers (`P25–P75`)

- Evaluable campus entities (`unitsres > 0`, valid EUI): **612** (`P90 = 113.6 kBtu/ft²`).
- Top-decile mean (`n=62`): **0.1165** vs. IQR mean (`n=306`): **0.0987** (RR = **1.18x**, MW `p = 0.307`, perm `p = 0.5028`).

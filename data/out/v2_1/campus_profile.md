# Campus-Tier Profile (Deduplicated, Zero Double-Counting)

- **Raw `bronx_campus_ledger.parquet` rows:** **1,157** -> deduplicated to **408** unique campus/BBL entities (**2,224** distinct Bronx BINs).
- **Deduplicated GFA:** **137.59M sq ft** (reconciles to v2 `137.59M` sq ft baseline).
- **Deduplicated Residential Units:** **134,232** | **BIN-Summed Open Class C:** **13,323** (pooled = **0.0993** / unit).
- **Campus CBL LL84 Non-Filer Share:** **170 / 1,865** (9.1%).

## 1. Campus Tier Breakdown

| Campus Tier | Entities | LL84 Rows | BBLs | BINs | Dedup GFA (M) | Units | Open Class C | Mean / Unit | Pooled / Unit | Median EUI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `campus_parent_group` | 210 | 937 | 392 | 1513 | 99.16 | 84,869 | 9,410 | 0.2089 | 0.1109 | 87.1 |
| `multi_bin_string` | 108 | 110 | 105 | 348 | 12.19 | 11,641 | 2,243 | 0.2256 | 0.1927 | 77.0 |
| `ll84_multi_bldg` | 50 | 56 | 54 | 262 | 20.37 | 32,950 | 1,030 | 0.0802 | 0.0313 | 84.7 |
| `pluto_multi_building_lot` | 35 | 38 | 35 | 79 | 4.66 | 3,920 | 594 | 0.2416 | 0.1515 | 78.7 |
| `orphan_campus_child` | 5 | 16 | 13 | 22 | 1.2 | 852 | 46 | 0.0763 | 0.0540 | 110.8 |

## 2. Campus-Level Top-Decile EUI (`>= P90`) vs. IQR Peers (`P25–P75`)

- Evaluable campus entities (`unitsres > 0`, valid EUI): **381** (`P90 = 132.0 kBtu/ft²`).
- Top-decile mean (`n=39`): **0.1484** vs. IQR mean (`n=191`): **0.2295** (RR = **0.65x**, MW `p = 0.00327`, perm `p = 0.07789`).

# Campus-Tier Profile (Deduplicated, Zero Double-Counting)

- **Raw `bronx_campus_ledger.parquet` rows:** **1,868** -> deduplicated to **697** unique campus/BBL entities (**2,651** distinct Bronx BINs).
- **Deduplicated GFA:** **228.26M sq ft** (reconciles to v2 `137.59M` sq ft baseline).
- **Deduplicated Residential Units:** **191,084** | **BIN-Summed Open Class C:** **6,810** (pooled = **0.0356** / unit).
- **Campus CBL LL84 Non-Filer Share:** **220 / 2,011** (10.9%).

## 1. Campus Tier Breakdown

| Campus Tier | Entities | LL84 Rows | BBLs | BINs | Dedup GFA (M) | Units | Open Class C | Mean / Unit | Pooled / Unit | Median EUI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `campus_parent_group` | 349 | 1476 | 624 | 1512 | 140.37 | 119,330 | 4,264 | 0.0906 | 0.0357 | 78.0 |
| `multi_bin_string` | 132 | 141 | 126 | 365 | 23.81 | 18,344 | 1,218 | 0.1736 | 0.0664 | 70.6 |
| `ll84_multi_bldg` | 122 | 133 | 141 | 494 | 44.01 | 39,734 | 709 | 0.0469 | 0.0178 | 73.7 |
| `pluto_multi_building_lot` | 78 | 80 | 78 | 213 | 12.93 | 9,528 | 591 | 0.1451 | 0.0620 | 66.7 |
| `orphan_campus_child` | 16 | 38 | 37 | 67 | 7.13 | 4,148 | 28 | 0.0424 | 0.0068 | 88.0 |

## 2. Campus-Level Top-Decile EUI (`>= P90`) vs. IQR Peers (`P25–P75`)

- Evaluable campus entities (`unitsres > 0`, valid EUI): **651** (`P90 = 128.1 kBtu/ft²`).
- Top-decile mean (`n=66`): **0.0999** vs. IQR mean (`n=325`): **0.0922** (RR = **1.08x**, MW `p = 0.8805`, perm `p = 0.8063`).

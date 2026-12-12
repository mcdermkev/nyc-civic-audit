# Campus-Tier Profile (Deduplicated, Zero Double-Counting)

- **Raw `bronx_campus_ledger.parquet` rows:** **286** -> deduplicated to **61** unique campus/BBL entities (**693** distinct Bronx BINs).
- **Deduplicated GFA:** **13.69M sq ft** (reconciles to v2 `137.59M` sq ft baseline).
- **Deduplicated Residential Units:** **13,236** | **BIN-Summed Open Class C:** **1,352** (pooled = **0.1021** / unit).
- **Campus CBL LL84 Non-Filer Share:** **14 / 492** (2.8%).

## 1. Campus Tier Breakdown

| Campus Tier | Entities | LL84 Rows | BBLs | BINs | Dedup GFA (M) | Units | Open Class C | Mean / Unit | Pooled / Unit | Median EUI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `campus_parent_group` | 28 | 249 | 35 | 440 | 8.33 | 7,857 | 1,108 | 0.1430 | 0.1410 | 88.3 |
| `ll84_multi_bldg` | 16 | 16 | 16 | 140 | 3.46 | 3,549 | 77 | 0.0284 | 0.0217 | 42.5 |
| `multi_bin_string` | 10 | 10 | 11 | 94 | 0.87 | 948 | 71 | 0.0749 | 0.0749 | 64.4 |
| `pluto_multi_building_lot` | 4 | 4 | 4 | 8 | 0.46 | 558 | 76 | 0.1510 | 0.1362 | 96.0 |
| `orphan_campus_child` | 3 | 7 | 3 | 11 | 0.57 | 324 | 20 | 0.0606 | 0.0617 | 75.2 |

## 2. Campus-Level Top-Decile EUI (`>= P90`) vs. IQR Peers (`P25–P75`)

- Evaluable campus entities (`unitsres > 0`, valid EUI): **60** (`P90 = 137.6 kBtu/ft²`).
- Top-decile mean (`n=6`): **0.0330** vs. IQR mean (`n=30`): **0.0856** (RR = **0.39x**, MW `p = 0.2581`, perm `p = 0.3193`).

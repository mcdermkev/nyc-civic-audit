# Campus-Tier Profile (Deduplicated, Zero Double-Counting)

- **Raw `bronx_campus_ledger.parquet` rows:** **4,490** -> deduplicated to **546** unique campus/BBL entities (**12,414** distinct Bronx BINs).
- **Deduplicated GFA:** **157.66M sq ft** (reconciles to v2 `137.59M` sq ft baseline).
- **Deduplicated Residential Units:** **138,553** | **BIN-Summed Open Class C:** **6,538** (pooled = **0.0472** / unit).
- **Campus CBL LL84 Non-Filer Share:** **557 / 10,358** (5.4%).

## 1. Campus Tier Breakdown

| Campus Tier | Entities | LL84 Rows | BBLs | BINs | Dedup GFA (M) | Units | Open Class C | Mean / Unit | Pooled / Unit | Median EUI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `campus_parent_group` | 297 | 3939 | 418 | 8929 | 106.27 | 94,279 | 3,926 | 0.0631 | 0.0416 | 78.7 |
| `ll84_multi_bldg` | 120 | 256 | 125 | 2019 | 33.96 | 29,272 | 1,212 | 0.0654 | 0.0414 | 65.2 |
| `multi_bin_string` | 90 | 245 | 91 | 1158 | 12.23 | 10,876 | 1,221 | 0.1071 | 0.1123 | 68.8 |
| `pluto_multi_building_lot` | 31 | 32 | 31 | 220 | 3.27 | 2,995 | 156 | 0.0750 | 0.0521 | 73.1 |
| `orphan_campus_child` | 8 | 18 | 8 | 88 | 1.93 | 1,131 | 23 | 0.0216 | 0.0203 | 72.9 |

## 2. Campus-Level Top-Decile EUI (`>= P90`) vs. IQR Peers (`P25–P75`)

- Evaluable campus entities (`unitsres > 0`, valid EUI): **515** (`P90 = 117.8 kBtu/ft²`).
- Top-decile mean (`n=52`): **0.0489** vs. IQR mean (`n=257`): **0.0709** (RR = **0.69x**, MW `p = 0.06865`, perm `p = 0.3987`).

# Campus-Tier Jurisdiction Stratification (v2.1b)

- **Pre-Registered H3 Verdict:** **`H3_RETRACTED_JURISDICTION_ARTIFACT`**
- **Mixed-lot tie-breaks logged:** `20` (priority: `public_nycha_city > coop_condo > private_rental_tax_exempt_x_hdfc > private_rental_market`).

## 1. Live Enumeration of PLUTO `ownertype` × `bldgclass` Across 408 Campuses (Top 15)

| `ownertype` | `bldgclass` | Campus Entities | BBLs |
|---|---|---:|---:|
| `<NULL>` | `D1` | 92 | 102 |
| `<NULL>` | `D4` | 60 | 80 |
| `<NULL>` | `RM` | 59 | 62 |
| `<NULL>` | `C1` | 51 | 75 |
| `O` | `D3` | 40 | 84 |
| `<NULL>` | `D7` | 34 | 36 |
| `O` | `C1` | 32 | 83 |
| `<NULL>` | `R4` | 31 | 31 |
| `<NULL>` | `D6` | 27 | 27 |
| `<NULL>` | `R2` | 25 | 25 |
| `X` | `D1` | 23 | 26 |
| `<NULL>` | `C7` | 22 | 24 |
| `<NULL>` | `D3` | 21 | 22 |
| `O` | `D1` | 20 | 35 |
| `X` | `C1` | 20 | 29 |

## 2. Per-Stratum Campus Profile & Top-Decile EUI vs. IQR Comparison

| Stratum | Entities (Eval) | Units | Dedup GFA (M) | Open Class C | Pooled / Unit | Top Mean | IQR Mean | Rate Ratio | MW p | Perm p (10k) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `all_408_campuses` | 671 (612) | 145,831 | 165.73 | 8,902 | 0.0610 | 0.1165 | 0.0987 | 1.18x | 0.307 | 0.5028 |
| `public_nycha_city` | 92 (91) | 70,069 | 73.76 | 746 | 0.0106 | 0.0167 | 0.0210 | 0.79x | 0.2187 | 0.7714 |
| `public_nycha_trad_excl_rad` | 81 (80) | 66,500 | 69.25 | 406 | 0.0061 | 0.0186 | 0.0112 | 1.67x | 0.1142 | 0.4967 |
| `coop_condo` | 223 (208) | 36,556 | 44.79 | 1,320 | 0.0361 | 0.0956 | 0.0292 | 3.28x | 1.103e-05 | 0.0012 |
| `private_rental` | 356 (313) | 39,206 | 47.18 | 6,836 | 0.1744 | 0.3454 | 0.1515 | 2.28x | 0.001034 | 0.0007999 |
| `private_rental_market` | 281 (243) | 26,940 | 34.28 | 4,805 | 0.1784 | 0.3970 | 0.1222 | 3.25x | 0.004179 | 0.0002 |
| `private_rental_tax_exempt_x_hdfc` | 75 (70) | 12,266 | 12.90 | 2,031 | 0.1656 | 0.1873 | 0.1437 | 1.30x | 0.1994 | 0.5973 |

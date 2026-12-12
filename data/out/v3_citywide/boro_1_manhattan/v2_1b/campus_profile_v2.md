# Campus-Tier Jurisdiction Stratification (v2.1b)

- **Pre-Registered H3 Verdict:** **`H3_RETRACTED_JURISDICTION_ARTIFACT`**
- **Mixed-lot tie-breaks logged:** `32` (priority: `public_nycha_city > coop_condo > private_rental_tax_exempt_x_hdfc > private_rental_market`).

## 1. Live Enumeration of PLUTO `ownertype` × `bldgclass` Across 408 Campuses (Top 15)

| `ownertype` | `bldgclass` | Campus Entities | BBLs |
|---|---|---:|---:|
| `<NULL>` | `RM` | 112 | 116 |
| `<NULL>` | `D4` | 83 | 104 |
| `<NULL>` | `D7` | 55 | 60 |
| `<NULL>` | `D6` | 53 | 58 |
| `<NULL>` | `C7` | 44 | 46 |
| `<NULL>` | `D1` | 39 | 55 |
| `O` | `D3` | 29 | 45 |
| `<NULL>` | `C1` | 26 | 42 |
| `<NULL>` | `D3` | 25 | 40 |
| `X` | `D1` | 24 | 27 |
| `<NULL>` | `R4` | 21 | 22 |
| `<NULL>` | `D8` | 19 | 21 |
| `<NULL>` | `C6` | 18 | 20 |
| `X` | `D4` | 16 | 30 |
| `None` | `None` | 15 | 31 |

## 2. Per-Stratum Campus Profile & Top-Decile EUI vs. IQR Comparison

| Stratum | Entities (Eval) | Units | Dedup GFA (M) | Open Class C | Pooled / Unit | Top Mean | IQR Mean | Rate Ratio | MW p | Perm p (10k) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `all_408_campuses` | 697 (651) | 191,084 | 228.26 | 6,810 | 0.0356 | 0.0999 | 0.0922 | 1.08x | 0.8805 | 0.8063 |
| `public_nycha_city` | 74 (69) | 62,188 | 61.35 | 1,021 | 0.0164 | 0.0134 | 0.0636 | 0.21x | 0.1551 | 0.6288 |
| `public_nycha_trad_excl_rad` | 68 (63) | 60,447 | 60.14 | 996 | 0.0165 | 0.0134 | 0.0608 | 0.22x | 0.173 | 0.6571 |
| `coop_condo` | 278 (268) | 56,311 | 85.79 | 1,961 | 0.0348 | 0.0713 | 0.0464 | 1.54x | 0.2986 | 0.4933 |
| `private_rental` | 345 (314) | 72,585 | 81.11 | 3,828 | 0.0527 | 0.2436 | 0.1244 | 1.96x | 0.05684 | 0.0225 |
| `private_rental_market` | 265 (242) | 55,483 | 61.26 | 2,667 | 0.0481 | 0.2476 | 0.1105 | 2.24x | 0.01979 | 0.0109 |
| `private_rental_tax_exempt_x_hdfc` | 80 (72) | 17,102 | 19.85 | 1,161 | 0.0679 | 0.1257 | 0.1474 | 0.85x | 0.7253 | 0.7828 |

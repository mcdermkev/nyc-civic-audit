# Campus-Tier Jurisdiction Stratification (v2.1b)

- **Pre-Registered H3 Verdict:** **`H3_RETRACTED_JURISDICTION_ARTIFACT`**
- **Mixed-lot tie-breaks logged:** `0` (priority: `public_nycha_city > coop_condo > private_rental_tax_exempt_x_hdfc > private_rental_market`).

## 1. Live Enumeration of PLUTO `ownertype` × `bldgclass` Across 408 Campuses (Top 15)

| `ownertype` | `bldgclass` | Campus Entities | BBLs |
|---|---|---:|---:|
| `<NULL>` | `C9` | 11 | 14 |
| `<NULL>` | `D1` | 7 | 8 |
| `O` | `D3` | 6 | 9 |
| `X` | `D1` | 5 | 5 |
| `<NULL>` | `D3` | 4 | 4 |
| `<NULL>` | `R2` | 4 | 4 |
| `<NULL>` | `R4` | 4 | 4 |
| `<NULL>` | `C6` | 3 | 3 |
| `O` | `D1` | 3 | 3 |
| `X` | `D3` | 3 | 3 |
| `<NULL>` | `R3` | 2 | 2 |
| `<NULL>` | `RM` | 2 | 2 |
| `X` | `C9` | 2 | 2 |
| `<NULL>` | `C1` | 1 | 1 |
| `<NULL>` | `D0` | 1 | 1 |

## 2. Per-Stratum Campus Profile & Top-Decile EUI vs. IQR Comparison

| Stratum | Entities (Eval) | Units | Dedup GFA (M) | Open Class C | Pooled / Unit | Top Mean | IQR Mean | Rate Ratio | MW p | Perm p (10k) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `all_408_campuses` | 61 (60) | 13,236 | 13.69 | 1,352 | 0.1021 | 0.0330 | 0.0856 | 0.39x | 0.2581 | 0.3193 |
| `public_nycha_city` | 9 (9) | 4,333 | 4.85 | 33 | 0.0076 | insufficient N | — | — | — | — |
| `public_nycha_trad_excl_rad` | 9 (9) | 4,333 | 4.85 | 33 | 0.0076 | insufficient N | — | — | — | — |
| `coop_condo` | 18 (18) | 2,302 | 2.48 | 71 | 0.0308 | 0.0167 | 0.0367 | 0.45x | 0.9053 | 0.5416 |
| `private_rental` | 34 (33) | 6,601 | 6.35 | 1,248 | 0.1891 | 0.2943 | 0.0716 | 4.11x | 0.7538 | 0.1381 |
| `private_rental_market` | 23 (23) | 4,032 | 3.89 | 1,002 | 0.2485 | 0.3818 | 0.0877 | 4.35x | 0.6593 | 0.1188 |
| `private_rental_tax_exempt_x_hdfc` | 11 (10) | 2,569 | 2.47 | 246 | 0.0958 | 0.1292 | 0.0737 | 1.75x | 0.4 | 0.4024 |

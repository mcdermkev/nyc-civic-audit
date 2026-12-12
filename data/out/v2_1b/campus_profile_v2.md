# Campus-Tier Jurisdiction Stratification (v2.1b)

- **Pre-Registered H3 Verdict:** **`H3_RETRACTED_JURISDICTION_ARTIFACT`**
- **Mixed-lot tie-breaks logged:** `24` (priority: `public_nycha_city > coop_condo > private_rental_tax_exempt_x_hdfc > private_rental_market`).

## 1. Live Enumeration of PLUTO `ownertype` × `bldgclass` Across 408 Campuses (Top 15)

| `ownertype` | `bldgclass` | Campus Entities | BBLs |
|---|---|---:|---:|
| `<NULL>` | `D1` | 53 | 58 |
| `<NULL>` | `D4` | 39 | 41 |
| `<NULL>` | `D7` | 32 | 34 |
| `O` | `D3` | 32 | 51 |
| `X` | `D1` | 28 | 41 |
| `<NULL>` | `C1` | 27 | 31 |
| `<NULL>` | `C7` | 27 | 31 |
| `X` | `C1` | 22 | 29 |
| `O` | `D1` | 20 | 30 |
| `<NULL>` | `RM` | 19 | 24 |
| `X` | `D7` | 15 | 16 |
| `<NULL>` | `D3` | 13 | 14 |
| `X` | `D4` | 12 | 24 |
| `O` | `C1` | 9 | 22 |
| `X` | `D3` | 9 | 11 |

## 2. Per-Stratum Campus Profile & Top-Decile EUI vs. IQR Comparison

| Stratum | Entities (Eval) | Units | Dedup GFA (M) | Open Class C | Pooled / Unit | Top Mean | IQR Mean | Rate Ratio | MW p | Perm p (10k) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `all_408_campuses` | 408 (381) | 134,232 | 137.59 | 13,323 | 0.0993 | 0.1484 | 0.2295 | 0.65x | 0.00327 | 0.07789 |
| `public_nycha_city` | 66 (63) | 56,683 | 46.64 | 924 | 0.0163 | 0.0690 | 0.0259 | 2.66x | 0.7691 | 0.1629 |
| `public_nycha_trad_excl_rad` | 60 (57) | 55,679 | 45.61 | 884 | 0.0159 | 0.0805 | 0.0209 | 3.86x | 0.5928 | 0.1231 |
| `coop_condo` | 80 (79) | 28,827 | 34.45 | 4,352 | 0.1510 | 0.1935 | 0.1081 | 1.79x | 0.1257 | 0.3268 |
| `private_rental` | 262 (239) | 48,722 | 56.51 | 8,047 | 0.1652 | 0.2734 | 0.2960 | 0.92x | 0.9118 | 0.7312 |
| `private_rental_market` | 173 (152) | 17,951 | 19.23 | 4,242 | 0.2363 | 0.2832 | 0.3073 | 0.92x | 0.7339 | 0.7645 |
| `private_rental_tax_exempt_x_hdfc` | 89 (87) | 30,771 | 37.28 | 3,805 | 0.1237 | 0.2127 | 0.2630 | 0.81x | 0.5863 | 0.6268 |

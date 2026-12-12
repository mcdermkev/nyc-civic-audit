# Campus-Tier Jurisdiction Stratification (v2.1b)

- **Pre-Registered H3 Verdict:** **`H3_RETRACTED_JURISDICTION_ARTIFACT`**
- **Mixed-lot tie-breaks logged:** `16` (priority: `public_nycha_city > coop_condo > private_rental_tax_exempt_x_hdfc > private_rental_market`).

## 1. Live Enumeration of PLUTO `ownertype` × `bldgclass` Across 408 Campuses (Top 15)

| `ownertype` | `bldgclass` | Campus Entities | BBLs |
|---|---|---:|---:|
| `<NULL>` | `D4` | 149 | 157 |
| `<NULL>` | `C6` | 94 | 127 |
| `<NULL>` | `D1` | 59 | 63 |
| `<NULL>` | `RM` | 42 | 46 |
| `<NULL>` | `C9` | 35 | 39 |
| `<NULL>` | `C1` | 28 | 37 |
| `<NULL>` | `D3` | 14 | 18 |
| `<NULL>` | `D7` | 14 | 14 |
| `<NULL>` | `R4` | 14 | 16 |
| `X` | `D4` | 14 | 17 |
| `<NULL>` | `R2` | 10 | 20 |
| `<NULL>` | `D6` | 9 | 11 |
| `<NULL>` | `R3` | 8 | 8 |
| `O` | `D3` | 8 | 15 |
| `<NULL>` | `C7` | 7 | 7 |

## 2. Per-Stratum Campus Profile & Top-Decile EUI vs. IQR Comparison

| Stratum | Entities (Eval) | Units | Dedup GFA (M) | Open Class C | Pooled / Unit | Top Mean | IQR Mean | Rate Ratio | MW p | Perm p (10k) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `all_408_campuses` | 546 (515) | 138,553 | 157.66 | 6,538 | 0.0472 | 0.0489 | 0.0709 | 0.69x | 0.06865 | 0.3987 |
| `public_nycha_city` | 14 (13) | 16,346 | 17.15 | 70 | 0.0043 | 0.0036 | 0.0008 | 4.66x | 0.8816 | 0.2224 |
| `public_nycha_trad_excl_rad` | 13 (12) | 14,951 | 14.18 | 16 | 0.0011 | 0.0036 | 0.0007 | 4.85x | 0.8644 | 0.246 |
| `coop_condo` | 334 (322) | 84,585 | 99.33 | 3,290 | 0.0389 | 0.0467 | 0.0424 | 1.10x | 0.3332 | 0.782 |
| `private_rental` | 198 (180) | 37,622 | 41.17 | 3,178 | 0.0845 | 0.1070 | 0.1486 | 0.72x | 0.6911 | 0.5792 |
| `private_rental_market` | 176 (163) | 31,906 | 35.15 | 2,597 | 0.0814 | 0.1096 | 0.1313 | 0.83x | 0.7665 | 0.7026 |
| `private_rental_tax_exempt_x_hdfc` | 22 (17) | 5,716 | 6.02 | 581 | 0.1016 | 0.0054 | 0.2540 | 0.02x | 0.2375 | 0.317 |

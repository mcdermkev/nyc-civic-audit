# NYC Energy-Waste vs. Housing-Hazard Audit — Reporter Briefing

**One-sentence takeaway:** Across New York City's powered boroughs, pre-1940 multifamily buildings that are legally required to file Local Law 84 (LL84) energy benchmarking reports—and fail to do so—carry roughly **2x to 4x the rate of immediately hazardous (HPD Class C) violations per apartment** as median-filing peers, while among filers, high heating-energy waste tracks owner-level capital distress rather than boiler failures alone.

- **Scope & design:** Bronx (`N = 3,324` filers; `114` pre-1940 truly-delinquent non-filers) served as the **discovery borough**. Manhattan (`5,463` / `106`), Brooklyn (`3,845` / `82`), Queens (`2,086` / `35`), and Staten Island (`71` / `0`) were **untouched holdouts** run once with frozen code (`v3-citywide-replicated`).
- **Per-borough building tables:** [`reporter/`](reporter/) ([`manhattan_buildings.csv`](reporter/manhattan_buildings.csv), [`brooklyn_buildings.csv`](reporter/brooklyn_buildings.csv), [`queens_buildings.csv`](reporter/queens_buildings.csv), [`bronx_buildings.csv`](reporter/bronx_buildings.csv), [`staten_island_buildings.csv`](reporter/staten_island_buildings.csv)). Full technical report: [`data/out/v3_citywide/CITYWIDE_REPLICATION_REPORT.md`](data/out/v3_citywide/CITYWIDE_REPLICATION_REPORT.md).

---

## Headline Findings by Borough (H1 — Pre-1940 Truly-Delinquent Non-Filers vs. Median Filers)

Comparing verified `truly_delinquent` pre-1940 single-building multifamily non-filers on the DOB 2026 Covered Buildings List (after removing alias filings, active vacates/demolitions, and exempt/disputed properties) against pre-1940 interquartile-range (IQR) LL84 filers:

| Borough | Status | Delinquent Non-Filers (N) | Mean Open Class C / Unit | IQR Filers (N) | IQR Mean Class C / Unit | Rate Ratio | Mann-Whitney *p* |
|---|---|---:|---:|---:|---:|---:|---:|
| **Manhattan** | Holdout (Powered) | 106 | 0.3687 | 1,690 | 0.1086 | **3.39x** | `2.25e-14` |
| **Brooklyn** | Holdout (Powered) | 82 | 0.5252 | 1,056 | 0.2727 | **1.93x** | `1.66e-06` |
| **Queens** | Holdout (Powered) | 35 | 0.7452 | 346 | 0.1772 | **4.20x** | `0.00054` |
| **Staten Island** | Holdout (Underpowered) | 0 | N/A | 5 | 0.1139 | **N/A** | N/A |
| *Bronx* | *Discovery Ref (Excluded)* | *114* | *1.0512* | *1,143* | *0.4047* | *2.60x* | *`3.73e-11`* |

---

## Pre-Registered Scorecard (`REPLICATION_PREDICTIONS.md`)

| Hypothesis | Verdict | What Replicated by Borough |
|---|---|---|
| **H1:** Non-filers carry the highest hazard | **PASS** | Pre-1940 truly-delinquent non-filers exceed the `>= 1.5x` (`p < 0.05`) threshold in every powered holdout borough: **Manhattan 3.39x**, **Brooklyn 1.93x**, **Queens 4.20x** (Bronx discovery ref: `2.60x`). |
| **H2:** Thermal waste marks owner capital distress | **MIXED** | High thermal EUI predicts higher open Class C rates across buildings in every powered borough (owner-clustered NB2 GLM stock IRR: Manhattan `1.490`, Brooklyn `1.516`, Queens `1.616`; prospective CY2025–2026 IRR: Manhattan `1.517`, Brooklyn `1.737`, Queens `1.379`; Bronx discovery ref: `1.345` stock / `1.328` prospective). Within-owner fixed effects erase the association in Bronx (`1.089`, `p = 0.194`), Manhattan (`1.080`, `p = 0.386`), and Queens (`1.167`, `p = 0.291`), while a modest residual continuous thermal effect survives in Brooklyn (`1.190`, `p = 0.0173`, `within_sd = 0.4074`). In Manhattan, stratifying isolates `private_rental` (`1.72x` pre-1940 thermal RR; owner FE `0.978`, `p = 0.826`) from `coop_condo` (`5.29x` raw thermal RR; stock GLM `1.311`, `p = 0.075`). |
| **H3:** Campus buildings invert the pattern | **RETRACTED** | Retracted *before* holdout ingestion (`H3_RETRACTED_JURISDICTION_ARTIFACT`). The apparent reversal was NYCHA/public housing sitting outside HPD enforcement jurisdiction (Bronx NYCHA `0.016` vs private rental `0.165` Class C/unit; holdout NYCHA vs private rental: Manhattan `0.0164` vs `0.0527`, Brooklyn `0.0106` vs `0.1744`, Queens `0.0043` vs `0.0845`, Staten Island `0.0076` vs `0.1891`). |
| **H4:** Electric use is null; thermal predicts broad decay | **PASS** | Strict whole-building electric EUI shows no positive hazard signal in any powered borough (Manhattan `0.70x`, `p = 3.85e-06`; Brooklyn `0.42x`, `p = 1.57e-19`; Queens `1.62x`, `p = 0.088` null), while pre-1940 thermal EUI predicts non-thermal hazards (`plaster_ceiling`, `pest`, `doors`) in every powered borough (Manhattan `2.61x / 3.80x / 2.45x`; Brooklyn `2.14x / 1.81x / 1.45x`; Queens `2.05x / 2.20x / 1.26x`). |

---

## Methodological Bounds & Required Disclaimers

1. **Staten Island is underpowered:** With only `71` included buildings (`11` pre-1940 filers, `2` identifying owner portfolios, and `0` pre-1940 truly-delinquent non-filers), Staten Island fell below the locked cutoffs (`< 50` pre-1940 filers or `< 15` identifying owner portfolios) and was excluded from falsification counts. All `71` buildings are reported in [`reporter/staten_island_buildings.csv`](reporter/staten_island_buildings.csv).
2. **Complaint-yield omission outside the Bronx:** In the Bronx discovery audit, HPD 311 complaint-to-violation yield was `1.43x` higher in pre-1940 top-decile EUI buildings (`p = 1.05e-05`; `1.54x` after excluding `38` zero-complaint/zero-violation buildings). That complaint-yield check was **not replicated in the v3 citywide holdouts** because the 10M+ row citywide HPD complaints table was not ingested for Manhattan, Brooklyn, Queens, or Staten Island.
3. **Association, not causation:** This is an observational audit of December 2026 NYC Open Data snapshots. Failing to file LL84 paperwork and burning excess heating energy do not *cause* housing-code violations; both act as observable public markers of owner capital distress and deferred building maintenance.
4. **Statute classifier bound (RT-4):** Violation tagging (`heating`, `envelope`, `plaster_ceiling`, `pest`, `doors`, etc.) uses a deterministic rule system audited against a 150-row blind human-labeled gold set (`F1 = 0.8113`, `kappa = 0.7103` for thermal vs. non-thermal; 6-class macro-`F1 = 0.5992`, 95% CI `[0.5333, 0.6558]`).

# NYC Civic Audit — v3 Citywide Holdout Replication Report

- **Generated UTC:** `2026-12-12T21:07:53Z`
- **Holdout Scope:** Manhattan (`1`), Brooklyn (`3`), Queens (`4`), Staten Island (`5`). **Bronx (`2`) strictly excluded from holdout pools and scoring** (shown only as a side-by-side discovery reference).
- **Raw Manifest SHA-256:** `a782a117a412dc0c3137cd77bb7c475490aa75beaa11892e2fba395442985d94`
- **Frozen Classifier SHA-256 (`src/statute_classifier.py`):** `4be5d01e983675668844419a8739e7103ce4e21dfee1f474b42384b13406ba80`
- **RT-4 Documented Measurement Bound:** Thermal vs. non-thermal binary F1 = **0.8113** (`kappa = 0.7103`), 6-class macro-F1 = **0.5992** (95% CI `[0.5333, 0.6558]`, `kappa = 0.5422`).

## 1. Pre-Registered Scorecard (`REPLICATION_PREDICTIONS.md`)

| Hypothesis | Verdict | Locked Rule / Summary |
|---|---|---|
| **H1** (Non-filer delinquency) | **`PASS`** | `pre-1940` `truly_delinquent` vs IQR >= 1.5x & MW p < 0.05 in Brooklyn & Manhattan |
| **H2** (Thermal EUI attenuates within owner FE) | **`MIXED`** | Outer-borough rental (BK, QN): pooled stock & prosp IRR >= 1.20 (p<0.05), FE attenuates, `within_sd > 0.50` |
| **H3** (Campus reversal) | **`RETRACTED`** | Formally retracted pre-ingestion (`H3_RETRACTED_JURISDICTION_ARTIFACT`); jurisdiction check run below |
| **H4** (Electric null + non-thermal distress) | **`PASS`** | `whole_bldg_elec_strict` `pre-1940` RR <= 1.15 or p >= 0.05; thermal predicts `plaster_ceiling`/`pest`/`doors` |

## 2. Sample Size & Underpowered Cutoff Evaluation

Locked cutoffs: `pre1940_filers_n < 50` OR `identifying_owner_portfolios_cont < 15`.

| Borough | Included BINs | `pre-1940` Filers | ID Owner Portfolios (Cont / Bin) | Power Status |
|---|---:|---:|---:|---|
| Manhattan (`1`) | 5,463 | 3,372 | 340 / 118 | POWERED |
| Brooklyn (`3`) | 3,845 | 2,106 | 324 / 82 | POWERED |
| Queens (`4`) | 2,086 | 694 | 102 / 24 | POWERED |
| Staten Island (`5`) | 71 | 11 | 2 / 1 | **UNDERPOWERED** (excluded from falsification count) |
| *Bronx (`2`, Discovery Ref)* | *3,324* | *2,280* | *312 / 105* | *REFERENCE ONLY* |

## 3. H1 — `pre-1940` Truly-Delinquent Non-Filers vs. IQR Filers

| Borough | Delinq N | IQR N | Delinq Mean | IQR Mean | Rate Ratio | MW p |
|---|---:|---:|---:|---:|---:|---:|
| Manhattan | 106 | 1690 | 0.3687 | 0.1086 | **3.39x** | 2.245e-14 |
| Brooklyn | 82 | 1056 | 0.5252 | 0.2727 | **1.93x** | 1.658e-06 |
| Queens | 35 | 346 | 0.7452 | 0.1772 | **4.20x** | 0.0005387 |
| Staten Island (UNDERPOWERED) | 0 | 5 | N/A | 0.1139 | **N/A** | N/A |
| **4-Boro Holdout Pooled** | 223 | 3098 | 0.4853 | 0.1763 | **2.75x** | 1.276e-20 |
| *Bronx (`2`, Discovery Ref)* | *114* | *1143* | *1.0512* | *0.4047* | *2.60x* | *3.727e-11* |

## 4. H2 — Pooled NB2 GLM, Within-Owner FE QML, & Variance Decomposition

| Borough | `pre-1940` Therm RR (MW p / Perm p) | Pooled Stock IRR (Owner p) | Prosp IRR (Owner p) | Owner FE Bin IRR (p) | Owner FE Cont IRR (p) | `within_sd` (ICC) |
|---|---|---|---|---|---|---|
| Manhattan | 3.26x (1.431e-56 / 9.999e-05) | 1.490 (2.433e-05) | 1.517 (0.0001009) | 1.080 (0.3858) | 1.027 (0.3833) | 0.9487 (0.127) |
| Brooklyn | 1.76x (3.665e-11 / 9.999e-05) | 1.516 (4.292e-08) | 1.737 (5.983e-11) | 1.154 (0.166) | 1.190 (0.01732) | 0.4074 (0.232) |
| Queens | 1.59x (0.00159 / 0.0123) | 1.616 (3.927e-05) | 1.379 (0.006656) | 1.167 (0.2915) | 0.959 (0.4871) | 0.7945 (0.206) |
| Staten Island (UNDERPOWERED) | 0.57x (1 / 0.8528) | 3.517 (0.02567) | 1.894 (0.2084) | N/A (N/A) | N/A (N/A) | 0.5839 (0.000) |
| **4-Boro Holdout Pooled** | 2.19x (1.91e-50 / 9.999e-05) | 1.499 (6.724e-13) | 1.558 (1.206e-12) | 1.154 (0.009217) | 1.034 (0.2597) | 0.7710 (0.170) |
| *Bronx (`2`, Discovery Ref)* | *1.53x (5.13e-06)* | *1.345 (4.347e-05)* | *1.328 (0.0002767)* | *1.089 (0.194)* | *1.019 (0.520)* | *0.8659 (0.123)* |

### Manhattan H2 Stratification (`private_rental` vs `coop_condo`)

| Manhattan Stratum | Buildings (`pre-1940`) | `pre-1940` Therm RR (MW p) | GLM Stock IRR (p) | GLM Prosp IRR (p) | Owner FE Bin IRR (p) | `within_sd` (ICC) |
|---|---:|---|---|---|---|---|
| `private_rental` | 2,373 (1,648) | 1.72x (4.388e-12) | 1.405 (0.004436) | 1.452 (0.001488) | 0.978 (0.8262) | 0.9368 (0.127) |
| `coop_condo` | 3,050 (1,700) | 5.29x (1.504e-21) | 1.311 (0.07484) | 1.125 (0.5346) | 1.726 (0.1726) | 0.9294 (0.021) |

## 5. H3 (Retracted) — Citywide Campus Jurisdiction Stratification Sanity Check

| Scope | `public_nycha_city` Pooled/Unit | `public_nycha_trad_excl_rad` Pooled/Unit | `coop_condo` Pooled/Unit | `private_rental` Pooled/Unit (RR, MW p) | `private_rental_tax_exempt_x_hdfc` Pooled/Unit |
|---|---:|---:|---:|---|---:|
| Manhattan | 0.0164 (74) | 0.0165 (68) | 0.0348 (278) | 0.0527 (1.96x, p=0.05684) | 0.0679 (80) |
| Brooklyn | 0.0106 (92) | 0.0061 (81) | 0.0361 (223) | 0.1744 (2.28x, p=0.001034) | 0.1656 (75) |
| Queens | 0.0043 (14) | 0.0011 (13) | 0.0389 (334) | 0.0845 (0.72x, p=0.6911) | 0.1016 (22) |
| Staten Island | 0.0076 (9) | 0.0076 (9) | 0.0308 (18) | 0.1891 (4.11x, p=0.7538) | 0.0958 (11) |
| **4-Boro Holdout Pooled** | 0.0122 (189) | 0.0099 (171) | 0.0370 (853) | 0.0967 (1.60x, p=0.02365) | 0.1067 (188) |

## 6. H4 — Electric Baseload Null (`whole_bldg_elec_strict`) & Non-Thermal Capital-Distress Markers

| Borough | `whole_bldg_elec_strict` N | Elec RR (MW p) | `plaster_ceiling` RR (MW p) | `pest` RR (MW p) | `doors` RR (MW p) |
|---|---:|---|---|---|---|
| Manhattan | 2387 | 0.70x (3.849e-06) | 2.61x (6.239e-15) | 3.80x (1.19e-57) | 2.45x (7.311e-29) |
| Brooklyn | 1661 | 0.42x (1.574e-19) | 2.14x (0.0001043) | 1.81x (3.607e-08) | 1.45x (3.685e-06) |
| Queens | 549 | 1.62x (0.08805) | 2.05x (0.04187) | 2.20x (0.03326) | 1.26x (0.03357) |
| Staten Island (UNDERPOWERED) | 9 | N/A (N/A) | 0.00x (0.7518) | 3.04x (0.8407) | 21.95x (0.05448) |
| **4-Boro Holdout Pooled** | 4606 | 0.48x (2.578e-31) | 2.29x (1.429e-15) | 2.41x (2.881e-44) | 1.77x (6.297e-25) |

## 7. Frozen `statute_classifier.py` Thermal vs. Non-Thermal Breakdown (RT-4 Measurement Bound)

Classifier frozen at `SHA-256: 4be5d01e983675668844419a8739e7103ce4e21dfee1f474b42384b13406ba80` with documented RT-4 measurement bound: thermal vs. non-thermal binary F1 = **0.8113** (`kappa = 0.7103`), 6-class macro-F1 = **0.5992** (95% CI `[0.5333, 0.6558]`, `kappa = 0.5422`).

| Borough | Thermal Open C (`heating` + `envelope`) | Non-Thermal Open C | Total Open C | Thermal Share | `pre-1940` Thermal-C RR (MW p) | `pre-1940` Non-Thermal-C RR (MW p) |
|---|---:|---:|---:|---:|---|---|
| Manhattan | 23,939 | 82,093 | 106,032 | 0.226 | 2.93x (3.19e-25) | 3.33x (1.381e-55) |
| Brooklyn | 53,405 | 172,995 | 226,400 | 0.236 | 1.73x (5.871e-06) | 1.77x (5.259e-11) |
| Queens | 20,564 | 64,758 | 85,322 | 0.241 | 1.36x (0.2934) | 1.62x (0.001908) |
| Staten Island (UNDERPOWERED) | 2,384 | 6,616 | 9,000 | 0.265 | 0.00x (0.2854) | 1.07x (1) |
| **4-Boro Holdout Pooled** | 100,292 | 326,462 | 426,754 | 0.235 | N/A | N/A |
| *Bronx (`2`, Discovery Ref)* | *33,765* | *141,161* | *174,926* | *0.193* | *N/A* | *N/A* |

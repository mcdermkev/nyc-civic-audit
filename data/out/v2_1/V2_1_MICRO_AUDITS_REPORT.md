# NYC Civic Audit — v2.1 Micro-Audits Synthesis Report

- **Generated UTC:** `2026-12-12T01:41:57Z`
- **Git Branch / Commit:** `feat/v2-1-micro-audits` @ `963b76ed339c06745f1d1f95901f1119e8e0f6a4` (v1: `a1a6d375204f0bb5f369beee7066c78025f02d5c`, v2: `963b76ed339c06745f1d1f95901f1119e8e0f6a4`)

## 1. RT-2b Within-Owner Conditional Poisson FE (Wooldridge 1999 QML)

- **Binary `top_decile_thermal_eui` (`pre-1940` stock):** `105` portfolios / `1019` buildings / `23,179` events -> **IRR = 1.089** (QML 95% CI `0.957–1.240`, `p = 0.194`, 1k boot `0.942–1.229`).
- **Binary `top_decile_thermal_eui` (`pre-1940` CY2025–26 incidence):** `103` portfolios -> **IRR = 1.123** (QML `p = 0.1307`, boot `0.948–1.293`).
- **Continuous `log(thermal_eui)` (`pre-1940` stock):** `312` portfolios / `1887` buildings -> **IRR per +1 log unit = 1.019** (QML `p = 0.5203`, boot `0.964–1.089`).

## 2. RT-1b Non-Filer Delinquency Verification

- **Reconciliation:** `473` (single-bldg MF) + `1802` (campus) + `159` (other) = `2,434`.
- **`pre-1940` `truly_delinquent` ONLY (`n=114`):** mean = **1.0512** open Class C/unit vs IQR filers `0.3924` (**RR = 2.60x**, MW `p = 3.727e-11`).

## 3. RT-3b Electric Metering Subset & Non-Thermal Decomposition

- **Verified whole-building electricity (`whole_bldg_elec_strict`, `n_pre1940=1606`):** `pre-1940` electric RR = **0.85x** (MW `p = 0.2636`).

## 4. Campus-Tier Profile (Zero Double-Counting)

- **1,157 raw rows -> 408 unique campus entities (2,224 BINs):** deduplicated GFA = **137.59M sq ft**, units = **134,232**, BIN-summed open Class C = **13,323** (pooled = **0.0993**/unit).
- Campus top-decile EUI vs IQR peers: **RR = 0.65x** (MW `p = 0.00327`).

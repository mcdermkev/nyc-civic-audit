# NYC Civic Audit — v2.1b Closing Checks Report

- **Generated UTC:** `2026-12-12T16:09:15Z`
- **Git Branch / Commit:** `feat/v2-1b-closing-checks` @ `2c7fa730d9406c33bd6688da11f208f08d1cbcd7` (v1: `a1a6d375204f0bb5f369beee7066c78025f02d5c`, v2: `963b76ed339c06745f1d1f95901f1119e8e0f6a4`)

## 1. Campus Jurisdiction Stratification (H3 Evaluation)

- **Pre-registered H3 Verdict:** **`H3_RETRACTED_JURISDICTION_ARTIFACT`**
- **`public_nycha_city` (`n=66`):** 56,683 units, 924 open Class C (pooled = **0.0163**/unit).
- **`coop_condo` (`n=80`):** 28,827 units, 4,352 open Class C (pooled = **0.1510**/unit), top vs IQR RR = **1.79x** (MW `p = 0.1257`).
- **`private_rental` (`n=262`):** 48,722 units, 8,047 open Class C (pooled = **0.1652**/unit), top vs IQR RR = **0.92x** (MW `p = 0.9118`, perm `p = 0.7312`).

## 2. Within-Owner Variance & Ops Cross-Owner Sanity

- **`312` identifying `pre-1940` owner portfolios (`1,887` buildings):** `between_sd = 0.3243`, `within_sd = 0.8659`, **ICC = 0.123** (**87.7%** within-portfolio variance share).
- **`74` identifying `pre-1940` ops portfolios:** **27 / 74 (36.5%)** span `>= 2` distinct `owner_cluster_id`s (median = 1.0, max = 58).

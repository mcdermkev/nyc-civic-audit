# NYC Civic Audit — v2 Red-Team Protocol Synthesis Report

- **Generated UTC:** `2026-12-12T01:20:22Z`
- **Git Branch / Commit:** `feat/v2-red-team` @ `a1a6d375204f0bb5f369beee7066c78025f02d5c` (v1 anchor: `a1a6d375204f0bb5f369beee7066c78025f02d5c`)
- **v1 Raw Manifest SHA-256:** `13e849c163aa2e21f3a662d958db902456ff92479983b68c406447198b9a26ed`
- **v2 Raw Manifest SHA-256:** `5063b0b8d410cd65c3dfc8e65e3498c54c8e13aa142e5e437bf2edf300f07c29`

## Kill / Pivot Criteria Evaluation (`RED_TEAM_PROTOCOL.md`)

| Criterion | Observed Result | Triggered? |
|---|---|---|
| 1. Non-filers dominate hazard rates | Non-filer vs IQR mean: 0.3624 vs 0.3354 (p=1.175e-29) | **YES** |
| 2. Effect dies under portfolio clustering | Pooled IRR=1.345, owner-cluster p=4.347e-05; pre-1940 IRR=1.302, owner-cluster p=0.0009509 | **NO** |
| 3. Electric load correlates as strongly as thermal (pre-1940) | Thermal RR=1.53x (p=4.031e-06) vs Electric RR=0.97x (p=0.8698) | **NO** |
| 4. >25% apparent top-decile outliers are data/structure defects | Structural campus=35.8%; non-campus meter/GFA defects=2.4% (combined=36.3%) | **YES (structural)** / **NO (meter-only)** |
| 5. Poison-pill suite finds a silent-pass fault | Verified via `tests/test_poison_pills.py` (6/6 faults blocked) | **NO (all blocked)** |

## Summary Across RT-1, RT-2, RT-3, RT-4

- **RT-1 (Non-Filers & Complaint Yield):** 2,434 CBL LL84 non-filer BINs; 38 unobserved audit BINs.
- **RT-2 (Portfolio Clustering):** 1061 owner clusters ($G^*=228.6$); 1,000-draw owner-cluster bootstrap IRR CI = [1.164, 1.542].
- **RT-3 (Physics & Prospective Incidence):** Prospective CY2025–2026 Class C incidence (97,606 events) owner-clustered IRR = 1.328 (p=0.0002767).
- **RT-4 (Statute Classifier & Blind Gold Set):** 898,327 Bronx Class C violations classified deterministically; 150-row blind gold set exported to `gold_set_150_unlabeled.csv`.

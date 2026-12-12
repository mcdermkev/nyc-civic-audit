# RT-2 Portfolio Clustering & Negative Binomial GLM Report

## 1. Entity Resolution & Blacklist Summary

- Audit buildings: **5,463** (HPD-registered: **5,356**)
- Blacklisted high-degree / PO-Box / registered-agent addresses: **557**
- Ambiguous multi-entity registrations quarantined: **0**

## 2. Negative Binomial GLM (`open_class_c ~ top_decile_eui + era + nta + unit_band + cbl_pathway`, `offset=log(unitsres)`)

| Model | N | Poisson Disp | NB2 alpha | Owner Clusters (G / G*) | Ops Clusters (G / G*) | IRR (95% CI) Std | Owner-Cluster p | Ops-Cluster p | Owner Boot 95% CI (1k) |
|---|---:|---:|---:|---|---|---|---:|---:|---|
| **Pooled (all eras)** | 5,463 | 14.81 | 1.592 | 2857 / 368.2 | 947 / 3.2 | 1.490 (1.311–1.694) | 2.433e-05 | 4.344e-06 | 1.218–1.781 |
| **pre-1940 only** | 3,372 | 14.68 | 1.367 | 1835 / 331.4 | 653 / 3.4 | 1.310 (1.128–1.521) | 0.001735 | 0.0004478 | 1.090–1.545 |

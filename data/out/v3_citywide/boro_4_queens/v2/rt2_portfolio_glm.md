# RT-2 Portfolio Clustering & Negative Binomial GLM Report

## 1. Entity Resolution & Blacklist Summary

- Audit buildings: **2,086** (HPD-registered: **2,023**)
- Blacklisted high-degree / PO-Box / registered-agent addresses: **371**
- Ambiguous multi-entity registrations quarantined: **0**

## 2. Negative Binomial GLM (`open_class_c ~ top_decile_eui + era + nta + unit_band + cbl_pathway`, `offset=log(unitsres)`)

| Model | N | Poisson Disp | NB2 alpha | Owner Clusters (G / G*) | Ops Clusters (G / G*) | IRR (95% CI) Std | Owner-Cluster p | Ops-Cluster p | Owner Boot 95% CI (1k) |
|---|---:|---:|---:|---|---|---|---:|---:|---|
| **Pooled (all eras)** | 2,086 | 20.73 | 1.940 | 1033 / 285.6 | 665 / 140.3 | 1.616 (1.309–1.996) | 3.927e-05 | 8.911e-05 | 1.231–2.053 |
| **pre-1940 only** | 694 | 23.38 | 1.775 | 376 / 119.2 | 285 / 90.3 | 1.234 (0.866–1.758) | 0.2432 | 0.2362 | 0.869–1.877 |

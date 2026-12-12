# RT-2 Portfolio Clustering & Negative Binomial GLM Report

## 1. Entity Resolution & Blacklist Summary

- Audit buildings: **3,845** (HPD-registered: **3,725**)
- Blacklisted high-degree / PO-Box / registered-agent addresses: **863**
- Ambiguous multi-entity registrations quarantined: **0**

## 2. Negative Binomial GLM (`open_class_c ~ top_decile_eui + era + nta + unit_band + cbl_pathway`, `offset=log(unitsres)`)

| Model | N | Poisson Disp | NB2 alpha | Owner Clusters (G / G*) | Ops Clusters (G / G*) | IRR (95% CI) Std | Owner-Cluster p | Ops-Cluster p | Owner Boot 95% CI (1k) |
|---|---:|---:|---:|---|---|---|---:|---:|---|
| **Pooled (all eras)** | 3,845 | 19.96 | 1.294 | 1820 / 627.0 | 1391 / 260.9 | 1.516 (1.331–1.728) | 4.292e-08 | 2.232e-07 | 1.303–1.772 |
| **pre-1940 only** | 2,106 | 21.88 | 1.265 | 1002 / 403.4 | 870 / 248.6 | 1.421 (1.198–1.686) | 0.0001169 | 7.096e-05 | 1.172–1.736 |

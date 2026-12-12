# RT-2 Portfolio Clustering & Negative Binomial GLM Report

## 1. Entity Resolution & Blacklist Summary

- Audit buildings: **71** (HPD-registered: **66**)
- Blacklisted high-degree / PO-Box / registered-agent addresses: **39**
- Ambiguous multi-entity registrations quarantined: **0**

## 2. Negative Binomial GLM (`open_class_c ~ top_decile_eui + era + nta + unit_band + cbl_pathway`, `offset=log(unitsres)`)

| Model | N | Poisson Disp | NB2 alpha | Owner Clusters (G / G*) | Ops Clusters (G / G*) | IRR (95% CI) Std | Owner-Cluster p | Ops-Cluster p | Owner Boot 95% CI (1k) |
|---|---:|---:|---:|---|---|---|---:|---:|---|
| **Pooled (all eras)** | 71 | 18.64 | 1.180 | 47 / 30.9 | 45 / 27.9 | 3.517 (1.366–9.055) | 0.02567 | 0.0226 | 0.671–12.508 |
| **pre-1940 only** | 11 | 15.68 | 0.484 | 9 / 8.1 | 8 / 7.1 | 1.536 (0.218–10.822) | 0.2002 | 0.2399 | 0.041–4315657194.841 |

# RT-2 Portfolio Clustering & Negative Binomial GLM Report

## 1. Entity Resolution & Blacklist Summary

- Audit buildings: **3,324** (HPD-registered: **3,271**)
- Blacklisted high-degree / PO-Box / registered-agent addresses: **361**
- Ambiguous multi-entity registrations quarantined: **0**

## 2. Negative Binomial GLM (`open_class_c ~ top_decile_eui + era + nta + unit_band + cbl_pathway`, `offset=log(unitsres)`)

| Model | N | Poisson Disp | NB2 alpha | Owner Clusters (G / G*) | Ops Clusters (G / G*) | IRR (95% CI) Std | Owner-Cluster p | Ops-Cluster p | Owner Boot 95% CI (1k) |
|---|---:|---:|---:|---|---|---|---:|---:|---|
| **Pooled (all eras)** | 3,324 | 35.66 | 1.500 | 1061 / 228.6 | 858 / 62.2 | 1.345 (1.162–1.556) | 4.347e-05 | 0.0004444 | 1.164–1.542 |
| **pre-1940 only** | 2,280 | 32.53 | 1.336 | 694 / 175.0 | 613 / 51.0 | 1.302 (1.104–1.536) | 0.0009509 | 0.003992 | 1.099–1.516 |

# RT-2b Within-Owner & Within-Ops Conditional Poisson Fixed Effects (Wooldridge 1999 QML)

- **Estimator:** Exact Conditional Poisson FE QML (never FE Negative Binomial; never naive MLE SEs) with portfolio-clustered sandwich SEs and 1,000-draw cluster bootstrap (`seed=42`).
- **Pre-1940 `thermal_eui` P90 cutoff:** **93.30 kBtu/ft²** (median-to-P90 log jump = `0.352`).

| Spec | Portfolios (G) | Buildings | Events | FE IRR (QML 95% CI) | QML p | Boot 95% CI (1k) | Pooled IRR (p) |
|---|---:|---:|---:|---|---:|---|---|
| `pre1940_owner_binary_stock_fullctrl` | 82 | 477 | 9,239 | **1.154** (0.942–1.412) | 0.166 | 0.936–1.437 | 1.578 (4.799e-06) |
| `pre1940_owner_binary_stock_unitonly` | 82 | 477 | 9,239 | **1.212** (1.001–1.467) | 0.0487 | 1.026–1.493 | 1.749 (1.065e-07) |
| `pre1940_owner_logtherm_stock_fullctrl` | 324 | 1369 | 20,665 | **1.190** (1.031–1.373) | 0.01732 | 1.041–1.465 | 1.500 (0.000862) |
| `pre1940_owner_binary_prosp_fullctrl` | 82 | 478 | 15,942 | **1.247** (0.970–1.603) | 0.08567 | 0.922–1.644 | 1.834 (2.002e-06) |
| `pre1940_owner_binary_prosp_unitonly` | 82 | 478 | 15,942 | **1.250** (0.910–1.717) | 0.1676 | 0.934–1.790 | 2.069 (1.288e-06) |
| `pre1940_owner_logtherm_prosp_fullctrl` | 327 | 1375 | 33,024 | **1.148** (0.967–1.361) | 0.114 | 0.983–1.444 | 1.781 (0.0003526) |
| `pre1940_ops_binary_stock_fullctrl` | 80 | 669 | 10,204 | **1.187** (0.955–1.474) | 0.1219 | 0.958–1.547 | 1.578 (8.161e-06) |
| `pre1940_ops_binary_stock_unitonly` | 80 | 669 | 10,204 | **1.238** (0.997–1.536) | 0.05278 | 1.021–1.571 | 1.749 (4.541e-07) |
| `pre1940_ops_logtherm_stock_fullctrl` | 281 | 1453 | 20,360 | **1.225** (1.040–1.442) | 0.01498 | 1.061–1.526 | 1.500 (0.00112) |
| `pre1940_ops_binary_prosp_fullctrl` | 80 | 670 | 16,854 | **1.150** (0.915–1.447) | 0.2305 | 0.892–1.472 | 1.834 (4.247e-06) |
| `pre1940_ops_binary_prosp_unitonly` | 80 | 670 | 16,854 | **1.196** (0.874–1.636) | 0.264 | 0.885–1.711 | 2.069 (3.019e-06) |
| `pre1940_ops_logtherm_prosp_fullctrl` | 284 | 1455 | 30,999 | **1.164** (0.990–1.369) | 0.06586 | 0.991–1.457 | 1.781 (0.0005421) |
| `all_eras_owner_binary_stock` | 129 | 875 | 14,855 | **1.273** (1.134–1.428) | 3.985e-05 | 1.090–1.422 | 1.584 (1.286e-08) |
| `all_eras_owner_logtherm_stock` | 481 | 2320 | 29,086 | **1.272** (1.120–1.445) | 0.0002119 | 1.128–1.476 | 1.428 (1.524e-06) |

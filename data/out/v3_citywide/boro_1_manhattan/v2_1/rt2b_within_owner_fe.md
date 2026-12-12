# RT-2b Within-Owner & Within-Ops Conditional Poisson Fixed Effects (Wooldridge 1999 QML)

- **Estimator:** Exact Conditional Poisson FE QML (never FE Negative Binomial; never naive MLE SEs) with portfolio-clustered sandwich SEs and 1,000-draw cluster bootstrap (`seed=42`).
- **Pre-1940 `thermal_eui` P90 cutoff:** **88.23 kBtu/ft²** (median-to-P90 log jump = `0.511`).

| Spec | Portfolios (G) | Buildings | Events | FE IRR (QML 95% CI) | QML p | Boot 95% CI (1k) | Pooled IRR (p) |
|---|---:|---:|---:|---|---:|---|---|
| `pre1940_owner_binary_stock_fullctrl` | 118 | 1023 | 9,602 | **1.080** (0.907–1.286) | 0.3858 | 0.889–1.294 | 1.364 (0.0001431) |
| `pre1940_owner_binary_stock_unitonly` | 118 | 1023 | 9,602 | **1.127** (0.932–1.363) | 0.2188 | 0.921–1.365 | 2.349 (8.607e-20) |
| `pre1940_owner_logtherm_stock_fullctrl` | 340 | 1771 | 15,306 | **1.027** (0.967–1.090) | 0.3833 | 0.967–1.095 | 1.037 (0.3791) |
| `pre1940_owner_binary_prosp_fullctrl` | 117 | 1022 | 15,034 | **1.130** (0.901–1.418) | 0.2886 | 0.896–1.423 | 1.479 (0.0001308) |
| `pre1940_owner_binary_prosp_unitonly` | 117 | 1022 | 15,034 | **1.163** (0.920–1.471) | 0.2068 | 0.913–1.474 | 2.799 (8.39e-20) |
| `pre1940_owner_logtherm_prosp_fullctrl` | 312 | 1648 | 21,993 | **1.016** (0.948–1.088) | 0.6592 | 0.945–1.097 | 1.054 (0.2608) |
| `pre1940_ops_binary_stock_fullctrl` | 78 | 2472 | 14,629 | **1.272** (0.975–1.661) | 0.07629 | 0.844–1.510 | 1.364 (0.000675) |
| `pre1940_ops_binary_stock_unitonly` | 78 | 2472 | 14,629 | **1.880** (0.890–3.973) | 0.09805 | 0.855–3.017 | 2.349 (0.0007318) |
| `pre1940_ops_logtherm_stock_fullctrl` | 184 | 2845 | 17,937 | **1.019** (0.956–1.086) | 0.5589 | 0.932–1.085 | 1.037 (0.309) |
| `pre1940_ops_binary_prosp_fullctrl` | 79 | 2478 | 18,949 | **1.285** (1.017–1.624) | 0.03564 | 0.924–1.538 | 1.479 (8.745e-06) |
| `pre1940_ops_binary_prosp_unitonly` | 79 | 2478 | 18,949 | **1.799** (0.853–3.793) | 0.123 | 0.862–3.068 | 2.799 (2.768e-05) |
| `pre1940_ops_logtherm_prosp_fullctrl` | 187 | 2863 | 23,269 | **1.037** (0.948–1.135) | 0.4225 | 0.919–1.129 | 1.054 (0.3079) |
| `all_eras_owner_binary_stock` | 186 | 1619 | 13,439 | **1.057** (0.885–1.261) | 0.5413 | 0.871–1.251 | 1.311 (0.0002612) |
| `all_eras_owner_logtherm_stock` | 478 | 2809 | 19,577 | **1.031** (0.974–1.091) | 0.2977 | 0.978–1.093 | 1.073 (0.09649) |

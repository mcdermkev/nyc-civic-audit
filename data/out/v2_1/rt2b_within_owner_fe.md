# RT-2b Within-Owner & Within-Ops Conditional Poisson Fixed Effects (Wooldridge 1999 QML)

- **Estimator:** Exact Conditional Poisson FE QML (never FE Negative Binomial; never naive MLE SEs) with portfolio-clustered sandwich SEs and 1,000-draw cluster bootstrap (`seed=42`).
- **Pre-1940 `thermal_eui` P90 cutoff:** **99.51 kBtu/ft²** (median-to-P90 log jump = `0.353`).

| Spec | Portfolios (G) | Buildings | Events | FE IRR (QML 95% CI) | QML p | Boot 95% CI (1k) | Pooled IRR (p) |
|---|---:|---:|---:|---|---:|---|---|
| `pre1940_owner_binary_stock_fullctrl` | 105 | 1019 | 23,179 | **1.089** (0.957–1.240) | 0.194 | 0.942–1.229 | 1.292 (0.0009215) |
| `pre1940_owner_binary_stock_unitonly` | 105 | 1019 | 23,179 | **1.122** (0.978–1.288) | 0.1013 | 0.970–1.288 | 1.328 (0.0005303) |
| `pre1940_owner_logtherm_stock_fullctrl` | 312 | 1887 | 41,167 | **1.019** (0.961–1.081) | 0.5203 | 0.964–1.089 | 0.956 (0.3722) |
| `pre1940_owner_binary_prosp_fullctrl` | 103 | 1013 | 35,989 | **1.123** (0.966–1.306) | 0.1307 | 0.948–1.293 | 1.297 (0.001697) |
| `pre1940_owner_binary_prosp_unitonly` | 103 | 1013 | 35,989 | **1.143** (0.973–1.341) | 0.1029 | 0.967–1.321 | 1.346 (0.0009384) |
| `pre1940_owner_logtherm_prosp_fullctrl` | 309 | 1880 | 61,379 | **1.044** (0.978–1.114) | 0.1984 | 0.980–1.128 | 1.034 (0.3772) |
| `pre1940_ops_binary_stock_fullctrl` | 74 | 1116 | 25,110 | **1.346** (1.101–1.646) | 0.003797 | 1.076–1.645 | 1.292 (0.00202) |
| `pre1940_ops_binary_stock_unitonly` | 74 | 1116 | 25,110 | **1.424** (1.158–1.750) | 0.0007996 | 1.154–1.707 | 1.328 (0.001066) |
| `pre1940_ops_logtherm_stock_fullctrl` | 254 | 1909 | 41,995 | **1.012** (0.928–1.103) | 0.7894 | 0.936–1.111 | 0.956 (0.3777) |
| `pre1940_ops_binary_prosp_fullctrl` | 72 | 1110 | 38,837 | **1.231** (1.077–1.407) | 0.002349 | 1.066–1.418 | 1.297 (0.002196) |
| `pre1940_ops_binary_prosp_unitonly` | 72 | 1110 | 38,837 | **1.293** (1.079–1.551) | 0.005457 | 1.079–1.558 | 1.346 (0.001535) |
| `pre1940_ops_logtherm_prosp_fullctrl` | 250 | 1900 | 62,460 | **1.052** (1.001–1.107) | 0.04731 | 0.995–1.109 | 1.034 (0.3515) |
| `all_eras_owner_binary_stock` | 130 | 1392 | 28,523 | **1.267** (1.096–1.464) | 0.001386 | 1.079–1.465 | 1.361 (0.0001027) |
| `all_eras_owner_logtherm_stock` | 413 | 2640 | 51,521 | **1.020** (0.968–1.074) | 0.4686 | 0.966–1.078 | 0.986 (0.7754) |

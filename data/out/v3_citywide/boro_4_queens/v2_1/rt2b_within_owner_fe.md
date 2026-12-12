# RT-2b Within-Owner & Within-Ops Conditional Poisson Fixed Effects (Wooldridge 1999 QML)

- **Estimator:** Exact Conditional Poisson FE QML (never FE Negative Binomial; never naive MLE SEs) with portfolio-clustered sandwich SEs and 1,000-draw cluster bootstrap (`seed=42`).
- **Pre-1940 `thermal_eui` P90 cutoff:** **93.20 kBtu/ft²** (median-to-P90 log jump = `0.355`).

| Spec | Portfolios (G) | Buildings | Events | FE IRR (QML 95% CI) | QML p | Boot 95% CI (1k) | Pooled IRR (p) |
|---|---:|---:|---:|---|---:|---|---|
| `pre1940_owner_binary_stock_fullctrl` | 24 | 127 | 2,070 | **1.167** (0.876–1.555) | 0.2915 | 0.887–2.355 | 1.546 (0.01897) |
| `pre1940_owner_binary_stock_unitonly` | 24 | 127 | 2,070 | **1.089** (0.754–1.573) | 0.6486 | 0.766–2.016 | 1.626 (0.00798) |
| `pre1940_owner_logtherm_stock_fullctrl` | 102 | 399 | 5,004 | **0.959** (0.854–1.078) | 0.4871 | 0.869–1.666 | 1.090 (0.6047) |
| `pre1940_owner_binary_prosp_fullctrl` | 24 | 130 | 3,485 | **1.566** (1.048–2.341) | 0.02879 | 1.067–2.132 | 1.422 (0.07786) |
| `pre1940_owner_binary_prosp_unitonly` | 24 | 130 | 3,485 | **1.683** (1.015–2.789) | 0.04357 | 0.987–2.313 | 1.453 (0.05186) |
| `pre1940_owner_logtherm_prosp_fullctrl` | 106 | 414 | 7,153 | **1.258** (1.029–1.538) | 0.02505 | 0.880–1.471 | 1.406 (0.0525) |
| `pre1940_ops_binary_stock_fullctrl` | 28 | 187 | 2,662 | **1.216** (0.874–1.693) | 0.2458 | 0.781–1.969 | 1.546 (0.01411) |
| `pre1940_ops_binary_stock_unitonly` | 28 | 187 | 2,662 | **1.235** (0.912–1.674) | 0.1728 | 0.890–1.798 | 1.626 (0.007186) |
| `pre1940_ops_logtherm_stock_fullctrl` | 108 | 496 | 5,746 | **1.033** (0.831–1.284) | 0.771 | 0.910–1.888 | 1.090 (0.603) |
| `pre1940_ops_binary_prosp_fullctrl` | 29 | 192 | 4,246 | **1.521** (1.012–2.286) | 0.04367 | 0.685–2.074 | 1.422 (0.0728) |
| `pre1940_ops_binary_prosp_unitonly` | 29 | 192 | 4,246 | **1.553** (0.935–2.580) | 0.08893 | 0.826–2.229 | 1.453 (0.05046) |
| `pre1940_ops_logtherm_prosp_fullctrl` | 111 | 509 | 7,828 | **1.271** (1.028–1.571) | 0.02685 | 0.862–1.485 | 1.406 (0.0528) |
| `all_eras_owner_binary_stock` | 66 | 488 | 6,409 | **1.163** (0.899–1.507) | 0.2507 | 0.897–1.581 | 1.697 (6.604e-06) |
| `all_eras_owner_logtherm_stock` | 245 | 1219 | 11,605 | **0.972** (0.857–1.103) | 0.6623 | 0.883–1.244 | 1.066 (0.483) |

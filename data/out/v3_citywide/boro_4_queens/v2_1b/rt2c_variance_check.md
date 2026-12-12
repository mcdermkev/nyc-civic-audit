# RT-2c Within-Owner Variance Decomposition & Ops Cross-Owner Check

## 1. Variance Decomposition of `log(thermal_eui)` (`pre-1940` Identifying Portfolios)

| Cohort | Portfolios (G) | Buildings (N) | Between SD | Within SD | ICC | Within-Portfolio Var Share | Median Within Log-Range |
|---|---:|---:|---:|---:|---:|---:|---:|
| `owner_312_identifying_cont` | 102 | 399 | 0.4052 | 0.7945 | 0.206 | 79.4% | 0.344 |
| `owner_105_identifying_bin` | 24 | 127 | 0.0000 | 0.7072 | 0.000 | 100.0% | 0.455 |
| `ops_254_identifying_cont` | 108 | 496 | 0.3750 | 0.7455 | 0.202 | 79.8% | 0.372 |
| `ops_74_identifying_bin` | 28 | 187 | 0.0000 | 0.6821 | 0.000 | 100.0% | 0.635 |

## 2. Distinct `owner_cluster_id`s per `ops_cluster_id` (74 Identifying Pre-1940 Ops Portfolios)

- Ops portfolios spanning `>= 2` distinct owner clusters: **13 / 28 (46.4%)**
- Ops portfolios with cross-owner contrast between top-decile and non-top buildings: **13 / 28 (46.4%)**
- Distinct owners per ops portfolio: median = **1.0**, mean = **2.32**, P75 = **3.0**, P90 = **5.0**, max = **11**.

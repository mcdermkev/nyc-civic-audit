# RT-2c Within-Owner Variance Decomposition & Ops Cross-Owner Check

## 1. Variance Decomposition of `log(thermal_eui)` (`pre-1940` Identifying Portfolios)

| Cohort | Portfolios (G) | Buildings (N) | Between SD | Within SD | ICC | Within-Portfolio Var Share | Median Within Log-Range |
|---|---:|---:|---:|---:|---:|---:|---:|
| `owner_312_identifying_cont` | 324 | 1,369 | 0.2238 | 0.4074 | 0.232 | 76.8% | 0.362 |
| `owner_105_identifying_bin` | 82 | 477 | 0.0449 | 0.4945 | 0.008 | 99.2% | 0.580 |
| `ops_254_identifying_cont` | 281 | 1,453 | 0.2521 | 0.4775 | 0.218 | 78.2% | 0.412 |
| `ops_74_identifying_bin` | 80 | 669 | 0.1968 | 0.5604 | 0.110 | 89.0% | 0.678 |

## 2. Distinct `owner_cluster_id`s per `ops_cluster_id` (74 Identifying Pre-1940 Ops Portfolios)

- Ops portfolios spanning `>= 2` distinct owner clusters: **43 / 80 (53.8%)**
- Ops portfolios with cross-owner contrast between top-decile and non-top buildings: **42 / 80 (52.5%)**
- Distinct owners per ops portfolio: median = **2.0**, mean = **3.30**, P75 = **3.0**, P90 = **5.0**, max = **45**.

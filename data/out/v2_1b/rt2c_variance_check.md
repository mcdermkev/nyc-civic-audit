# RT-2c Within-Owner Variance Decomposition & Ops Cross-Owner Check

## 1. Variance Decomposition of `log(thermal_eui)` (`pre-1940` Identifying Portfolios)

| Cohort | Portfolios (G) | Buildings (N) | Between SD | Within SD | ICC | Within-Portfolio Var Share | Median Within Log-Range |
|---|---:|---:|---:|---:|---:|---:|---:|
| `owner_312_identifying_cont` | 312 | 1,887 | 0.3243 | 0.8659 | 0.123 | 87.7% | 0.503 |
| `owner_105_identifying_bin` | 105 | 1,019 | 0.0896 | 0.8645 | 0.011 | 98.9% | 0.995 |
| `ops_254_identifying_cont` | 254 | 1,909 | 0.3072 | 0.9338 | 0.098 | 90.2% | 0.593 |
| `ops_74_identifying_bin` | 74 | 1,116 | 0.0000 | 0.9690 | 0.000 | 100.0% | 1.735 |

## 2. Distinct `owner_cluster_id`s per `ops_cluster_id` (74 Identifying Pre-1940 Ops Portfolios)

- Ops portfolios spanning `>= 2` distinct owner clusters: **27 / 74 (36.5%)**
- Ops portfolios with cross-owner contrast between top-decile and non-top buildings: **26 / 74 (35.1%)**
- Distinct owners per ops portfolio: median = **1.0**, mean = **3.31**, P75 = **2.0**, P90 = **4.0**, max = **58**.

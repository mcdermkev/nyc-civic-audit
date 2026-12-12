# RT-2c Within-Owner Variance Decomposition & Ops Cross-Owner Check

## 1. Variance Decomposition of `log(thermal_eui)` (`pre-1940` Identifying Portfolios)

| Cohort | Portfolios (G) | Buildings (N) | Between SD | Within SD | ICC | Within-Portfolio Var Share | Median Within Log-Range |
|---|---:|---:|---:|---:|---:|---:|---:|
| `owner_312_identifying_cont` | 340 | 1,771 | 0.3616 | 0.9487 | 0.127 | 87.3% | 0.766 |
| `owner_105_identifying_bin` | 118 | 1,023 | 0.3731 | 0.9795 | 0.127 | 87.3% | 1.474 |
| `ops_254_identifying_cont` | 184 | 2,845 | 0.2370 | 1.0062 | 0.053 | 94.7% | 0.942 |
| `ops_74_identifying_bin` | 78 | 2,472 | 0.2634 | 1.0238 | 0.062 | 93.8% | 1.889 |

## 2. Distinct `owner_cluster_id`s per `ops_cluster_id` (74 Identifying Pre-1940 Ops Portfolios)

- Ops portfolios spanning `>= 2` distinct owner clusters: **31 / 78 (39.7%)**
- Ops portfolios with cross-owner contrast between top-decile and non-top buildings: **30 / 78 (38.5%)**
- Distinct owners per ops portfolio: median = **1.0**, mean = **17.14**, P75 = **2.0**, P90 = **4.3**, max = **1175**.

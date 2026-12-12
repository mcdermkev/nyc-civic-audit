# RT-3b Electric Metering Subset & Non-Thermal Hazard Composition

## 1. Zero-Assumption Enumeration of LL84 Electric/Energy Meter Fields (N = 3,324 Audit BINs)

| `metered_areas_energy` | `estimated_data_flag` | `agg_elec_meters` | `<12m` | `gaps` | `no_meters` | Buildings | Median Elec EUI |
|---|---|---|---|---|---|---:|---:|
| `Whole Property` | `No` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 1,611 | 12.77 |
| `Whole Property` | `Yes` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 455 | 17.82 |
| `<NULL>` | `No` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 17 | 13.67 |
| `<NULL>` | `Yes` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 3 | 20.01 |

## 2. Whole-Building Electricity Subset Rule (Stated Before Results)

- **Primary verified whole-building rule (`whole_bldg_elec_strict`):** `metered_areas_energy == 'Whole Property' AND electric_eui_2024 > 0 AND estimated_data_flag_elec == 'No' AND alert_lt_12m == 'Ok' AND alert_gaps == 'Ok' AND alert_no_meters == 'Ok'`

| Subset | Era | N Total | Top Mean / Unit | IQR Mean / Unit | Rate Ratio | MW p | Perm p (10k) |
|---|---|---:|---:|---:|---:|---:|---:|
| `full_sample` | `all_eras` | 2086 | 0.0681 | 0.1377 | 0.49x | 4.458e-16 | 0.0002 |
| `full_sample` | `pre1940` | 694 | 0.1676 | 0.1872 | 0.90x | 0.5635 | 0.6197 |
| `whole_bldg_incl_estimated` | `all_eras` | 2065 | 0.0679 | 0.1375 | 0.49x | 3.05e-16 | 0.0002 |
| `whole_bldg_incl_estimated` | `pre1940` | 687 | 0.1661 | 0.1887 | 0.88x | 0.4412 | 0.5656 |
| `whole_bldg_elec_strict` | `all_eras` | 1610 | 0.1147 | 0.1370 | 0.84x | 1.058e-12 | 0.37 |
| `whole_bldg_elec_strict` | `pre1940` | 549 | 0.2636 | 0.1626 | 1.62x | 0.08805 | 0.0144 |
| `whole_bldg_agg_meter_ge2` | `all_eras` | 0 | insufficient N | — | — | — | — |
| `whole_bldg_agg_meter_ge2` | `pre1940` | 0 | insufficient N | — | — | — | — |

## 3. Non-Thermal Open Class C Decomposition (`pre-1940`, Top-Decile Thermal EUI vs. IQR)

| Non-Thermal Bucket | Total Open Class C | Top-Thermal Mean / Unit | IQR Mean / Unit | Rate Ratio | MW p | Perm p (10k) |
|---|---:|---:|---:|---:|---:|---:|
| `lead` | 2,125 | 0.0829 | 0.0564 | 1.47x | 0.0179 | 0.1648 |
| `pest` | 1,879 | 0.0848 | 0.0386 | 2.20x | 0.03326 | 0.0005 |
| `plaster_ceiling` | 427 | 0.0211 | 0.0103 | 2.05x | 0.04187 | 0.0334 |
| `doors` | 1,361 | 0.0402 | 0.0318 | 1.26x | 0.03357 | 0.351 |
| `other_non_thermal` | 740 | 0.0200 | 0.0170 | 1.18x | 0.2702 | 0.6642 |

# RT-3b Electric Metering Subset & Non-Thermal Hazard Composition

## 1. Zero-Assumption Enumeration of LL84 Electric/Energy Meter Fields (N = 3,324 Audit BINs)

| `metered_areas_energy` | `estimated_data_flag` | `agg_elec_meters` | `<12m` | `gaps` | `no_meters` | Buildings | Median Elec EUI |
|---|---|---|---|---|---|---:|---:|
| `Whole Property` | `No` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 3,782 | 16.68 |
| `Whole Property` | `Yes` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 1,566 | 21.48 |
| `<NULL>` | `No` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 97 | 19.76 |
| `<NULL>` | `Yes` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 17 | 22.18 |
| `Whole Property` | `Not Available` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 1 | None |

## 2. Whole-Building Electricity Subset Rule (Stated Before Results)

- **Primary verified whole-building rule (`whole_bldg_elec_strict`):** `metered_areas_energy == 'Whole Property' AND electric_eui_2024 > 0 AND estimated_data_flag_elec == 'No' AND alert_lt_12m == 'Ok' AND alert_gaps == 'Ok' AND alert_no_meters == 'Ok'`

| Subset | Era | N Total | Top Mean / Unit | IQR Mean / Unit | Rate Ratio | MW p | Perm p (10k) |
|---|---|---:|---:|---:|---:|---:|---:|
| `full_sample` | `all_eras` | 5463 | 0.0509 | 0.1101 | 0.46x | 3.568e-14 | 9.999e-05 |
| `full_sample` | `pre1940` | 3372 | 0.1004 | 0.1586 | 0.63x | 1.635e-05 | 0.005899 |
| `whole_bldg_incl_estimated` | `all_eras` | 5348 | 0.0519 | 0.1106 | 0.47x | 9.753e-14 | 9.999e-05 |
| `whole_bldg_incl_estimated` | `pre1940` | 3312 | 0.1051 | 0.1584 | 0.66x | 9.363e-05 | 0.0119 |
| `whole_bldg_elec_strict` | `all_eras` | 3782 | 0.0601 | 0.1148 | 0.52x | 5.514e-11 | 0.0006999 |
| `whole_bldg_elec_strict` | `pre1940` | 2387 | 0.1074 | 0.1542 | 0.70x | 3.849e-06 | 0.0454 |
| `whole_bldg_agg_meter_ge2` | `all_eras` | 0 | insufficient N | — | — | — | — |
| `whole_bldg_agg_meter_ge2` | `pre1940` | 0 | insufficient N | — | — | — | — |

## 3. Non-Thermal Open Class C Decomposition (`pre-1940`, Top-Decile Thermal EUI vs. IQR)

| Non-Thermal Bucket | Total Open Class C | Top-Thermal Mean / Unit | IQR Mean / Unit | Rate Ratio | MW p | Perm p (10k) |
|---|---:|---:|---:|---:|---:|---:|
| `lead` | 5,065 | 0.0787 | 0.0210 | 3.75x | 1.358e-32 | 9.999e-05 |
| `pest` | 6,761 | 0.1077 | 0.0283 | 3.80x | 1.19e-57 | 9.999e-05 |
| `plaster_ceiling` | 1,127 | 0.0147 | 0.0056 | 2.61x | 6.239e-15 | 9.999e-05 |
| `doors` | 3,463 | 0.0424 | 0.0173 | 2.45x | 7.311e-29 | 9.999e-05 |
| `other_non_thermal` | 1,722 | 0.0271 | 0.0089 | 3.03x | 1.928e-27 | 9.999e-05 |

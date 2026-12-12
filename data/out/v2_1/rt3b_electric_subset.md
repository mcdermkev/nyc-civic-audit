# RT-3b Electric Metering Subset & Non-Thermal Hazard Composition

## 1. Zero-Assumption Enumeration of LL84 Electric/Energy Meter Fields (N = 3,324 Audit BINs)

| `metered_areas_energy` | `estimated_data_flag` | `agg_elec_meters` | `<12m` | `gaps` | `no_meters` | Buildings | Median Elec EUI |
|---|---|---|---|---|---|---:|---:|
| `Whole Property` | `No` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 2,375 | 14.57 |
| `Whole Property` | `Yes` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 866 | 16.36 |
| `<NULL>` | `No` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 64 | 17.12 |
| `<NULL>` | `Yes` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 15 | 14.35 |
| `Common areas (all energy or water loads)` | `No` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 2 | 7.0 |
| `Whole Property` | `Not Available` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 1 | None |
| `Common Area Hot Water, Tenant Heating, Tenant Hot Water, Common Area Heating` | `No` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 1 | 7.58 |

## 2. Whole-Building Electricity Subset Rule (Stated Before Results)

- **Primary verified whole-building rule (`whole_bldg_elec_strict`):** `metered_areas_energy == 'Whole Property' AND electric_eui_2024 > 0 AND estimated_data_flag_elec == 'No' AND alert_lt_12m == 'Ok' AND alert_gaps == 'Ok' AND alert_no_meters == 'Ok'`

| Subset | Era | N Total | Top Mean / Unit | IQR Mean / Unit | Rate Ratio | MW p | Perm p (10k) |
|---|---|---:|---:|---:|---:|---:|---:|
| `full_sample` | `all_eras` | 3324 | 0.2936 | 0.4034 | 0.73x | 9.116e-07 | 0.0035 |
| `full_sample` | `pre1940` | 2280 | 0.4439 | 0.4569 | 0.97x | 0.8698 | 0.759 |
| `whole_bldg_incl_estimated` | `all_eras` | 3241 | 0.3029 | 0.4083 | 0.74x | 6.862e-06 | 0.0047 |
| `whole_bldg_incl_estimated` | `pre1940` | 2241 | 0.4458 | 0.4601 | 0.97x | 0.9406 | 0.7453 |
| `whole_bldg_elec_strict` | `all_eras` | 2375 | 0.2493 | 0.3952 | 0.63x | 4.538e-07 | 0.0009999 |
| `whole_bldg_elec_strict` | `pre1940` | 1606 | 0.3873 | 0.4568 | 0.85x | 0.2636 | 0.1304 |
| `whole_bldg_agg_meter_ge2` | `all_eras` | 0 | insufficient N | — | — | — | — |
| `whole_bldg_agg_meter_ge2` | `pre1940` | 0 | insufficient N | — | — | — | — |

## 3. Non-Thermal Open Class C Decomposition (`pre-1940`, Top-Decile Thermal EUI vs. IQR)

| Non-Thermal Bucket | Total Open Class C | Top-Thermal Mean / Unit | IQR Mean / Unit | Rate Ratio | MW p | Perm p (10k) |
|---|---:|---:|---:|---:|---:|---:|
| `lead` | 12,064 | 0.1318 | 0.1025 | 1.29x | 0.07085 | 0.0209 |
| `pest` | 17,957 | 0.2307 | 0.1373 | 1.68x | 2.69e-05 | 9.999e-05 |
| `plaster_ceiling` | 3,013 | 0.0457 | 0.0237 | 1.93x | 0.00292 | 0.0026 |
| `doors` | 6,817 | 0.0801 | 0.0537 | 1.49x | 0.0006046 | 0.0003 |
| `other_non_thermal` | 4,055 | 0.0412 | 0.0314 | 1.31x | 0.0004584 | 0.05709 |

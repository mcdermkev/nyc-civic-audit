# RT-3b Electric Metering Subset & Non-Thermal Hazard Composition

## 1. Zero-Assumption Enumeration of LL84 Electric/Energy Meter Fields (N = 3,324 Audit BINs)

| `metered_areas_energy` | `estimated_data_flag` | `agg_elec_meters` | `<12m` | `gaps` | `no_meters` | Buildings | Median Elec EUI |
|---|---|---|---|---|---|---:|---:|
| `Whole Property` | `No` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 53 | 15.92 |
| `Whole Property` | `Yes` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 18 | 19.98 |

## 2. Whole-Building Electricity Subset Rule (Stated Before Results)

- **Primary verified whole-building rule (`whole_bldg_elec_strict`):** `metered_areas_energy == 'Whole Property' AND electric_eui_2024 > 0 AND estimated_data_flag_elec == 'No' AND alert_lt_12m == 'Ok' AND alert_gaps == 'Ok' AND alert_no_meters == 'Ok'`

| Subset | Era | N Total | Top Mean / Unit | IQR Mean / Unit | Rate Ratio | MW p | Perm p (10k) |
|---|---|---:|---:|---:|---:|---:|---:|
| `full_sample` | `all_eras` | 71 | 0.0760 | 0.1783 | 0.43x | 0.2396 | 0.428 |
| `full_sample` | `pre1940` | 11 | 1.1279 | 0.2398 | 4.70x | 1 | 0.2798 |
| `whole_bldg_incl_estimated` | `all_eras` | 71 | 0.0760 | 0.1783 | 0.43x | 0.2396 | 0.428 |
| `whole_bldg_incl_estimated` | `pre1940` | 11 | 1.1279 | 0.2398 | 4.70x | 1 | 0.2798 |
| `whole_bldg_elec_strict` | `all_eras` | 53 | 0.1532 | 0.2063 | 0.74x | 0.7779 | 0.7612 |
| `whole_bldg_elec_strict` | `pre1940` | 9 | insufficient N | — | — | — | — |
| `whole_bldg_agg_meter_ge2` | `all_eras` | 0 | insufficient N | — | — | — | — |
| `whole_bldg_agg_meter_ge2` | `pre1940` | 0 | insufficient N | — | — | — | — |

## 3. Non-Thermal Open Class C Decomposition (`pre-1940`, Top-Decile Thermal EUI vs. IQR)

| Non-Thermal Bucket | Total Open Class C | Top-Thermal Mean / Unit | IQR Mean / Unit | Rate Ratio | MW p | Perm p (10k) |
|---|---:|---:|---:|---:|---:|---:|
| `lead` | 26 | 0.0476 | 0.0039 | 12.26x | 0.4687 | 0.2858 |
| `pest` | 40 | 0.1310 | 0.0430 | 3.04x | 0.8407 | 0.5634 |
| `plaster_ceiling` | 46 | 0.0000 | 0.2140 | N/A | 0.7518 | 1 |
| `doors` | 19 | 0.0821 | 0.0037 | 21.95x | 0.05448 | 0.0444 |
| `other_non_thermal` | 7 | 0.0357 | 0.0118 | 3.04x | 0.4687 | 0.7657 |

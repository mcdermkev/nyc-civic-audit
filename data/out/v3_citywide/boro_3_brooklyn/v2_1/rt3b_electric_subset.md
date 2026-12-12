# RT-3b Electric Metering Subset & Non-Thermal Hazard Composition

## 1. Zero-Assumption Enumeration of LL84 Electric/Energy Meter Fields (N = 3,324 Audit BINs)

| `metered_areas_energy` | `estimated_data_flag` | `agg_elec_meters` | `<12m` | `gaps` | `no_meters` | Buildings | Median Elec EUI |
|---|---|---|---|---|---|---:|---:|
| `Whole Property` | `No` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 2,908 | 12.7 |
| `Whole Property` | `Yes` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 917 | 17.72 |
| `<NULL>` | `No` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 12 | 20.63 |
| `Whole Property` | `Not Available` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 5 | None |
| `<NULL>` | `Yes` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 2 | 15.77 |
| `Tenant Heating, Common Area Cooling, Tenant Hot Water, Common Area Plug Load/Electricity, Common Area Heating, Common Area Hot Water` | `No` | `agg_null_or_0` | `Ok` | `Ok` | `Ok` | 1 | 8.86 |

## 2. Whole-Building Electricity Subset Rule (Stated Before Results)

- **Primary verified whole-building rule (`whole_bldg_elec_strict`):** `metered_areas_energy == 'Whole Property' AND electric_eui_2024 > 0 AND estimated_data_flag_elec == 'No' AND alert_lt_12m == 'Ok' AND alert_gaps == 'Ok' AND alert_no_meters == 'Ok'`

| Subset | Era | N Total | Top Mean / Unit | IQR Mean / Unit | Rate Ratio | MW p | Perm p (10k) |
|---|---|---:|---:|---:|---:|---:|---:|
| `full_sample` | `all_eras` | 3845 | 0.0463 | 0.2391 | 0.19x | 1.439e-54 | 9.999e-05 |
| `full_sample` | `pre1940` | 2106 | 0.1779 | 0.3465 | 0.51x | 3.351e-18 | 9.999e-05 |
| `whole_bldg_incl_estimated` | `all_eras` | 3823 | 0.0451 | 0.2396 | 0.19x | 2.449e-55 | 9.999e-05 |
| `whole_bldg_incl_estimated` | `pre1940` | 2097 | 0.1787 | 0.3472 | 0.51x | 5.947e-18 | 9.999e-05 |
| `whole_bldg_elec_strict` | `all_eras` | 2907 | 0.0534 | 0.2513 | 0.21x | 5.119e-46 | 9.999e-05 |
| `whole_bldg_elec_strict` | `pre1940` | 1661 | 0.1427 | 0.3392 | 0.42x | 1.574e-19 | 9.999e-05 |
| `whole_bldg_agg_meter_ge2` | `all_eras` | 0 | insufficient N | — | — | — | — |
| `whole_bldg_agg_meter_ge2` | `pre1940` | 0 | insufficient N | — | — | — | — |

## 3. Non-Thermal Open Class C Decomposition (`pre-1940`, Top-Decile Thermal EUI vs. IQR)

| Non-Thermal Bucket | Total Open Class C | Top-Thermal Mean / Unit | IQR Mean / Unit | Rate Ratio | MW p | Perm p (10k) |
|---|---:|---:|---:|---:|---:|---:|
| `lead` | 7,250 | 0.1221 | 0.0687 | 1.78x | 1.854e-06 | 9.999e-05 |
| `pest` | 9,969 | 0.1696 | 0.0938 | 1.81x | 3.607e-08 | 9.999e-05 |
| `plaster_ceiling` | 1,434 | 0.0297 | 0.0139 | 2.14x | 0.0001043 | 0.0002 |
| `doors` | 3,978 | 0.0577 | 0.0397 | 1.45x | 3.685e-06 | 0.0023 |
| `other_non_thermal` | 2,121 | 0.0410 | 0.0211 | 1.94x | 5.444e-07 | 9.999e-05 |

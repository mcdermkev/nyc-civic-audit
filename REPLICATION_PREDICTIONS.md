# Pre-Registered Citywide Replication Predictions (Frozen Bronx v2.1b Anchor)

Locked **Dec 12, 2026**, on branch `feat/v2-1b-closing-checks` prior to any citywide (Manhattan, Brooklyn, Queens, Staten Island) data ingestion or results. Changes after citywide ingestion require a dated amendment below.

---

## Frozen Bronx Anchor Summary (CY2024, `N = 3,324` Single-Building BINs + `408` Campus Entities)

- **v1 (`a1a6d37`):** `4,899` raw Bronx MF rows -> `3,324` clean single-building BINs; `pre-1940` top-decile Site EUI vs IQR peers RR = **1.50x** (MW `p = 4.316e-06`, perm `p = 9.999e-05`).
- **v2 (`963b76e`):** Survives owner-clustered NB2 GLM (**IRR = 1.345** pooled, `p = 4.347e-05`, 1,000-draw boot CI `1.164–1.542`; **IRR = 1.302** `pre-1940`, `p = 0.0009509`), GFA `> 15%` exclusion (`IRR = 1.304`), thermal-only split (`1.53x` thermal vs `0.97x` electric in `pre-1940`), and prospective CY2025–2026 incidence (`IRR = 1.328`, `p = 0.0002767`).
- **v2.1 (`2c7fa73`):** Within-owner Conditional Poisson FE QML (`pre-1940`) attenuates to **1.089** (`p = 0.194`) binary / **1.019** (`p = 0.520`) continuous `log(thermal_eui)`; `pre-1940` truly-delinquent CBL non-filers (`n = 114`) carry **1.0512** open Class C/unit (**2.60x** IQR filers).
- **v2.1b (`feat/v2-1b-closing-checks`):**
  - **RT-2c:** `87.7%` of `log(thermal_eui)` variance across the `312` identifying `pre-1940` owner portfolios is within-portfolio (`ICC = 0.123`, `within_sd = 0.8659`), ruling out twin-building attenuation. `36.5%` (`27/74`) of identifying ops portfolios span `>= 2` distinct owner clusters.
  - **Campus Jurisdiction Stratification:** The `0.65x` pooled campus reversal is a **jurisdictional artifact** driven by NYCHA/public campuses (`0.0163` open Class C/unit) sitting in the high-EUI tail; `private_rental` campuses (`n = 262`) show no reversal (`0.92x`, MW `p = 0.9118`).

---

## Pre-Registered Citywide Predictions (Brooklyn, Manhattan, Queens, Staten Island)

### H1 — Non-Filer Delinquency Dominates `pre-1940` Hazard Rates
- **Prediction:** Within `pre-1940` single-building multifamily (`numbldgs = 1`, `unitsres >= 3`), DOB CBL 2026 LL84-covered `truly_delinquent` non-filers (after excluding `filed_under_alias`, `inactive` vacates/demolitions, and `exempt_disputed` A1/public properties) carry **>= 1.5x** higher open Class C violations per unit than `pre-1940` IQR filers in **Brooklyn** and **Manhattan**.
- **Falsification:** If `truly_delinquent` `pre-1940` non-filers have `RR < 1.2x` or `MW p >= 0.05` in Brooklyn or Manhattan.

### H2 — Pooled Thermal-EUI Association Attenuates Within Ownership Portfolios
- **Prediction:** Across outer-borough rental stock (`Brooklyn`, `Queens`), pooled owner-clustered NB2 GLM shows `IRR >= 1.20` (`p < 0.05`) for `top_decile_eui` / `thermal_eui` on both open Class C stock and prospective CY2025–2026 incidence, **AND** Wooldridge (1999) Conditional Poisson FE QML within `owner_cluster_id` attenuates toward `1.0` (`IRR < 1.15` or continuous `log(thermal_eui)` null) with substantial within-portfolio variance (`within_sd > 0.50`).
- **Note on Manhattan:** Manhattan's higher share of co-ops/condos (`D4`/`R*`) and commercial-ground-floor mixed-use buildings may yield a weaker pooled `IRR` than the Bronx; stratify `private_rental` vs `coop_condo` in Manhattan.

### H3 — Campus Reversal: **RETRACTED (Jurisdiction Artifact)**
- **Status:** **RETRACTED before citywide replication** per pre-registered v2.1b decision rule (`campus_profile_v2.py`: `H3_RETRACTED_JURISDICTION_ARTIFACT`).
- **Citywide Check:** We will still stratify citywide campuses into `public_nycha_city`, `coop_condo`, and `private_rental` to verify that `public_nycha_city` (`CP4` / `ownertype O`) consistently explains any pooled campus `RR < 1.0`, and that `private_rental` campuses show `RR >= 0.85` / no protective effect.

### H4 — Electric Baseload Null & Non-Thermal Capital-Distress Markers
- **Prediction:** In verified whole-building electricity (`whole_bldg_elec_strict`), `pre-1940` `electric_eui` does **not** positively predict open Class C violations (`RR <= 1.15` or null), whereas `pre-1940` `thermal_eui` predicts elevated non-thermal capital-distress violations (`plaster_ceiling`, `pest`, `doors`) alongside `heating_hot_water`.

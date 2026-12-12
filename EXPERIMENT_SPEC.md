# EXPERIMENT SPEC — NYC Energy-Waste vs. Housing-Hazard Audit

Locked Dec 11, 2026, before any results are seen. Changes after first results
require a dated amendment below, not silent edits.

## Question

Do large multifamily buildings with the worst energy/emissions intensity also
carry disproportionate rates of unresolved Class C (immediately hazardous)
housing violations?

## Primary hypothesis

Covered multifamily buildings in the top decile of site energy use intensity
(EUI) or Local Law 97 emissions overshoot carry significantly more open
Class C violations per residential unit than median-performing peers of the
same borough and construction era.

## Failure / pivot condition

If controlling for building age and borough eliminates the gap, OR if more
than 25% of apparent top-decile energy outliers turn out to be campus
double-counting or meter-entry errors, publish the data-quality audit itself:
reproducible reporting defects in public city datasets, documented with
record-level citations.

## Datasets (verified Dec 11, 2026)

| Dataset | ID / source | Verified state | Role |
|---|---|---|---|
| LL84 Energy & Water Disclosure | Socrata `5zyy-y8am` | REAL. CY2022–present, 146,275 rows (CY2024: 39,090; CY2025: 43,016). Updated mid-Nov 2026. `parent_property_id` present. | Energy intensity, property type, campus structure |
| HPD Violations | Socrata `wvxf-dwi5` | REAL (existing Nexus pipeline). `violationstatus` = Open/Closed only; detail in `currentstatus`. | Class A/B/C counts, open status, violation text |
| PLUTO | Socrata `64uk-42ks` | Known from Nexus pipeline. | Residential unit counts, year built, gross sq ft — REQUIRED for per-unit rates and era cohorts |
| LL87 Energy Audit | Socrata `au6c-jqvf` | REAL but a 27 MB Excel file (2019–2024, ~2,000 cols), historical, NOT an API table. | OPTIONAL phase 2 only: heating system type. Do not block pilot on it. |
| DOB CBL 2026 | NYC.gov Excel | UNVERIFIED (claimed March 2026). Confirm existence/format before depending on it. | Covered-building roster, Article 320 vs 321 pathway |

## Inclusion criteria (pilot)

- Borough: Bronx only (`boro = 2`) for the pilot; citywide after invariants pass.
- Property type: multifamily residential in LL84.
- Calendar year: latest complete LL84 year with acceptable metric coverage;
  state the year in every output.
- One row per building (BIN) in the analysis table. Campus children rolled up
  or excluded by explicit rule — never silently fanned out.

## Cohorts and confounders

- Era cohorts: pre-1940 vs 1940–1979 vs 1980+ (year built from PLUTO).
- Compare top-decile EUI vs median EUI **within** borough × era cells.
- Report effect size with and without controls. No causal claims; this is an
  association audit.
- Known confounder not fully controllable: owner/operator quality. Say so.

## Data traps — codified, fail closed

1. **Campus / multi-building BBLs.** LL97 aggregates by tax lot (BBL);
   compliance is per building (BIN); LL84 uses `parent_property_id` campus
   rollups (one parent = 604 rows across years). Pipeline must prove no join
   fan-out: row counts reconcile to raw inputs at every stage.
2. **Phantom closures.** HPD `violationstatus` is only Open/Closed. The
   relayed proposal's literal `"Closed — no access"` status is UNVERIFIED —
   first task in ingestion is enumerating actual `currentstatus` values and
   identifying no-access closures from real data, not from the proposal.
   No-access closures are their own bucket, never counted as repaired.
3. **Missing / unreliable energy metrics.** LL84 is self-reported via EPA
   Portfolio Manager. Log exclusion counts transparently; never silently drop
   rows. Flag physically implausible EUI values as candidate meter-entry
   errors and count them toward the 25% pivot threshold.
4. **Unit-count denominator.** Class C per unit uses PLUTO residential units.
   Buildings with zero/missing units are excluded with counts logged.
5. **HPD counts by BIN, never BBL** (standing Nexus rule). Lot totals are
   never presented as building totals.

## Deterministic-first guardrail

- All joins, emissions math, and statistics in Python + DuckDB.
- SHA-256 receipts on every raw download and every output table
  (stead-core fail-closed pattern). `manifest.json` records timestamps,
  row counts, hashes.
- Local LLM (RTX 5080) touches verified rows only: violation-text root-cause
  tagging (heating/boiler/hot water, envelope/moisture/mold, electrical/fire,
  pest/sanitation) with structured JSON + schema validation, 50-row manual
  spot-check, precision reported. Never arithmetic.

## Invariants (pytest, fail closed)

- No BBL/BIN join fan-out: analysis row count ≤ covered-building count.
- Borough/cohort totals reconcile to raw Parquet row counts.
- LL97 emissions recomputed from fuel factors match deterministic formula.
- Exclusion ledger sums: included + excluded-by-reason = raw rows.

## Outputs

1. Reproducible bundle: one-command DuckDB rebuild from pinned raw hashes.
2. Methodology + anomaly ledger: confirmed overlaps AND data defects,
   record-level citations (BBL, BIN, Socrata IDs).
3. Borough briefing pack: plain English, Bronx first, every line verifiable
   on HPD Online / NYC Open Data.

## Amendments

### 2026-12-11 (Pre-results v1.1) — all four catches verified live by Atlas before adoption
1. **PLUTO granularity lock:** Because PLUTO (`64uk-42ks`) is BBL-level (`unitsres` is lot-wide), the primary per-BIN analysis is restricted to single-building lots (`PLUTO.numbldgs = 1` AND single-BIN LL84 rows). Multi-building lots (`numbldgs > 1`) and multi-BIN LL84 strings are routed to a separate campus ledger and logged in the exclusion ledger—never divided by lot-wide units.
2. **DOB CBL 2026 verified:** Consolidated DOB Sustainability Law CBL 2026 Excel (published March 23, 2026; service notice March 30, 2026; LL84/LL87/LL88/LL97 in one document; LL97 pathway in cols C–D [`CP0`–`CP4`], LL84 coverage in cols E–F) confirmed as authoritative coverage roster, reflecting disputes through ~Feb 2026 (later disputes in BEAM). CORRECTION to relayed text: 2026 CBL rows are **BIN-level** (2025 was tax-lot level) — join on BIN, keep BBL as attribute.
3. **HPD status buckets:** Verified live Dec 11, 2026: no-access re-inspection rows remain `violationstatus = 'Open'`. Literal string observed: `FIRST NO ACCESS TO RE- INSPECT VIOLATION` (note space in "RE- INSPECT" — match on `NO ACCESS` substring, never exact-string). Ingestion step 0 enumerates all live `(violationstatus, currentstatus)` pairs before bucketing open-active, open-no-access, and closed (noting certified vs. inspector-cleared).
4. **Pre-registered thresholds & test:** Multi-BIN LL84 strings verified live (e.g. `"3824110 ; 3804090 ; …"`, semicolon-separated; multi-BBL strings also occur) — any row with >1 BIN routes to the campus bucket. Implausible Site EUI cutoff locked at `<= 0` or `> 1000 kBtu/ft²` (values `> 500` flagged for meter-error audit toward the 25% pivot rule). Primary test compares top-decile EUI (`>= P90`) vs. IQR peers (`P25–P75`) within each `borough × era` cell using two-sided Mann-Whitney U and 10,000-draw permutation tests on open Class C violations per unit (median, IQR, mean rate, rate ratio reported).

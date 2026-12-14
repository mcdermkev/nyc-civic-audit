# NYC Energy-Waste vs. Housing-Hazard Audit

> **Reporter package:** [One-page briefing (`BRIEFING.md`)](BRIEFING.md) | [Per-borough building CSVs (`reporter/`)](reporter/)

**Across New York City's powered boroughs, delinquent pre-1940 non-filers carry roughly 2x to 4x the rate of immediately hazardous (HPD Class C) violations per apartment as median filers** (**Manhattan 3.39x**, **Brooklyn 1.93x**, **Queens 4.20x**; Bronx discovery reference **2.60x**). Among buildings that do file Local Law 84 energy benchmarking, high heating-energy use is an observational marker associated with broader building-decay hazards — collapsing plaster, pests, broken doors, and lead, not just boiler failures — though within-owner fixed effects erase the association in Bronx, Manhattan, and Queens while a modest residual building-level effect persists in Brooklyn (association, not causation).

Pre-registered, red-teamed, and replicated out-of-sample. Bronx was the discovery borough; Manhattan, Brooklyn, Queens, and Staten Island were untouched holdouts run with frozen code.

## Pre-registered scorecard

| Hypothesis | Verdict | Result |
|---|---|---|
| **H1** Non-filers carry the highest hazard | **PASS** | Truly delinquent pre-1940 non-filers vs. median filers: Manhattan 3.39x ($p = 2.25 \times 10^{-14}$), Brooklyn 1.93x ($p = 1.66 \times 10^{-6}$), Queens 4.20x ($p = 0.00054$); Bronx discovery reference 2.60x ($p = 3.73 \times 10^{-11}$) |
| **H2** Thermal waste marks owner capital distress | **MIXED** | Within-owner fixed effects erase the association in Bronx, Manhattan, and Queens; a modest residual building-level effect survives in Brooklyn |
| **H3** Campus buildings invert the pattern | **RETRACTED** | Retracted before holdout ingestion: the apparent reversal was NYCHA/public housing sitting outside HPD enforcement jurisdiction (Bronx: 0.016 Class C/unit vs. 0.165 private rental; holdouts: Manhattan 0.0164, Brooklyn 0.0106, Queens 0.0043, Staten Island 0.0076) |
| **H4** Electric use is null; thermal predicts broad decay | **PASS** | Whole-building electric EUI shows no positive hazard signal in any powered borough (Manhattan 0.70x, Brooklyn 0.42x, Queens 1.62x null at $p = 0.088$); thermal EUI predicts plaster/ceiling, pest, and door hazards in every powered borough |

Staten Island was pre-registered as underpowered (11 pre-1940 filers) and excluded from falsification counts; its numbers are reported in full.

## Methodology in one paragraph

Deterministic Python/DuckDB pipeline with zero LLM calls in ingestion, joins, or statistics. LL84 benchmarking (CY2024) is joined to HPD violations, PLUTO, HPD registrations/contacts, DOB covered-buildings list, vacate orders, and DOB job filings — every snapshot SHA-256 hashed in signed manifests, every exclusion logged in reconciled ledgers, and six poison-pill mutation tests fail closed. Hypotheses, kill conditions, and replication thresholds were locked in `EXPERIMENT_SPEC.md`, `RED_TEAM_PROTOCOL.md`, and `REPLICATION_PREDICTIONS.md` before the relevant results were seen. The one text-classification step (violation statute tagging) is a deterministic rule system validated against a 150-row blind human-labeled gold set (thermal/non-thermal F1 0.81; six-class macro-F1 0.60 — a documented measurement bound, published with the results).

## What this means

- **Enforcement:** Public DOB Covered Buildings List and LL84 filing records identify delinquent pre-1940 non-filers that carry substantially higher open HPD Class C violation rates in every powered borough — an observable administrative risk signal independent of tenant 311 complaints (association, not causation).
- **Oversight:** The thermal-EUI association largely operates at the owner-portfolio level in Bronx, Manhattan, and Queens (where within-owner fixed effects erase it), while a modest residual building-level thermal effect survives in Brooklyn.
- **Data quality:** Over a third of the apparent worst energy performers are campus/multi-building reporting structures, not single buildings; naive per-building joins manufacture findings. Jurisdiction (NYCHA) and reporting structure must be stratified before any citywide claim.

## Reproduce

One command per stage (`run_pilot.ps1`, `run_v2_red_team.ps1`, `run_v2_1.ps1`, `run_v2_1b.ps1`, `src/v3_run_citywide.py`); full test suite `uv run pytest -v` (30 tests). Raw snapshots from the Dec 2026 pull are pinned by SHA-256 manifest rather than committed; re-running ingestion fetches live NYC Open Data snapshots (which update daily and will differ from the pinned hashes), while the committed outputs and tests verify against the original manifests.

Full report: [`data/out/v3_citywide/CITYWIDE_REPLICATION_REPORT.md`](data/out/v3_citywide/CITYWIDE_REPLICATION_REPORT.md)

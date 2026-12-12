# NYC Energy-Waste vs. Housing-Hazard Audit

**The buildings most likely to hurt tenants are the ones that refuse to file energy paperwork.** Across New York City, pre-1940 multifamily buildings that are legally required to file Local Law 84 energy benchmarking — and don't — carry **2.75x the rate of immediately hazardous (HPD Class C) violations per apartment** as median filers. Among buildings that do file, high heating-energy waste is a public marker of owner capital starvation: it tracks collapsing plaster, pests, broken doors, and lead — not just boiler failures.

Pre-registered, red-teamed, and replicated out-of-sample. Bronx was the discovery borough; Manhattan, Brooklyn, Queens, and Staten Island were untouched holdouts run with frozen code.

## Pre-registered scorecard

| Hypothesis | Verdict | Result |
|---|---|---|
| **H1** Non-filers carry the highest hazard | **PASS** | Truly delinquent pre-1940 non-filers vs. median filers: Manhattan 3.39x, Brooklyn 1.93x, Queens 4.20x, pooled holdout 2.75x ($p = 1.3 \times 10^{-20}$) |
| **H2** Thermal waste marks owner capital distress | **MIXED** | Within-owner fixed effects erase the association in Bronx, Manhattan, and Queens; a modest residual building-level effect survives in Brooklyn |
| **H3** Campus buildings invert the pattern | **RETRACTED** | Retracted before holdout ingestion: the apparent reversal was NYCHA/public housing sitting outside HPD enforcement jurisdiction (Bronx: 0.016 Class C/unit vs. 0.165 private rental; holdout NYCHA: 0.012) |
| **H4** Electric use is null; thermal predicts broad decay | **PASS** | Whole-building electric EUI shows no positive hazard signal (pooled 0.48x); thermal EUI predicts plaster/ceiling, pest, and door hazards in every powered borough |

Staten Island was pre-registered as underpowered (11 pre-1940 filers) and excluded from falsification counts; its numbers are reported in full.

## Methodology in one paragraph

Deterministic Python/DuckDB pipeline with zero LLM calls in ingestion, joins, or statistics. LL84 benchmarking (CY2024) is joined to HPD violations, PLUTO, HPD registrations/contacts, DOB covered-buildings list, vacate orders, and DOB job filings — every snapshot SHA-256 hashed in signed manifests, every exclusion logged in reconciled ledgers, and six poison-pill mutation tests fail closed. Hypotheses, kill conditions, and replication thresholds were locked in `EXPERIMENT_SPEC.md`, `RED_TEAM_PROTOCOL.md`, and `REPLICATION_PREDICTIONS.md` before the relevant results were seen. The one text-classification step (violation statute tagging) is a deterministic rule system validated against a 150-row blind human-labeled gold set (thermal/non-thermal F1 0.81; six-class macro-F1 0.60 — a documented measurement bound, published with the results).

## What this means

- **Enforcement:** DOB already knows which pre-1940 buildings refuse to file LL84. Routing that delinquency list to HPD as a proactive inspection trigger flags some of the city's highest-hazard buildings without waiting for tenant 311 complaints.
- **Oversight:** The signal lives at the owner-portfolio level. Retrofit and habitability enforcement that follows the owner, not the individual building, matches where the capital decisions are made.
- **Data quality:** Over a third of the apparent worst energy performers are campus/multi-building reporting structures, not single buildings; naive per-building joins manufacture findings. Jurisdiction (NYCHA) and reporting structure must be stratified before any citywide claim.

## Reproduce

One command per stage (`run_pilot.ps1`, `run_v2_red_team.ps1`, `run_v2_1.ps1`, `run_v2_1b.ps1`, `src/v3_run_citywide.py`); full test suite `uv run pytest -v` (30 tests). Raw snapshots from the Dec 2026 pull are pinned by SHA-256 manifest rather than committed; re-running ingestion fetches live NYC Open Data snapshots (which update daily and will differ from the pinned hashes), while the committed outputs and tests verify against the original manifests.

Full report: [`data/out/v3_citywide/CITYWIDE_REPLICATION_REPORT.md`](data/out/v3_citywide/CITYWIDE_REPLICATION_REPORT.md)

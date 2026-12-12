# RED TEAM PROTOCOL — NYC Energy-Waste vs. Housing-Hazard Audit

Locked Dec 11, 2026, BEFORE any Bronx correlation number is seen.
Standard: survive simultaneous teardown by a DOB/HPD data director, a
landlord-association statistician, and an investigative editor.

Sequencing rule: Antigravity's v1 Bronx pilot runs to a clean green `pytest`
baseline FIRST (immutable v1 anchor). Nothing in this protocol interrupts v1.
Every test below is pre-registered now so it cannot be tuned after results.

Verified inputs (Atlas, live checks Dec 11, 2026):
- HPD Complaints & Problems `ygpa-z7cr`: REAL, 14.1M problem rows, Bronx 4.39M.
- HPD Registrations `tesw-yqqr`, Registration Contacts `feu5-w2e2`: known from Nexus pipeline.
- BeastMode GPUs (Kevin confirmed via System Information Dec 11, 2026):
  RTX 5080 + RTX 4070 secondary unit installed. Atlas initially flagged the
  dual-GPU claim as false from stale memory — wrong; two-model disagreement
  audit can run in parallel, one model per GPU.

---

## RT-1. Selection bias — non-filers and tenant reporting

**Hostile question:** "You only audited buildings that filed LL84 and got
violations. The worst buildings do neither. Your sample is survivors."

Pre-registered tests:
1. **Non-filer audit:** Cross-reference DOB CBL 2026 (BIN-level) against LL84
   filers. Compare open Class C per unit across three groups: CBL non-filers,
   top-decile-EUI filers, median filers — within borough × era cells.
   - If non-filers carry the highest hazard rate, that IS a headline finding
     and the filer-only correlation must be reported as a lower bound.
2. **Complaint-yield control:** Join HPD Complaints (`ygpa-z7cr`) at BIN level.
   Report inspector-confirmed Class C yield per complaint alongside raw
   Class C per unit. Separates physical hazard density from 311 reporting
   behavior. Buildings with zero violations AND zero complaints are flagged
   as "unobserved," never assumed safe.

## RT-2. Independence illusion — LLC / portfolio clustering

**Hostile question:** "Your 100 worst buildings are 3 landlords. Your p-values
assume independence that doesn't exist."

Pre-registered tests:
1. Entity resolution over `tesw-yqqr` + `feu5-w2e2`: normalized
   `corporationname`, head officer, business address → portfolio clusters.
   Resolution rules published; ambiguous matches quarantined, not forced.
2. Negative Binomial (or Poisson if dispersion allows) GLM: open Class C count
   ~ EUI decile + era + NTA + unit-count band, `log(unitsres)` offset,
   **portfolio-clustered standard errors**. Reported alongside Mann-Whitney U.
3. Decision rule stated now: if the EUI effect dies under portfolio
   clustering, the finding is operator behavior, not building archetype —
   publish that as the result, not as a footnote.

## RT-3. Physics falsification — GFA fraud, thermal split, time split

**Hostile question:** "EUI is a ratio with a self-reported denominator. And
your open violations include decade-old zombies. You're correlating
spreadsheet errors with backlog."

Pre-registered tests:
1. **GFA discrepancy audit:** `|LL84_GFA − PLUTO.bldgarea| / PLUTO.bldgarea > 15%`
   flags denominator-error candidates. All headline stats run with AND without
   flagged rows; both reported.
2. **Thermal vs. electric split:** Decompose Site EUI into thermal
   (gas + #2/#4 oil + district steam) vs. electric baseload. Mechanism
   prediction locked now: if boiler/envelope failure is the physical link,
   correlation concentrates in thermal EUI × heating/hot-water/mold
   violations. Equal correlation from electric load × non-thermal hazards
   falsifies the thermodynamic mechanism and points to operational neglect.
3. **Prospective time split:** CY2024 EUI predicts NEWLY ISSUED CY2025–2026
   Class C violations (incidence), so legacy open backlog cannot contaminate
   the signal. Cross-sectional open-stock result reported separately, labeled
   as stock, not incidence.

## RT-4. Pipeline and LLM must prove they deserve to exist

**Hostile question:** "Your tests pass on clean data and your LLM tags are
unvalidated. Why should anyone trust either?"

Pre-registered tests:
1. **Poison-pill mutation suite:** Adversarial fixtures inject campus
   fan-outs, swapped BBL/BINs, duplicate `violationid`s, zero-unit lots,
   negative EUI, corrupted SHA-256 bytes. Pipeline must REFUSE to emit
   outputs and return the exact pre-declared failure code per fault.
   Any silent pass = protocol failure, published as such.
2. **LLM vs. deterministic baseline:** `novdescription` is statutory
   boilerplate (HMC section citations). Build zero-LLM regex/statute-code
   classifier FIRST. Hand-label 150-row blind gold set, stratified across
   rare and multi-cause violations. Benchmark regex vs. local LLM
   (qwen2.5:14b / cora) on macro-F1 + Cohen's Kappa. LLM runs only where it
   provably beats deterministic parsing. Two-model disagreement audit
   (one model per GPU, RTX 5080 + RTX 4070): split labels quarantined
   `ambiguous`, disagreement rate published.

## RT-5. Traceability bar for every published number

Every number in any output traces: `BBL → BIN → Socrata row ID → SHA-256
snapshot → git commit`. No exceptions for "summary" figures. Exclusion ledger
is a published artifact, not an internal log. Negative results publish with
the same prominence as positive ones.

## What would make us kill or pivot the headline claim

- Non-filers dominate hazard rates → headline becomes non-compliance, not EUI.
- Effect dies under portfolio clustering → headline becomes operator behavior.
- Electric load correlates as strongly as thermal → thermodynamic mechanism
  falsified; report operational-neglect interpretation only.
- >25% of top-decile outliers are data errors (spec pivot rule) → publish
  data-quality audit as the main result.
- Poison-pill suite finds a silent-pass fault → no numbers publish until fixed
  and re-verified.

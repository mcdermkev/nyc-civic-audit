# NYC Civic Audit — RT-4 Gold Set Evaluation (Deterministic Baseline)

- **Generated UTC:** `2026-12-12T16:57:24Z`
- **Pre-Unseal Lock Git Commit:** `f7d9e90b785619155d4dbb4843084cd270ba1dab`
- **`gold_set_150_labeled.csv` SHA-256:** `2853011b4140eb8db161a7ff9179beb1af571bc7d9048a51a4ea8f676ccc73cb`
- **`gold_set_150_key_sealed.csv` SHA-256:** `741c2fc5b4077a4a6ecad88d63cd293a8d7382d51e35422a7a42404ef992b9a8`
- **Protocol Constraints:** Zero LLM calls (`llm_calls = 0`), zero edits to `src/statute_classifier.py`, live deterministic reproduction verified on `150 / 150` rows.
- **Bootstrap Spec:** `B = 2000` item resamples with replacement, fixed `seed = 42`.

## 1. Headline Metrics (Full n=150 vs. Excluding 5 Guidance Rows n=145)

Excluded guidance rows (`gold_id`): `1, 3, 146, 147, 148`.

| Metric | Full Set (`n = 150`) | Excl. 5 Guidance Rows (`n = 145`) |
|---|---:|---:|
| Correct / Total | 93 / 150 | 92 / 145 |
| Accuracy | 0.6200 (62.0%) | 0.6345 (63.4%) |
| **Macro-F1** | **0.5992** | **0.6077** |
| Macro-F1 95% Bootstrap CI (`B=2000`, `seed=42`) | [0.5333, 0.6558] | [0.5395, 0.6663] |
| Weighted-F1 | 0.6698 | 0.6815 |
| **Cohen's Kappa** | **0.5422** | **0.5585** |
| Cohen's Kappa 95% Bootstrap CI | [0.4496, 0.6287] | [0.4623, 0.6412] |
| Thermal vs. Non-Thermal Binary F1 | 0.8113 | 0.8155 |
| Thermal vs. Non-Thermal Binary Kappa | 0.7103 | 0.7157 |

## 2. Per-Category Precision, Recall, and F1

### Full Set (`n = 150`)

| Category | Support | Predicted | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `heating_hot_water` | 24 | 21 | 20 | 1 | 4 | 0.9524 | 0.8333 | 0.8889 |
| `envelope_moisture_mold` | 35 | 26 | 22 | 4 | 13 | 0.8462 | 0.6286 | 0.7213 |
| `electrical_fire` | 9 | 29 | 5 | 24 | 4 | 0.1724 | 0.5556 | 0.2632 |
| `pest_sanitation` | 21 | 20 | 20 | 0 | 1 | 1.0000 | 0.9524 | 0.9756 |
| `lead_asbestos_structural` | 51 | 29 | 23 | 6 | 28 | 0.7931 | 0.4510 | 0.5750 |
| `other_ambiguous` | 10 | 25 | 3 | 22 | 7 | 0.1200 | 0.3000 | 0.1714 |

### Excluding 5 Guidance Rows (`n = 145`)

| Category | Support | Predicted | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `heating_hot_water` | 24 | 21 | 20 | 1 | 4 | 0.9524 | 0.8333 | 0.8889 |
| `envelope_moisture_mold` | 33 | 25 | 21 | 4 | 12 | 0.8400 | 0.6364 | 0.7241 |
| `electrical_fire` | 9 | 26 | 5 | 21 | 4 | 0.1923 | 0.5556 | 0.2857 |
| `pest_sanitation` | 21 | 20 | 20 | 0 | 1 | 1.0000 | 0.9524 | 0.9756 |
| `lead_asbestos_structural` | 49 | 29 | 23 | 6 | 26 | 0.7931 | 0.4694 | 0.5897 |
| `other_ambiguous` | 9 | 24 | 3 | 21 | 6 | 0.1250 | 0.3333 | 0.1818 |

## 3. Confusion Matrices (Rows = `human_label`, Cols = `deterministic_label`)

### Full Set (`n = 150`)

| Human \ Deterministic | heat_hw | env_mold | elec_fire | pest_san | lead_str | other_amb | Row Sum |
|---|---:|---:|---:|---:|---:|---:|---:|
| `heating_hot_water` | 20 | 0 | 2 | 0 | 1 | 1 | **24** |
| `envelope_moisture_mold` | 1 | 22 | 3 | 0 | 0 | 9 | **35** |
| `electrical_fire` | 0 | 1 | 5 | 0 | 2 | 1 | **9** |
| `pest_sanitation` | 0 | 1 | 0 | 20 | 0 | 0 | **21** |
| `lead_asbestos_structural` | 0 | 0 | 17 | 0 | 23 | 11 | **51** |
| `other_ambiguous` | 0 | 2 | 2 | 0 | 3 | 3 | **10** |
| **Col Sum** | **21** | **26** | **29** | **20** | **29** | **25** | **150** |

### Excluding 5 Guidance Rows (`n = 145`)

| Human \ Deterministic | heat_hw | env_mold | elec_fire | pest_san | lead_str | other_amb | Row Sum |
|---|---:|---:|---:|---:|---:|---:|---:|
| `heating_hot_water` | 20 | 0 | 2 | 0 | 1 | 1 | **24** |
| `envelope_moisture_mold` | 1 | 21 | 2 | 0 | 0 | 9 | **33** |
| `electrical_fire` | 0 | 1 | 5 | 0 | 2 | 1 | **9** |
| `pest_sanitation` | 0 | 1 | 0 | 20 | 0 | 0 | **21** |
| `lead_asbestos_structural` | 0 | 0 | 16 | 0 | 23 | 10 | **49** |
| `other_ambiguous` | 0 | 2 | 1 | 0 | 3 | 3 | **9** |
| **Col Sum** | **21** | **25** | **26** | **20** | **29** | **24** | **145** |

## 4. Accuracy by Sampling Stratum (`n = 150`)

| Stratum | N | Correct | Accuracy |
|---|---:|---:|---:|
| `cat_electrical_fire` | 20 | 5 | 0.2500 |
| `cat_envelope_moisture_mold` | 20 | 17 | 0.8500 |
| `cat_heating_hot_water` | 20 | 20 | 1.0000 |
| `cat_lead_asbestos_structural` | 20 | 17 | 0.8500 |
| `cat_other_ambiguous` | 20 | 0 | 0.0000 |
| `cat_pest_sanitation` | 20 | 20 | 1.0000 |
| `multi_cause` | 15 | 4 | 0.2667 |
| `rare_order` | 15 | 10 | 0.6667 |

## 5. Systematic Misclassifications & Documented Measurement Bound

- **Total disagreements:** `57 / 150` (`53 / 145` excluding guidance rows).
- **Cross-thermal-boundary errors:** `20 / 57` errors cross between thermal (`heating_hot_water`, `envelope_moisture_mold`) and non-thermal/other categories.

| Human Label -> Deterministic Label | Count (150) | Count (145) | Share of Errors | Crosses Thermal? | Top Order Numbers |
|---|---:|---:|---:|---|---|
| `lead_asbestos_structural` -> `electrical_fire` | 17 | 16 | 29.8% | NO | `530` (15), `526` (2) |
| `lead_asbestos_structural` -> `other_ambiguous` | 11 | 10 | 19.3% | NO | `504` (3), `801` (2), `536` (2), `810` (1) |
| `envelope_moisture_mold` -> `other_ambiguous` | 9 | 9 | 15.8% | YES | `507` (6), `576` (3) |
| `envelope_moisture_mold` -> `electrical_fire` | 3 | 2 | 5.3% | YES | `510` (2), `742` (1) |
| `other_ambiguous` -> `lead_asbestos_structural` | 3 | 3 | 5.3% | NO | `620` (1), `508` (1), `501` (1) |
| `electrical_fire` -> `lead_asbestos_structural` | 2 | 2 | 3.5% | NO | `501` (2) |
| `heating_hot_water` -> `electrical_fire` | 2 | 2 | 3.5% | YES | `510` (1), `742` (1) |
| `other_ambiguous` -> `electrical_fire` | 2 | 1 | 3.5% | NO | `80` (2) |
| `other_ambiguous` -> `envelope_moisture_mold` | 2 | 2 | 3.5% | YES | `552` (1), `595` (1) |
| `electrical_fire` -> `envelope_moisture_mold` | 1 | 1 | 1.8% | YES | `551` (1) |
| `electrical_fire` -> `other_ambiguous` | 1 | 1 | 1.8% | NO | `1499` (1) |
| `envelope_moisture_mold` -> `heating_hot_water` | 1 | 1 | 1.8% | NO | `878` (1) |
| `heating_hot_water` -> `lead_asbestos_structural` | 1 | 1 | 1.8% | YES | `501` (1) |
| `heating_hot_water` -> `other_ambiguous` | 1 | 1 | 1.8% | YES | `810` (1) |
| `pest_sanitation` -> `envelope_moisture_mold` | 1 | 1 | 1.8% | YES | `895` (1) |

### Representative Misclassification Examples

- **`lead_asbestos_structural` -> `electrical_fire`** (`n=17`):
  - `gold_id=3` [guidance] (`order=526`, `stratum=cat_electrical_fire`, `matched=electrical_fire`): "SECTION 27-2005, 2007 ADM CODE REMOVE THE ILLEGAL FASTENING PAD LOCKABLE HASP AT SCUTTLE HATCH TO ROOF AT PUBLIC HALL..."
  - `gold_id=30` (`order=530`, `stratum=cat_electrical_fire`, `matched=electrical_fire`): "§ 27-2005, 27-2007, 27-2041.1 HMC, §238, § 309; § 107 (2) ( C) MDL AND 28 RCNY §25-171: REPLACE OR REPAIR THE SELF-CL..."
  - `gold_id=34` (`order=530`, `stratum=cat_electrical_fire`, `matched=electrical_fire`): "§ 27-2005, 27-2007, 27-2041.1 HMC, §238, § 309; § 107 (2) ( C) MDL AND 28 RCNY §25-171: REPLACE OR REPAIR THE SELF-CL..."
- **`lead_asbestos_structural` -> `other_ambiguous`** (`n=11`):
  - `gold_id=1` [guidance] (`order=810`, `stratum=cat_other_ambiguous`, `matched=other_ambiguous`): "SECTION 27-2005 ADMIN. CODE: ABATE THE NUISANCE CONSISTING OF STUDS AND SHEETROCK WALLS ERECTED CREATING ROOMS AT CELLAR"
  - `gold_id=42` (`order=509`, `stratum=cat_other_ambiguous`, `matched=other_ambiguous`): "§ 27-2005 ADM CODE PROPERLY SECURE THE LOOSE 2ND, 3RD, AND 4TH WOODEN TREAD AT 2ND STORY INTERMEDIATE LANDING BETWEEN..."
  - `gold_id=50` (`order=504`, `stratum=cat_other_ambiguous`, `matched=other_ambiguous`): "§ 27-2005 ADM CODE PROVIDE HEAVY DUTY LOCK AT VESTIBULE DOOR AT PUBLIC HALL, 1st STORY"
- **`envelope_moisture_mold` -> `other_ambiguous`** (`n=9`):
  - `gold_id=16` (`order=507`, `stratum=cat_other_ambiguous`, `matched=other_ambiguous`): "§ 27-2005 ADM CODE REPAIR THE ROOF SO THAT IT WILL NOT LEAK AT CEILING IN THE PRIVATE HALLWAY LOCATED AT APT 3, 3rd S..."
  - `gold_id=43` (`order=507`, `stratum=cat_other_ambiguous`, `matched=other_ambiguous`): "§ 27-2005 ADM CODE REPAIR THE ROOF SO THAT IT WILL NOT LEAK OVER CEILING IN THE BATHROOM LOCATED AT APT 54A, 5th STOR..."
  - `gold_id=45` (`order=507`, `stratum=cat_other_ambiguous`, `matched=other_ambiguous`): "§ 27-2005 ADM CODE REPAIR THE ROOF SO THAT IT WILL NOT LEAK OVER CEILING IN THE BATHROOM LOCATED AT APT 5C, 5th STORY..."
- **`envelope_moisture_mold` -> `electrical_fire`** (`n=3`):
  - `gold_id=21` (`order=742`, `stratum=cat_electrical_fire`, `matched=electrical_fire`): "§ 27-2070 ADM CODE PROVIDE AN ADEQUATE SUPPLY OF GAS TO THE FIXTURES GAS RANGE IN THE KITCHEN LOCATED AT APT 5D, 5th ..."
  - `gold_id=136` (`order=510`, `stratum=multi_cause`, `matched=electrical_fire|envelope_moisture_mold`): "SECTION 27-2005 ADM CODE & 309 M/D LAW ABATE THE NUISANCE CONSISTING OF CONCEALED WATER LEAK OVER CEILING IN THE BATH..."
  - `gold_id=147` [guidance] (`order=510`, `stratum=multi_cause`, `matched=electrical_fire|envelope_moisture_mold`): "§ 27-2005 ADM CODE & 309 M/D LAW ABATE THE NUISANCE CONSISTING OF CASCADING WATER LEAK AT CEILING IN THE KITCHEN LOCA..."
- **`other_ambiguous` -> `lead_asbestos_structural`** (`n=3`):
  - `gold_id=17` (`order=620`, `stratum=cat_lead_asbestos_structural`, `matched=lead_asbestos_structural`): "§ 27-2056.4(H) AND 27-2056.17 ADM CODE -CORRECT FAILURE TO PROVIDE TO THE DEPARTMENT WITHIN 45 DAYS OF DEMAND ALL REC..."
  - `gold_id=76` (`order=508`, `stratum=cat_lead_asbestos_structural`, `matched=lead_asbestos_structural`): "§ 27-2005 ADM CODE REPAIR THE BROKEN OR DEFECTIVE PLASTERED SURFACES AND PAINT IN A UNIFORM COLOR THE CEILING IN THE ..."
  - `gold_id=127` (`order=501`, `stratum=cat_lead_asbestos_structural`, `matched=lead_asbestos_structural`): "§ 27-2005 HMC: PROPERLY REPAIR OR REPLACE THE BROKEN OR DEFECTIVE MECHANICAL AIR VENT AT EAST WALL IN THE BATHROOM LO..."
- **`electrical_fire` -> `lead_asbestos_structural`** (`n=2`):
  - `gold_id=60` (`order=501`, `stratum=multi_cause`, `matched=lead_asbestos_structural|electrical_fire`): "§ 27-2005 HMC: PROPERLY REPAIR OR REPLACE THE BROKEN OR DEFECTIVE LOWER WINDOW SASH AT FIRE ESCAPE WINDOW IN THE 1st ..."
  - `gold_id=132` (`order=501`, `stratum=multi_cause`, `matched=lead_asbestos_structural|electrical_fire`): "§ 27-2005 HMC: PROPERLY REPAIR OR REPLACE THE BROKEN OR DEFECTIVE WIRE GLASS PANE AT FIRE DOOR. STAIRCASE''A'' AT PUB..."
- **`heating_hot_water` -> `electrical_fire`** (`n=2`):
  - `gold_id=58` (`order=510`, `stratum=cat_electrical_fire`, `matched=electrical_fire`): "§ 27-2005 ADM CODE & 309 M/D LAW ABATE THE NUISANCE CONSISTING OF HOT WATER EXCEDING 130 DEGREES AT ALL FIXTURES IN T..."
  - `gold_id=75` (`order=742`, `stratum=cat_electrical_fire`, `matched=electrical_fire`): "§ 27-2070 ADM CODE PROVIDE AN ADEQUATE SUPPLY OF GAS TO THE FIXTURES TO RANGE IN THE KITCHEN LOCATED AT APT 8C, 8th S..."
- **`other_ambiguous` -> `electrical_fire`** (`n=2`):
  - `gold_id=98` (`order=80`, `stratum=rare_order`, `matched=electrical_fire`): "§ 231 M/D LAW PROVIDE LEGAL SECOND MEANS OF EGRESS AND FILE APPLICATION FOR APPROVAL BEFORE DOING THE WORK IN THE ENT..."
  - `gold_id=146` [guidance] (`order=80`, `stratum=rare_order`, `matched=electrical_fire`): "SECTION 231 M/D LAW PROVIDE LEGAL SECOND MEANS OF EGRESS AND FILE APPLICATION FOR APPROVAL BEFORE DOING THE WORK DOOR..."
- **`other_ambiguous` -> `envelope_moisture_mold`** (`n=2`):
  - `gold_id=72` (`order=552`, `stratum=cat_envelope_moisture_mold`, `matched=envelope_moisture_mold|pest_sanitation`): "§ 27-2010, 2011, 2012 ADM CODE REMOVE THE ACCUMULATION OF REFUSE AND/OR RUBBISH AND MAINTAIN IN A CLEAN CONDITION THE..."
  - `gold_id=74` (`order=595`, `stratum=multi_cause`, `matched=envelope_moisture_mold|pest_sanitation`): "§ 27-2026 ADM CODE REMOVE ALL OBSTRUCTIONS FROM WATER CLOSET ... IN THE BATHROOM LOCATED AT APT 2E, 5th STORY, 2nd AP..."
- **`electrical_fire` -> `envelope_moisture_mold`** (`n=1`):
  - `gold_id=82` (`order=551`, `stratum=cat_envelope_moisture_mold`, `matched=envelope_moisture_mold`): "§ 27-2010, 2011, 2012 ADM CODE CLEANSE AND DISINFECT TO THE SATISFACTION OF THIS DEPARTMENT AFTER REMOVING THE SOOT A..."
- **`electrical_fire` -> `other_ambiguous`** (`n=1`):
  - `gold_id=33` (`order=1499`, `stratum=rare_order`, `matched=other_ambiguous`): "§ 27-2005 HMC: IMMEDIATELY PROVIDE A FIRE GUARD AS DIRECTED BY THE NYC DEPT. OF HOUSING PRESERVATION & DEVELOPMENT (H..."
- **`envelope_moisture_mold` -> `heating_hot_water`** (`n=1`):
  - `gold_id=145` (`order=878`, `stratum=rare_order`, `matched=heating_hot_water|envelope_moisture_mold`): "SECTION 27-2026 ADMIN. CODE: REPAIR THE LEAKY AND/OR DEFECTIVE WATER SUPPLY PIPE HOT VALVE AT CEILING HEATING SYSTEM ..."
- **`heating_hot_water` -> `lead_asbestos_structural`** (`n=1`):
  - `gold_id=77` (`order=501`, `stratum=multi_cause`, `matched=lead_asbestos_structural|heating_hot_water`): "§ 27-2005 HMC: PROPERLY REPAIR OR REPLACE THE BROKEN OR DEFECTIVE RADIATOR VALVE AT NORTH WALL IN THE 1st ROOM FROM N..."
- **`heating_hot_water` -> `other_ambiguous`** (`n=1`):
  - `gold_id=62` (`order=810`, `stratum=cat_other_ambiguous`, `matched=other_ambiguous`): "§ 27-2005 ADMIN. CODE: ABATE THE NUISANCE CONSISTING OF HOT WATER EXCEEDING 130 DEGREES IN THE ENTIRE APARTMENT LOCAT..."
- **`pest_sanitation` -> `envelope_moisture_mold`** (`n=1`):
  - `gold_id=142` (`order=895`, `stratum=cat_envelope_moisture_mold`, `matched=envelope_moisture_mold|pest_sanitation`): "SECTION 27-2026 ADMIN. CODE: REMOVE ALL OBSTRUCTIONS FROM WATER CLOSET ... IN THE BATHROOM LOCATED AT APT 2, 2nd STOR..."

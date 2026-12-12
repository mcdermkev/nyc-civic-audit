# Step 0 Raw Data Profile — Bronx Pilot

- **Raw snapshot:** `2026-12-11`
- **Generated UTC:** `2026-12-11T21:27:29Z`
- **Recommended LL84 Calendar Year:** **2024** — CY2024 selected because CY2025 completeness/volume fell below threshold (ratio=106.6%, valid_eui=84.7%).

## 1. HPD Violations (`wvxf-dwi5`) Status Enumeration (Bronx `boroid = 2`)

- Total rows: **3,406,823**
- Valid 7-digit BIN rows: **3,396,480** | Missing/placeholder BIN rows: **10,343**
- Open Class C total: **174,926** (missing/invalid BIN: **589**)

| `violationstatus` | `currentstatus` | Rows | Share % | Class A | Class B | Class C | No Access | Cert Status |
|---|---|---:|---:|---:|---:|---:|---|---|
| `Close` | `VIOLATION CLOSED` | 1,642,543 | 48.2133% | 303,042 | 818,597 | 515,202 | no | no |
| `Close` | `VIOLATION DISMISSED` | 1,069,479 | 31.3923% | 264,550 | 521,966 | 201,466 | no | no |
| `Open` | `NOV SENT OUT` | 360,187 | 10.5725% | 99,300 | 197,600 | 63,279 | no | no |
| `Open` | `FIRST NO ACCESS TO RE- INSPECT VIOLATION` | 86,248 | 2.5316% | 11,553 | 48,534 | 25,776 | YES | no |
| `Open` | `NOT COMPLIED WITH` | 69,570 | 2.0421% | 14,175 | 32,375 | 22,815 | no | no |
| `Open` | `INFO NOV SENT OUT` | 38,976 | 1.1441% | 0 | 0 | 0 | no | no |
| `Open` | `NOTICE OF ISSUANCE SENT TO TENANT` | 29,156 | 0.8558% | 1,713 | 2,310 | 25,133 | no | no |
| `Open` | `DEFECT LETTER ISSUED` | 22,605 | 0.6635% | 43 | 7,123 | 15,272 | no | no |
| `Close` | `VIOLATION WILL BE REINSPECTED` | 20,069 | 0.5891% | 4,111 | 9,368 | 6,533 | no | no |
| `Open` | `CIV14 MAILED` | 16,559 | 0.4861% | 3,052 | 9,425 | 4,082 | no | no |
| `Open` | `NOV CERTIFIED LATE` | 13,113 | 0.3849% | 1,067 | 7,303 | 4,742 | no | YES |
| `Open` | `INVALID CERTIFICATION` | 11,712 | 0.3438% | 1,980 | 5,886 | 3,846 | no | YES |
| `Open` | `NOV CERTIFIED ON TIME` | 6,871 | 0.2017% | 1,890 | 3,267 | 1,714 | no | YES |
| `Open` | `VIOLATION WILL BE REINSPECTED` | 6,501 | 0.1908% | 818 | 2,484 | 3,163 | no | no |
| `Open` | `FALSE CERTIFICATION` | 3,941 | 0.1157% | 515 | 1,937 | 1,489 | no | YES |
| `Open` | `SECOND NO ACCESS TO RE-INSPECT VIOLATION` | 2,172 | 0.0638% | 472 | 1,171 | 494 | YES | no |
| `Open` | `CERTIFICATION POSTPONMENT GRANTED` | 2,094 | 0.0615% | 124 | 679 | 1,291 | no | YES |
| `Open` | `CERTIFICATION POSTPONMENT DENIED` | 1,917 | 0.0563% | 163 | 1,122 | 632 | no | YES |
| `Open` | `VIOLATION OPEN` | 1,283 | 0.0377% | 224 | 595 | 464 | no | no |
| `Close` | `FIRST NO ACCESS TO RE- INSPECT VIOLATION` | 747 | 0.0219% | 129 | 479 | 139 | YES | no |
| `Open` | `LEAD DOCS SUBMITTED, NOT ACCEPTABLE` | 607 | 0.0178% | 0 | 79 | 528 | no | no |
| `Open` | `LEAD DOCS SUBMITTED, ACCEPTABLE` | 173 | 0.0051% | 0 | 31 | 142 | no | no |
| `Open` | `VIOLATION REOPEN` | 80 | 0.0023% | 5 | 11 | 64 | no | no |
| `Close` | `NOT COMPLIED WITH` | 72 | 0.0021% | 21 | 47 | 4 | no | no |
| `Close` | `LEAD DOCS SUBMITTED, ACCEPTABLE` | 40 | 0.0012% | 0 | 21 | 19 | no | no |
| `Close` | `LEAD DOCS SUBMITTED, NOT ACCEPTABLE` | 25 | 0.0007% | 0 | 1 | 24 | no | no |
| `Close` | `FALSE CERTIFICATION` | 23 | 0.0007% | 19 | 4 | 0 | no | YES |
| `Close` | `NOV CERTIFIED LATE` | 20 | 0.0006% | 6 | 11 | 3 | no | YES |
| `Close` | `SECOND NO ACCESS TO RE-INSPECT VIOLATION` | 14 | 0.0004% | 7 | 0 | 7 | YES | no |
| `Close` | `NOV CERTIFIED ON TIME` | 12 | 0.0004% | 4 | 4 | 4 | no | YES |
| `Open` | `VIOLATION CLOSED` | 7 | 0.0002% | 1 | 6 | 0 | no | no |
| `Close` | `NOV SENT OUT` | 3 | 0.0001% | 3 | 0 | 0 | no | no |
| `Open` | `VIOLATION DISMISSED` | 2 | 0.0001% | 1 | 1 | 0 | no | no |
| `Close` | `INFO NOV SENT OUT` | 1 | 0.0% | 0 | 0 | 0 | no | no |
| `Close` | `VIOLATION OPEN` | 1 | 0.0% | 0 | 1 | 0 | no | no |

## 2. LL84 (`5zyy-y8am`) Bronx Calendar Year Comparison

| Year | All Bronx Rows | Multifamily Rows | Distinct MF Property IDs | Non-Null EUI (%) | Valid EUI 0<EUI<=1000 (%) | Implausible EUI (<=0 or >1000) | EUI > 500 | Non-Null GHG |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2022 | 6,018 | 4,347 | 4,319 | 4,229 (97.29%) | 4,224 (97.17%) | 5 | 4 | 4,327 |
| 2023 | 6,522 | 4,768 | 4,712 | 4,421 (92.72%) | 4,417 (92.64%) | 4 | 9 | 4,580 |
| 2024 | 6,822 | 4,904 | 4,904 | 4,247 (86.6%) | 4,238 (86.42%) | 9 | 6 | 4,249 |
| 2025 | 7,355 | 5,229 | 5,229 | 4,433 (84.78%) | 4,429 (84.7%) | 4 | 8 | 4,436 |

## 3. Campus, Multi-BIN, Multi-BBL & PLUTO (`64uk-42ks`) Overlap (CY2024 vs CY2025 MF)

| Year | MF Rows | Campus Parent/Child | Multi-BIN (`;`/`,`/space) | Multi-BBL | Missing/Placeholder BIN | Unmatched PLUTO | `numbldgs = 1` | `numbldgs > 1` | Clean Candidate Rows (Distinct BINs) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2024 | 4,904 | 998 | 421 (383 `;`, 14 `,`) | 125 | 2 | 166 | 3,967 | 770 | 3,692 (3,447) |
| 2025 | 5,229 | 1,224 | 376 (341 `;`, 13 `,`) | 109 | 3 | 149 | 4,074 | 1,005 | 3,841 (3,625) |

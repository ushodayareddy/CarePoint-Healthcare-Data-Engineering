# Day 10 – CarePoint Healthcare Data Engineering
**Gunda Jyothsna Sree | Data Ingestion & Data Quality Engineer | Missions A, B & F**

## Work completed
Implemented a modular deterministic Python/Pandas solution for data generation, source profiling, standardisation, conservative patient identity resolution, referential/financial validation, row-level quarantine, source quality scorecards, the SCD Type 2 patient history and reproducible corrected rerun. I prepared the two clean batches in the agreed warehouse schema, with doctor masters and the resolved patient cross-reference. Only synthetic identifiers and operational metadata are used.

## Evidence and results
| Metric | Actual independent reference execution |
|---|---:|
| Original source records (two batches) | 53,770 |
| Initial accepted / rejected / duplicate / unresolved | 53,730 / 28 / 3 / 9 |
| Initial critical row findings | 38 |
| Corrected reissue records accepted | 53,750 |
| Corrected critical findings / quarantines | 0 / 0 |
| Clean full snapshot batch 001 (warehouse rows) | 56,571 |
| Clean incremental batch 002 (keyed delta rows) | 2,579 |
| Final warehouse-ready snapshot rows / tables | 59,105 / 12 |
| Canonical patients / source mappings | 5,400 / 5,501 |
| SCD history versions / patients with change | 5,440 / 40 |
| Late lab result updates | 3 |
| Successful payment amount before / after replay (synthetic units) | 5,605,420.00 / 5,605,420.00 |
| New rows on keyed replay | 0 |
| Independent automated tests | 42 passed (including 11 review regressions) |
| Team source-map full snapshot validations | 2 passed |

## Assigned incident cards
**Patient identity collision (13):** the literal ID PAT000001 occurs in CAREPOINT and SATELLITE for different synthetic people. Names, DOB and phone tokens prove distinct identities, and both source namespace mappings remain separate. A same-namespace conflicting ID is quarantined rather than merged. Exact synthetic aliases link to one canonical patient. Name-only or incomplete identity evidence is unresolved.

**Invalid chronology (19):** a consultation end earlier than its start and discharge earlier than admission are rejected with dedicated reason codes. The dirty delivery is blocked and rows depending on an invalid visit are rejected or unresolved. A simulated source reissue restores known synthetic source truth, preserves dirty inputs, records source-row hash changes, and passes critical checks. Keyed replay does not change the final snapshot hash or payment total.

## Governance, integration and learning
I used repeatable generation, strict file and column contracts, source namespace keys, explicit status normalization, exact decimal arithmetic, critical/warning-level controls and source run evidence. I learned how to prevent unsafe identity merging, separate data defects from legitimate reconciliation exceptions, preserve history with SCD Type 2 and support safe incremental handoff.

The evidence is a local file-level run and reference source-map preflight, not a persistent MySQL or Streamlit test. Usha owns warehouse loading, incremental ETL/CDC and integration; Shreya owns SQL reconciliation, analytics and dashboard. The clean inputs are ready for integration, with publication pending financial reconciliation sign-off. No team files were overwritten. The unchanged reference related loader rejects changed existing lab/bill keys. The required current integration path is a fresh empty warehouse full-load from the final combined snapshot. The batch 002 delta is a file-level simulation, not proof of MySQL incremental success. Any future related-table incremental loading requires separately tested update-aware handling by the warehouse owner.

See the source contracts, code, `Evidence/Jyothsna/` logs and `outputs/Jyothsna/` reports. Personal Windows screenshots and GitHub commits are collected by the contributor after executing this overlay.

## PR #2 review remediation
Addressed source safety, metadata-only quarantine, spreadsheet-safe exports, cross-batch identity conflicts, patient/visit consistency, chronological SCD history, status/date logic, atomic writes, locked staging and recovery. Source-level regression evidence is in the review logs. The existing clean CSV contents and finance totals were unchanged. Automated review approval and live team integration are not claimed.

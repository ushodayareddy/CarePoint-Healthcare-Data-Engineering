# PR #2 review corrections — Missions A, B and F

Scope: source-level synthetic data ingestion and quality. No warehouse schema or teammate ETL changes.

| Review concern | Remediation and evidence |
|---|---|
| Raw payloads in quarantine and external data handling | Fixed-scenario byte verification in both normal and raw-only runs; only synthetic row metadata, disposition and SHA-256 in quarantine. |
| Admission patient vs visit mismatch | Require matching canonical patient in visit and admission, including snapshot checks. |
| Earlier cross-reference masks current identity conflict | Track invalid patient keys for each batch and block dependent records even when an old mapping exists. |
| State/time contradictions | Bidirectional lab status/time and admission status/discharge validation. |
| CSV spreadsheet formulas | Reject formula-leading source text; neutralise formula-leading text when exporting reports. Raw synthetic fixture bytes are deliberately preserved. |
| Failed/interrupted runs publish partial results | Stage data and reports; require corrected critical-gate, incident and replay success before promotion. Swap the complete clean directory with previous-tree recovery. Manifest verifies the delivered files. Reports are individually atomic, not a cross-directory transaction. |
| Related loader cannot apply changed existing keys | Existing reference loader: require a fresh empty warehouse full-load from the combined snapshot. Do not load batch 002 separately with the reference related loader; future update-aware integration belongs to the warehouse owner. |
| Out-of-order SCD history | Retain timestamped attribute events; rebuild chronological intervals and preserve newest current profile. |
| Interrupted writes | Atomic same-directory CSV/JSON/raw writes with flush and replacement. |
| Concurrent pipeline runs | Nonblocking per-project Windows/POSIX OS lock; concurrent invocation fails before processing. |

The independent review-fix run completed 42 tests (31 prior plus 11 regressions). Source-map full snapshot preflight passed for both snapshots; no database writes were made. All 22 original raw CSVs and the 36 clean CSVs are byte-identical to the previous package. The existing two clean batches and combined handoff do not need replacement. Both corrected batches contain zero critical defects, with 3 late lab results retained. The final snapshot remains 59,105 rows, 5,400 patients, 5,501 identity mappings, 5,440 SCD versions and 5,605,420.00 successful payment units; replay writes zero new rows.

Review logs and file hashes: Evidence/Jyothsna/review_*. Windows users must rerun run_jyothsna.cmd to capture their local output. Do not start warehouse ingestion while the pipeline is running. Use the regenerated combined snapshot and verify DELIVERY_READY.json; downstream publication is PENDING. Reference source validation and automated tests do not establish Sourcery approval or live MySQL integration.

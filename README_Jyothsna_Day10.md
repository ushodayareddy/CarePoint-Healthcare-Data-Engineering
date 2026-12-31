# CarePoint – Jyothsna | Day 10 (Missions A, B & F)

**Role:** Data Ingestion & Data Quality Engineer. **Branch:** `jyothsna-data-ingestion-quality`.
This is a local, synthetic operational data engineering implementation. No clinical diagnosis, real patient records, external services or database credentials are used.

## Run on Windows (project root, active Python 3.11 venv)

```cmd
python -m src.quality.jyothsna_pipeline
python -m unittest discover -s tests -p "test_jyothsna_quality.py" -v
```

No additional dependencies beyond the shared requirements (Pandas + Python standard library). The runner generates deterministic inputs if absent, verifies existing raw bytes instead of overwriting them, profiles and validates two batches, blocks the initial dirty delivery, creates an explicit synthetic source reissue, produces warehouse-shaped candidate files, verifies the identity/chronology incidents and demonstrates a keyed replay. Running again regenerates the same business data and payment totals. `--raw-only` profiles ONLY the byte-verified fixed synthetic scenario and does not replace warehouse-facing files. All other feeds, including real healthcare data, are prohibited. The fixed demo rejects altered inputs before processing any rows. Source reissue is a simulation using generator truth, not an approval by a real data steward.

## Deliverables and folder map

| Path | Purpose |
|---|---|
| `data/raw/batch_001/`, `data/raw/batch_002/` | Original dirty synthetic 11 source CSVs (10 PDF sources plus doctor master) |
| `data/corrected/Jyothsna/batch_001/`, `batch_002/` | Separate deterministic source-reissue inputs; original raw remains untouched |
| `data/clean/batch_001/` | Full accepted snapshot, 12 warehouse input CSVs |
| `data/clean/batch_002/` | Keyed delta for file-level replay / future tested update-aware loaders (three lab-result updates and one bill correction); 12 CSVs |
| `data/clean/snapshot_after_batch_002/` | Combined complete snapshot for structural checking/full-load integration |
| `data/quarantine/Jyothsna/initial/` | Metadata-only rejected/unresolved/duplicate record locators, source row numbers, reason codes and SHA-256 (no raw payload) |
| `data/quarantine/Jyothsna/corrected/` | Header-only quarantine after simulated correction (zero rejected rows) |
| `outputs/Jyothsna/initial/`, `corrected/` | Pandas source/column profiles, rule findings, record accounting, standardisation audit, batch scorecards, SCD history and summaries |
| `outputs/Jyothsna/first_pass_clean/` | Isolated initial candidate data; DO NOT publish |
| `Evidence/Jyothsna/` | Source checksums, reissue audit, incident/replay results, validation and automated test evidence |
| `docs/Jyothsna_Data_Contract.md` | Field/grain/namespace, status and integration agreement |
| `reports/Jyothsna_Day10_Individual_Contribution.md` | Individual report |
| `src/generation/jyothsna_generate.py` | Deterministic synthetic source generation |
| `src/profiling/jyothsna_profile.py` | Pandas source profiling |
| `src/cleaning/jyothsna_clean.py` | Standardisation, identity resolution, relationship checks and quarantine |
| `src/quality/jyothsna_contract.py`, `jyothsna_pipeline.py` | Contracts, validation orchestration, scorecards, SCD Type 2, quality gate and replay |
| `tests/test_jyothsna_quality.py` | Independent tests (no MySQL needed) |

## Results (reference run)

* Raw input: batch 001 51,390 source rows, batch 002 2,380 source rows. Initial source quality gate BLOCKED (38 critical row findings and 40 nonaccepted rows, including exact duplicate/replay rows). One valid row can produce a canonical master and source identity mapping; the warehouse counts are not the original file-row totals.
* Corrected source reissue: 51,371 + 2,379 accepted rows, 0 critical defects. Optional attributes and operational quantity variations remain warnings, and three late lab results remain traceable. Source quality status WARNING; trusted publication **PENDING** downstream financial reconciliation and the team lead's sign-off.
* Full clean batch 001: 56,571 rows across 12 files; batch 002: 2,579 keyed delta rows; final snapshot: 59,105 rows across 12 files (updates replace earlier versions, not double-counted).
* SCD Type 2: 5,440 history rows for 5,400 canonical patients, 40 changed patients. Replay: 0 new writes; successful payment total 5,605,420.00 synthetic monetary units unchanged.
* 42 standalone automated tests passed in the independent review-fix run (31 original + 11 regression tests); reference team structural preflight passed on batch 001 and the final snapshot. The original Windows evidence records 31 tests; rerun the Windows script to obtain current local evidence.

## Team handoff

**Required integration mode with the current reference loader:** initialise a new, empty warehouse and full-load the final combined snapshot (`data/clean/snapshot_after_batch_002/`) only, after running the pipeline and checking its delivery manifest. Do NOT load batch 002 as a related-table increment using the current reference loader: it rejects changing existing lab/bill keys. The two committed batches remain useful for file-level demonstrations, not evidence of successful incremental MySQL loading. Coordinate with the team leader before any database changes.

Usha's branch reference: commit `34e551dd624e79dc6f49936c57b7fdb00a69ced4`.
On that branch or after merging the reference modules, run from the project root:

```cmd
python -m src.etl.source_map --snapshot data/clean/batch_001
python -m src.etl.source_map --snapshot data/clean/snapshot_after_batch_002
```

The source mapper is a complete-snapshot validator: do not apply it independently to delta batch 002. The reference related loader `warehouse19.load_related` accepts inserts/replays but rejects changed existing business keys. Any future incremental related-table loading requires independently implemented and tested update-aware behaviour by the warehouse owner. Blank optional links need SQL NULL rather than empty strings. Operational `updated_at` is a source timestamp for incremental integration; reference related loader currently ignores it. No SQL schema changes or team ETL files have been made.

## Review hardening

CSV and JSON writes use temporary sibling files and atomic replacements. A per-project OS lock prevents overlapping pipeline runs. Deliveries are staged; the corrected critical gate, incident checks and replay must pass before clean delivery promotion. The previous complete clean tree is retained on gate failures; an interrupted directory swap is recovered on the next locked run. The generated `DELIVERY_READY.json` in the combined snapshot carries file checksums and the required integration mode; only a complete verified manifest is authoritative. Other report files are individually atomic, not a single cross-folder transaction. Do not run warehouse loading while the source pipeline is active. Formula-leading text is rejected or made inert in CSV reports; quarantine excludes raw payloads. Late patient events are inserted into ordered SCD history without rolling back the current canonical profile. See `docs/Jyothsna_Sourcery_PR2_Review_Fixes.md`.

## Version control

Use the personal branch; do not merge to main. Commit original data, two clean deliveries, code, test reports and concise evidence. The full combined snapshot, corrected reissue files, and detailed duplicate intermediate reports are reproducible and locally available but ignored by Git to keep the pull request manageable. Do not force-add ignored outputs. Capture your own Windows execution screenshots in `Screenshots/Jyothsna/` and add them separately. Existing team placeholder is spelled Jyosthna; these individual evidence paths use the correct spelling Jyothsna. The archive is a contribution overlay, not a complete replacement repository.

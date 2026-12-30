# CarePoint Healthcare Data Engineering
## Individual contribution and testing report

**Ushodaya Namala · Day 10 · Missions C and D**

[Pull request #1](https://github.com/ushodayareddy/CarePoint-Healthcare-Data-Engineering/pull/1) · [Validation evidence at a42273f](https://github.com/ushodayareddy/CarePoint-Healthcare-Data-Engineering/blob/a42273f/Evidence/Ushodaya/21_Pipeline_Validation.txt) · [Branch snapshot at 9bb7460](https://github.com/ushodayareddy/CarePoint-Healthcare-Data-Engineering/tree/9bb7460)

**All five validation stages passed.** The local MySQL test session recorded 21 passing tests in 0.52 seconds with no failures, errors or skips. The demonstrations used synthetic inputs and temporary MySQL tables. The team’s cleaned datasets and persistent load remain to be verified.

### Warehouse design

I built 18 tables for patient identity, clinical events, finance and pipeline controls. MySQL metadata reported 227 columns, 104 indexes and 15 foreign keys. The dispensing relationship matches both the prescription key and medicine code. That composite key explains why the diagram has 16 column links.

I generated the [ER diagram](../docs/ER_Diagram.pdf), [data dictionary](../docs/Data_Dictionary.xlsx) and [table grain definitions](../docs/Table_Grain_and_Relationships.md) from the schema. The [architecture diagram](../docs/Architecture.pdf) distinguishes tested components from planned integration.

### Loading and recovery

I implemented modular extraction, transformation and loading with a per-source batch sequence. Target changes, the checkpoint and successful run counts commit together. When a source fails, the application rolls back its writes and records the failure separately.

| Patient and department run | Read | Inserted | Updated | Skipped |
|---|---:|---:|---:|---:|
| Full snapshot | 4 | 4 | 0 | 0 |
| Incremental batch | 4 | 2 | 2 | 0 |
| Same batch replayed | 4 | 0 | 0 | 4 |

The [orchestrator](../Evidence/Ushodaya/16_Pipeline_Orchestration.txt) verified that replay left three patients, three departments and both checkpoints unchanged.

In the [recovery simulation](../Evidence/Ushodaya/17_Failure_Recovery.txt), I interrupted a department load after two writes. Rollback preserved the two baseline records and checkpoint 1. Retry inserted one row, updated one and advanced the checkpoint to 2. Replay skipped both rows. The failed run was intentional.

### Cross-table validation

The [mapping check](../Evidence/Ushodaya/20_Source_To_Target.txt) validated 12 synthetic inputs without writing to MySQL. In a separate [related-load test](../Evidence/Ushodaya/19_Warehouse_Loading.txt), a missing bill caused the ten related tables to roll back. Correcting the reference produced 14 rows across 12 business tables. Replay skipped all ten related rows. The single bill and its successful payment each totalled 750.00, leaving a difference of 0.00.

### Automated test results

| Test module | Coverage | Passed |
|---|---|---:|
| [Warehouse](../tests/test_warehouse.py) | Schema, keys, indexes and storage | 1 |
| [Transactions](../tests/test_atomic_load.py) | Commit, rollback and active transaction protection | 3 |
| [ETL](../tests/test_mission_d.py) | Full and incremental loads, retry, replay, invalid or missing input, batch order, watermark and audit counts | 9 |
| [Related loads](../tests/test_warehouse19.py) | Rollback, replay and payment balance | 1 |
| [Source mapping](../tests/test_source_map.py) | Aliases, missing inputs, duplicates, orphan payments, medicine mismatches and unresolved identities | 7 |
| **Total** | **Python 3.11.18 · pytest 9.2.0** | **21** |

The original 13 tests grew to 14 with the related-load test and 21 with seven mapping tests. The [standalone suite](../Evidence/Ushodaya/20_Integration_Tests.txt) took 0.59 seconds. The [consolidated run](../Evidence/Ushodaya/21_Pipeline_Validation.txt) recorded 0.52 seconds for pytest alone.

| Consolidated stage | Result | Elapsed |
|---|---|---:|
| Source mapping | Pass | 0.06 s |
| Full load, delta and replay | Pass | 0.36 s |
| Rollback and recovery | Pass | 0.21 s |
| Related loads and reconciliation | Pass | 0.26 s |
| Schema and suite including startup | Pass | 1.68 s |

### Reproduction and handoff

In the configured repository, run `python -m src.etl.validate_pipeline` from the project root. The runner rewrites the local validation log. The evidence archive excludes private database configuration.

Before final integration, confirm the [source mapping](../docs/Source_to_Target.md), especially the doctor master and resolved patient cross-reference. Verify the persistent load, reconcile source totals and repeat the batch. The fixture results alone cannot establish full patient journey coverage, department reconciliation or dashboard accuracy.

# CarePoint Healthcare Data Engineering

**Day 10 capstone · Healthcare operations and patient journey intelligence**

CarePoint links patient registrations, appointments and visits to clinical services, admissions, bills and payments. The Python ETL modules load a MySQL warehouse and track which batches succeeded, which failed and where processing can resume.

**Latest recorded local validation** · [5 of 5 stages passed and 21 tests passed](Evidence/Ushodaya/21_Pipeline_Validation.txt) · 0 failures, errors or skips

[Run validation](#run-validation) · [Warehouse model](#warehouse-model) · [Recovery](#recovery) · [Team integration](#team-integration)

## Architecture

![CarePoint data flow showing the tested ETL path, verified warehouse schema and pending integration stages](docs/Architecture.png)

[Architecture PDF](docs/Architecture.pdf) · [Editable Graphviz diagram](docs/Architecture.dot)

The schema checks inspect the configured MySQL database. The demonstrations use synthetic inputs and session-local temporary tables. Each stage runs independently. The full team dataset, persistent cross-table loads and Streamlit dashboard still need integrated validation.

## Run validation

Run these commands from the repository root on the warehouse implementation branch. The recorded run used Python 3.11.18, pytest 9.2.0 and MySQL.

### First-time setup

1. Create and activate a Python environment. For macOS or Linux, use the commands below. If an environment is already active, keep it.
2. Install the project dependencies. The validation path uses MySQL Connector/Python and pytest. Follow the imports and configuration in [database.py](config/database.py) for any additional connection dependencies. Keep credentials outside Git.
3. On a fresh local MySQL instance, review and execute the four SQL scripts below in order using a setup account. Skip initialization on an existing configured warehouse. Confirm the application connection selects the intended schema and can read metadata and create temporary tables.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install mysql-connector-python pytest
```

| Order | SQL script |
|---|---|
| 1 | [Database setup](sql/01_create_database.sql) |
| 2 | [Master and identity tables](sql/02_master_tables.sql) |
| 3 | [Operational and financial tables](sql/03_operational_tables.sql) |
| 4 | [ETL and quality controls](sql/04_control_tables.sql) |

### Run all five stages

```bash
python -m src.etl.validate_pipeline
```

The runner prints a summary and replaces the local [validation log](Evidence/Ushodaya/21_Pipeline_Validation.txt). A successful run ends with `5/5 stages passed`. A failed stage, missing test group or skipped test returns a nonzero exit code. Use the individual commands to investigate a stage.

| Stage | Command | What to check |
|---|---|---|
| Source mapping | `python -m src.etl.source_map` | Required headers, business keys and references across 12 inputs |
| Incremental ETL | `python -m src.etl.orchestrate` | Inserts, updates, replay, checkpoint values and run counts |
| Recovery | `python -m src.etl.failure_recovery` | Rollback, restart and recovery log after an intentional interruption |
| Related records | `python -m src.etl.warehouse19` | Orphan rejection, transaction rollback and payment balance |
| Automated tests | `python -m pytest tests/ -v` | Schema, transactions, loaders and source mapping |

## Warehouse model

The [data dictionary](docs/Data_Dictionary.md) records **18 tables, 227 columns, 15 foreign keys and 104 indexes**. The dispensing relationship uses both the prescription key and medicine code, giving 16 column links across 15 constraints.

| Area | Tables |
|---|---|
| Identity and reference | `department`, `doctor`, `patient`, `patient_cross_reference` |
| Clinical operations | `appointment`, `visit`, `lab_order`, `prescription`, `pharmacy_dispensing`, `admission` |
| Finance | `bill`, `payment` |
| Controls | `etl_run_control`, `etl_watermark`, `quarantine_records`, `data_quality_results`, `recovery_log`, `publication_status` |

[ER diagram PDF](docs/ER_Diagram.pdf) · [ER diagram PNG](docs/ER_Diagram.png) · [Excel dictionary](docs/Data_Dictionary.xlsx) · [Table grain and relationships](docs/Table_Grain_and_Relationships.md)

## Incremental loading

The [Mission D loader](src/etl/mission_d.py) processes patient and department masters using [batch configuration](config/mission_d.json). A per-source sequence records the last committed batch. Replaying an earlier or equal sequence skips its rows. Send corrections in a new sequence.

| Two-source demonstration | Read | Inserted | Updated | Skipped |
|---|---:|---:|---:|---:|
| Initial snapshot | 4 | 4 | 0 | 0 |
| Incremental batch | 4 | 2 | 2 | 0 |
| Replay | 4 | 0 | 0 | 4 |

[ETL notes](docs/Mission_D.md) · [Orchestration evidence](Evidence/Ushodaya/16_Pipeline_Orchestration.txt)

## Recovery

The [transaction helper](src/etl/atomic_load.py) commits a source's target writes, checkpoint and success counts together. A failed source rolls back its changes and records the failure separately. A previously committed source stays committed.

The [recovery demonstration](Evidence/Ushodaya/17_Failure_Recovery.txt) interrupts a department batch after two writes. Rollback preserves the original two rows and checkpoint 1. A successful retry produces three rows and checkpoint 2. Replay creates zero duplicates. One failed run is intentional.

A [separate warehouse demonstration](Evidence/Ushodaya/19_Warehouse_Loading.txt) rejects an orphan payment and rolls back ten related tables. The corrected input produces 14 rows across 12 business tables. The single bill and successful payment both total 750.00. [Scope and limitations](docs/Step19.md)

## Team integration

Use the [source-to-target agreement](docs/Source_to_Target.md) to prepare a complete cleaned snapshot. The ten project feeds need two supporting inputs for this loader, `doctor_master.csv` and `patient_cross_reference.csv`. Confirm resolved canonical patient IDs and consistent source namespaces before the handoff.

```bash
python -m src.etl.source_map --snapshot data/clean/batch_001
```

This check reads files without writing to MySQL. It expects all referenced parents in the snapshot. Incremental batches may depend on earlier records and need separate checks.

Before publishing results, reconcile the persistent warehouse with source counts and financial totals, verify patient journey links, review exceptions and validate dashboard metrics against SQL. Keep patient records and credentials out of shared logs and screenshots.

## Contribution and evidence

[Ushodaya Namala · Missions C and D](reports/Ushodaya_Contribution_and_Testing.md) · [Pull request #1](https://github.com/ushodayareddy/CarePoint-Healthcare-Data-Engineering/pull/1) · [Execution logs](Evidence/Ushodaya/) · [Screenshots](Screenshots/Ushodaya/)

The individual report captures the earlier 13-test run. The [expanded suite](Evidence/Ushodaya/20_Integration_Tests.txt) adds one related-load test and seven mapping tests for a total of 21.

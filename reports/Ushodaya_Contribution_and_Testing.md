# CarePoint Healthcare Data Engineering
## Individual contribution and testing report

**Ushodaya Namala · Day 10 · Missions C and D**

[Pull request #1](https://github.com/ushodayareddy/CarePoint-Healthcare-Data-Engineering/pull/1) · [Tested revision](https://github.com/ushodayareddy/CarePoint-Healthcare-Data-Engineering/tree/a511e03) · Branch `ushodaya-warehouse-etl-integration` → `main`

**13 of 13 local MySQL tests passed in 0.44 seconds.** Replaying the incremental batch skipped all four input rows. The failure test confirmed that a rejected batch left both the previous records and the checkpoint intact.

The pull request was open at capture, with eight commits and 51 changed files. GitHub showed zero checks and no reviews. The results below come from the local pytest run on macOS with Python 3.11.18 and pytest 9.2.0.

## Mission C · Warehouse and transaction handling

I configured MySQL connectivity and implemented master, operational and control tables. I generated the ER diagram, Excel and Markdown data dictionaries, and documentation describing what each row represents. I also implemented a transaction helper that commits related writes together and rolls back on failure.

| MySQL metadata | Observed |
|---|---:|
| Tables | 18 |
| Columns | 227 |
| Foreign key constraints | 15 |
| Column links | 16 |
| Indexes including primary and unique keys | 104 |

The dispensing table references a prescription through both prescription_key and medicine_code. This composite foreign key accounts for the extra column link.

## Mission D · Patient and department loads

I implemented configurable CSV extraction, validation and loading for patient and department masters. Each source tracks the last completed batch sequence. Target writes, checkpoint changes and successful run counts commit together. If validation fails, the loader rolls back those changes and records the failure separately.

### Demonstration results

The demonstration used synthetic CSV fixtures and temporary MySQL tables. Counts combine the two sources.

| Execution | Read | Inserted | Updated | Skipped | Rejected |
|---|---:|---:|---:|---:|---:|
| Initial full batch | 4 | 4 | 0 | 0 | 0 |
| Incremental batch | 4 | 2 | 2 | 0 | 0 |
| Same incremental batch replayed | 4 | 0 | 0 | 4 | 0 |

The demonstration ended with three patients, three departments, six run-control entries and two watermarks. The small fixtures isolate changes in individual records. They do not measure throughput at full dataset size.

## Automated test results

| # | Check | Result |
|---:|---|---|
| 1 | Warehouse schema and constraint checks | Pass |
| 2 | Commit both target and checkpoint | Pass |
| 3 | Roll back both writes on duplicate, preserve the earlier batch and retry | Pass |
| 4 | Preserve an existing transaction | Pass |
| 5 | Load both sources in full | Pass |
| 6 | Insert new records and update existing records | Pass |
| 7 | Skip an already committed batch without changing records | Pass |
| 8 | Reject an invalid department flag | Pass |
| 9 | Record a missing source file as a failed run | Pass |
| 10 | Preserve the latest watermark on stale input | Pass |
| 11 | Roll back a failed incremental batch and retry after correction | Pass |
| 12 | Block incremental loads without a baseline or with a sequence gap | Pass |
| 13 | Verify run counts, status and completion times | Pass |

### Reproduce from the repository root

Use the configured MySQL warehouse with temporary table privileges and the project virtual environment.

```bash
python -m src.etl.mission_d
python -m pytest tests/ -v
```

### Evidence and commit history

| Work | Commits |
|---|---|
| Connectivity and warehouse implementation | `e947731`, `9559f30` |
| ER diagram and layout | `be5eabd`, `6d8d4f9` |
| Data dictionary and table grain | `27749e1` |
| Transaction handling | `8c0a7f4` |
| Modular ETL and automated tests | `dec8b58`, `a511e03` |

- [Warehouse dictionary](../docs/Data_Dictionary.md) · [ER diagram](../docs/ER_Diagram.pdf) · [Table grain](../docs/Table_Grain_and_Relationships.md)
- [Transaction tests](../Evidence/Ushodaya/09_Transaction_Validation.txt) · [ETL demonstration](../Evidence/Ushodaya/10_Modular_ETL_Demo.txt) · [Full test log](../Evidence/Ushodaya/12_Advanced_ETL_Tests.txt)

## Remaining integration work

Confirm the cleaned patient feed supplies a resolved canonical_patient_id and the expected timestamp format. Verify both batch mappings before loading persistent tables. Reconcile source counts with inserted, updated, skipped and rejected rows, then replay the same batch and verify that target counts and watermarks remain unchanged. Team dataset integration and persistent loading remain unverified.

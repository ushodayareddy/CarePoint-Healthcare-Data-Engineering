# CarePoint · Mission D
Run `python -m src.etl.mission_d` from the project root with Step 9 installed. MySQL needs temporary table privileges. Each invocation creates fresh, session-only copies of four table structures. The small synthetic inputs exercise each branch deterministically. They do not represent the final dataset or measure throughput.

## Input agreement
Use the CSV headers in tests/fixtures/mission_d. Clean patient input must carry a canonical_patient_id from identity resolution, one row per canonical identity per batch. Keep source IDs in the upstream cross-reference. Use ISO dates and UTC timestamps without an offset, to whole seconds. Do not substitute unverified raw patient IDs. The department feed uses department_id and a boolean active_flag.

## Checkpoint and recovery
Batches are immutable, numbered in arrival order starting at 001. The first full snapshot inserts or updates without deleting existing keys. Later files contain changes. Each filename has a last_source_sequence watermark. Process one writer at a time. Previously committed sequences skip all rows. Corrections need a new sequence configured in config/mission_d.json. Patient versions older than the stored timestamp are skipped. Department changes follow batch order.

A source commits its records, checkpoint and final counts together. If validation exceeds the configured threshold (zero by default), changes roll back and a separate transaction records FAILED. Fix the uncommitted input and retry. A successful sibling source remains committed. An interrupted process may leave RUNNING for operator review.

## Warehouse mode
Only after checking the team mappings and clean data, place full-size exports in data/clean/batch_001 and deltas in data/clean/batch_002. Run with --live-batch batch_001 and then --live-batch batch_002 to write persistent rows. Never copy demo files to the clean folder. Verify run-control counts and watermarks against the source totals. Raw files remain unchanged.

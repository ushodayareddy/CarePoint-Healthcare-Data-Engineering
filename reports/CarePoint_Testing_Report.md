# CarePoint | Integrated testing report

**Evidence revision 0f96e7e · Python 3.11.18 · MySQL 8.4.13 · pytest 9.2.0**

Two separate invocations recorded **79 passing tests, 13 skipped tests and zero failures**. The combined run also reported 12 passing subtests, excluded from the 79.

| Run | Passed | Skipped | Failed | Duration |
|---|---:|---:|---:|---:|
| [Combined team suite](../Evidence/Ushodaya/29_Combined_Team_Tests.txt) | 64 | 13 | 0 | 11.10 s |
| [Shared snapshot acceptance](../Evidence/Ushodaya/29_Shared_Warehouse_Acceptance.txt) | 15 | 0 | 0 | 2.12 s |

Twelve skipped cases require carepoint_shreya_demo. One requires carepoint_shreya_handoff. Neither database was selected during the shared run. The 15 acceptance tests exercise the populated warehouse separately. The skipped UI and fixture tests remain unexecuted in this run.

## Shared warehouse results

| Tests | Verified outcome |
|---|---|
| 01–02 | All 18 base tables use InnoDB. All eight analytical views returned their expected counts. |
| 03 | The 12 reports returned expected row counts. Appointment, timed-visit and financial totals agreed with the department scorecard. |
| 04–05 | 59,105 business rows, 12 successful source audits and 5,501 resolved identities linked to 5,400 canonical patients. |
| 06–08 | 8,900 appointments, 6,800 completed visits, 20.0 minutes mean wait and 5,100 lab results. |
| 09–10 | Dispensing matched the prescription and medicine keys. All 6,635 bills satisfied charge and discount arithmetic. |
| 11–12 | Bill balances agreed with successful payments. Dispensing quantities agreed with prescription-level aggregates. |
| 13 | The journey view covered 5,400 patients and 6,800 visits with consistent patient links. |
| 14 | Batch warnings were 515 and 27. Critical errors and current quarantine rows were zero. |
| 15 | The snapshot remained WARNING with reconciliation and publication PENDING. The blocking reason was present and no publication time was recorded. |

## Reproducible checks

Run from the configured integration checkout. These are separate commands because the shared file is explicitly selected.

```bash
python -m pytest tests/ -v -rs
python -m pytest tests/shared_acceptance.py -v --tb=short
```

[Shared acceptance code](../tests/shared_acceptance.py) · [View counts](../Evidence/Ushodaya/27_View_Validation.txt) · [SQL exports](../Evidence/Ushodaya/27_Analytics_Export.txt)

## Recovery and limits

- [Source replay](../Evidence/Jyothsna/incident_and_replay_results.json) retained 59,105 rows and ₹56,05,420 in successful payments with zero repeated key writes.
- [Recovery simulation](../Evidence/Ushodaya/17_Failure_Recovery.txt) rolled back two attempted writes, protected the first checkpoint and restarted without duplicates in temporary tables.
- [Trial](../Evidence/Ushodaya/25_Warehouse_Trial.txt), [commit](../Evidence/Ushodaya/25_Warehouse_Commit.txt) and [verification](../Evidence/Ushodaya/25_Warehouse_Verification.txt) cover a fresh full snapshot. Read-only verification did not apply a second persistent load.
- The eighth analytical report covers daily revenue. The sixth returned zero overdue orders, consistent with the final snapshot. [All CSVs](../outputs/shreya/) are available for review.

Passing the publication test confirms that the restriction is active. It does not grant approval to publish. Review [team reconciliation findings](CarePoint_Team_Report.md) before sign-off.

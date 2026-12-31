# CarePoint · Related warehouse records

From the repository root run `python -m src.etl.warehouse19`. The module uses the existing Mission D configuration, batch_001 fixtures, connection and transaction helper. It creates session-local copies of 12 business tables plus two control tables. No live load mode is enabled.

The patient and department baseline commits first. The next ten tables share one transaction. A payment referencing a missing bill must roll back those ten tables while retaining the baseline. The corrected batch loads one record per related table. A replay compares supplied fields and skips matching records. Conflicting keys abort the transaction. The final check compares the single synthetic bill with its successful payment.

## Team handoff

The JSON fixture documents the expected normalized fields. Substitute resolved source IDs only after the team agrees on mappings. This demo assumes a common source system for related events, a doctor master and an explicit matched patient cross-reference. It checks agreement of the appointment with the visit, the patient with the admission and the medicine with the prescription. It does not infer patient identities or create a doctor from an unknown ID.

MySQL temporary copies created with LIKE omit foreign keys. The loader checks references explicitly. Verify native foreign keys separately in the warehouse schema. The demo does not validate persistent loading, conflicting updates, full-scale reconciliation or team data quality. Run the complete suite with `python -m pytest tests/ -v`.

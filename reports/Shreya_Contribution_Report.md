# Shreya Contribution Report

**Shreya Thapa Magar** · CarePoint Healthcare Data Engineering · Day 10

[Shreya Demo Video](../Evidence/Shreya/Shreya_Demo_Video.mp4) · [Narration script](../Evidence/Shreya/speaking_script.md) · [Dashboard guide](../docs/Shreya.md)

Branch `shreya-reconciliation-analytics-dashboard` started at main `62d1532`. The warehouse contract came from Ushodaya's branch at `34e551d`.

| Work | Implementation | Evidence |
| --- | --- | --- |
| E | Event timeline, missing links, pharmacy and billing reconciliation, stay checks | [Patient CP00001](../Evidence/Shreya/journey.csv), [incidents 16 and 18](../incidents/Shreya.md) |
| G | Twelve MySQL reports with consistent session filters, CSV export and department scorecard | [Report counts](../Evidence/Shreya/reports.txt), [scorecard](../Evidence/Shreya/scorecard.csv) |
| H | Six KPI tiles, department comparison, two daily charts, patient lookup, reconciliation, quality and SQL browser | [Screenshots](../Screenshots/Shreya), [Silent walkthrough](../Evidence/Shreya/walkthrough.mp4) |
| Extensions | Payment lineage, execution plans, integration and dashboard tests | [Lineage](../Evidence/Shreya/lineage.csv), [query plans](../Evidence/Shreya/performance.txt), [tests](../Evidence/Shreya/tests.txt) |

## Separate incident and performance tests

The isolated MySQL 9.7.1 run covered 5,000 synthetic patients, 8,690 appointments, 7,661 visits and 7,661 bills. The scorecard totals 10,346,200 net and 8,391,700 successfully collected, or 81.1%. The test suite checks aggregation against the base tables, split fills, failed payments, incident reruns and all five dashboard sections.

For one department and day, excluding the warehouse's composite index scanned 315 date-index entries and filtered to 89. Allowing `idx_appointment_dept_date` scanned 89 entries and returned the same three status groups. One observed run took 0.459 ms versus 0.141 ms. The row counts explain the improvement. Timings vary by server and cache. No duplicate index was added.

## Team data validation

The subsequent [two-batch run](../Evidence/Shreya/handoff.txt) applied 40 patient revisions, one department revision, three late laboratory results and one revised bill. All 12 final source maps matched the provided snapshot and MySQL counts. The nine departments recorded 8,900 appointments and 6,800 completed visits. Collections were 5,605,420 against 6,016,705 billed (93.16%). The dashboard correctly rounds this to 93.2%. All lab orders had results after the second load, so Q06 correctly returned zero rows.

Of 6,635 bills, 5,868 were fully paid, 337 partial, 290 unpaid and 140 overpaid. Of 6,800 prescriptions, 6,042 matched, 387 were partial, 151 were in excess and 220 had no dispensing. [Streamlit validation](../Evidence/Shreya/team_dashboard.txt) covered all five sections and every SQL report on the team data. This check used a separate analytics test loader. The final team ETL run remains with the integration owner.


## What the demo shows

The overview covers nine departments. Q01 groups appointments by day, department and status. The patient timeline links patient `CP000AF6E595400DC58928E7B1` to visit `V0001605`, prescription `RX0001605` and bill `B0001605`. All three units were dispensed and the INR 910 bill was paid in full.

The dashboard shows the latest successful source run and the quality warning from the supplied scorecards. A successful load does not clear that warning. Payment lineage identifies a run only when one successful source run matches the file and batch.

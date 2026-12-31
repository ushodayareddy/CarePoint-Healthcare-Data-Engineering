# Shreya Thapa Magar · Individual contribution

Branch `shreya-reconciliation-analytics-dashboard` started at main `62d1532`. The warehouse contract came from Ushodaya's branch at `34e551d`.

| Work | Implementation | Evidence |
| --- | --- | --- |
| E | Event timeline, missing links, pharmacy and billing reconciliation, stay checks | [Patient CP00001](../Evidence/Shreya/journey.csv), [incidents 16 and 18](../incidents/Shreya.md) |
| G | Twelve MySQL reports with consistent session filters, CSV export and department scorecard | [Report counts](../Evidence/Shreya/reports.txt), [scorecard](../Evidence/Shreya/scorecard.csv) |
| H | Six KPI tiles, department comparison, two daily charts, patient lookup, reconciliation, quality and SQL browser | [Screenshots](../Screenshots/Shreya), [80-second silent team walkthrough](../Evidence/Shreya/walkthrough.mp4) |
| Extensions | Payment lineage, execution plans, integration and dashboard tests | [Lineage](../Evidence/Shreya/lineage.csv), [query plans](../Evidence/Shreya/performance.txt), [tests](../Evidence/Shreya/tests.txt) |

The isolated MySQL 9.7.1 run covered 5,000 synthetic patients, 8,690 appointments, 7,661 visits and 7,661 bills. The scorecard totals 10,346,200 net and 8,391,700 successfully collected, or 81.1%. The test suite checks aggregation against the base tables, split fills, failed payments, incident reruns and all five dashboard sections.

For one department and day, excluding the warehouse's composite index scanned 315 date-index entries and filtered to 89. Allowing `idx_appointment_dept_date` scanned 89 entries and returned the same three status groups. One observed run took 0.459 ms versus 0.141 ms. The row counts explain the improvement. Timings vary by server and cache. No duplicate index was added.

## Demonstration with the team batches

[Timed speaking script](../Evidence/Shreya/speaking_script.md)

1. Filter the overview to a department and compare patient flow to billed and collected amounts.
2. Open CP000AF6E595400DC58928E7B1 and follow visit V0001605 to RX0001605 and bill B0001605.
3. Check the three dispensed units and the successful payment of INR 910. The separate incident fixture documents mismatch and correction replays.
4. Show Q06's adjustable lab threshold, then Q12 and its SQL. Explain why summing each child table first protects revenue.

The team integration step is to rerun against the cleaned batches and verify source status codes, batch IDs, control rows and publication decisions with the ETL owner. [Setup and definitions](../docs/Shreya.md)

## Team data validation

The subsequent [two-batch run](../Evidence/Shreya/handoff.txt) applied 40 patient revisions, one department revision, three late laboratory results and one revised bill. All 12 final source maps matched the provided snapshot and MySQL counts. The nine departments recorded 8,900 appointments and 6,800 completed visits. Collections were 5,605,420 against 6,016,705 billed (93.16%). The dashboard correctly rounds this to 93.2%. All lab orders had results after the second load, so Q06 correctly returned zero rows.

Of 6,635 bills, 5,868 were fully paid, 337 partial, 290 unpaid and 140 overpaid. Of 6,800 prescriptions, 6,042 matched, 387 were partial, 151 were in excess and 220 had no dispensing. [Streamlit validation](../Evidence/Shreya/team_dashboard.txt) covered all five sections and every SQL report on the team data. This check used a separate analytics test loader. The final team ETL run remains with the integration owner.

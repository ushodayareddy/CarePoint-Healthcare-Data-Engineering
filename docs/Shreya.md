# Shreya’s CarePoint operations dashboard

Shreya Thapa Magar · Missions E, G and H · MySQL 8.0.18+ and Python 3.12

[Shreya Demo Video](../Evidence/Shreya/Shreya_Demo_Video.mp4) · [Silent walkthrough](../Evidence/Shreya/walkthrough.mp4) · [Shreya Contribution Report](../reports/Shreya_Contribution_Report.md) · [Incidents](../incidents/Shreya.md) · [12 queries](../sql/analytics/reports.sql) · [MySQL views](../sql/analytics/views.sql)

![CarePoint synthetic dashboard](../Screenshots/Shreya/01_overview.png)

## Run the standalone demonstration

Use a normal Git clone with the warehouse branch fetched. From the repository root, create a Python environment and install the shared dependencies.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
git fetch origin ushodaya-warehouse-etl-integration
```

Start a local MySQL instance. Configure the ignored root `.env` with `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD` and `DB_NAME=carepoint_shreya_demo`. A local Unix socket can be specified with `DB_SOCKET`. Use a MySQL account with permission to create this dedicated database, its tables and views. Keep credentials out of Git.

```sh
python -m src.reconciliation.demo
python -m src.reconciliation.recheck
python -m src.reconciliation.analytics --export outputs/shreya
python -m pytest -q tests/test_shreya.py
python -m streamlit run dashboard/app.py
```

Open [localhost](http://127.0.0.1:8501). On subsequent starts run just the last command. The demo refuses to seed a nonempty database. Its 28-day fixture uses a fixed random seed with dates relative to the run day. It reads the team DDL from the merged checkout or the warehouse commit `34e551d` using Git. The generated rows, load metadata and quality fixtures are synthetic. The demo does not run the team's batch pipeline. The first command demonstrates failure and the second revalidates the accepted rows after retaining the four rejected inputs.

## Run on the shared warehouse

1. Apply the leader's schema and load the cleaned batches first. Use the warehouse's existing environment settings and remove any demo socket override.
2. Run `python -m src.reconciliation.analytics --install`. This creates or replaces eight views named `cp_*` in the selected database and executes all 12 reports. It does not modify base rows.
3. Start Streamlit as above with read access. The page uses a consistent read-only transaction per interaction. Refresh opens a new snapshot. The app is a review interface and does not publish trusted tables. Latest critical failures and nonpublished datasets show a review banner. Missing quality data displays UNKNOWN.
4. Run `python -m src.reconciliation.analytics --export outputs/shreya` for CSVs. Run `sql/analytics/performance.sql` in MySQL for the index comparison. The fixture-specific tests skip on other databases.

Before inserting children, the ETL owner can call `screen(db, filename, records, batch, run)` from `src.reconciliation.intake` after parent tables load. Use normalized, case-consistent identifiers and a single writer per run. Only the returned rows proceed to the loader. Commit the quarantine records as part of the audit workflow. `correct_bill` expects a source ID, bill ID, the five charge fields in warehouse order, source timestamp and batch. It locks the bill and applies a newer balanced revision. The caller controls commit and ETL audit logging. These hooks are available to the team and have not been wired into another member's code.

## Metric definitions and lineage

The overview sums the independent department totals in Q12. Department and date filters use each event's department and local business day, inclusive. A case may span periods. Full patient histories and quality records are intentionally independent of these filters. The dashboard assumes INR and warehouse-local time.

| Display | SQL path and rule |
| --- | --- |
| Appointments, missed share | Q01 and Q12 count appointment rows by scheduled date. Missed means CANCELLED or NO_SHOW divided by all bookings. |
| Completed visits and patient flow | Q12 and the daily query in dashboard/app.py count COMPLETED visits by check-in date. Q02 counts a booking once if any visit links to that patient and appointment. Walk-ins count in visits. |
| Average wait | Q03 and Q12 divide summed valid check-in to consultation minutes by timed visits. Q04 uses consultation end minus start. Missing or backwards intervals do not contribute. |
| Pending lab orders | Q12 counts uncancelled orders placed by now with no result. Q05 measures order to result with valid collection chronology. Q06 defaults to strictly over 24 hours at query time. |
| Pharmacy exceptions | Q07 and Q12 use cp_pharmacy. Sum fulfilled quantities by prescription and medicine. Exclude cancelled prescriptions and failed fills. Flag under, excess and zero quantities. |
| Net billed, collections and daily comparison | Q08, Q09 and Q12 use cp_billing. Count each nonvoid bill once by bill date. Collections include all SUCCESS payments on these bills, even if paid later. Divide successful amount by net billed without capping overpayments. Zero denominators show a dash. |
| Inpatients | Q10 uses admission date. Missing discharge is pending. Only valid closed stays enter average elapsed days. Unlinked stays are shown separately. |
| Revisits | Q11 ranks all completed visits by canonical patient key, check-in and visit key before filtering. Every visit after the first counts as a revisit, including same-day returns. |
| Freshness and quality | Latest completed SUCCESS source in etl_run_control and worst of the most recent data_quality_results per source. These are warehouse-wide indicators. A source success alone does not certify a complete batch. |

In **Reconciliation → Collection lineage**, trace the successful-payment numerator to `payment`, the source system, payment ID, batch and `payments.csv`. The run ID is inferred only for a single successful writer of this batch and file. Ambiguous or absent writers return NULL because the warehouse has no run foreign key on each payment. The [example](../Evidence/Shreya/lineage.csv) traces B1 to P1-0 and P1-1 in DEMO-001. The demo simulates the source file contract in memory.

In **Patient journey**, search CP00001 and follow V1. Each source event appears independently. Bill dates and registrations display midnight for date precision. Match records by source and ID. Use **Reconciliation → Journey exceptions** for missed links and operational flags. Cancellations, walk-ins and pending stays can be legitimate. The **Data quality** page lists pre-load rejects without exposing the raw payload.

## Verify the team handoff

The [handoff run](../Evidence/Shreya/handoff.txt) used both cleaned batches, the supplied final snapshot and the corrected scorecard. It runs independently of the example above. Unpack the team archive outside the working tree and use a **new, empty** test database. The harness uses MySQL 8.0.19+ row aliases. It imports only the cleaned feeds and quality summary, rebuilds surrogate keys, applies updates by business key, and records its own analytics test run IDs.

```sh
export DB_NAME=carepoint_shreya_handoff
python -m tests.shreya_handoff /path/to/unpacked-handoff
python -m pytest -q tests/test_shreya.py -k team_dashboard
python -m streamlit run dashboard/app.py
```

Each run checks the combined CSV contents against all 12 snapshot files, confirms warehouse counts and compares financial totals directly to the source. The UI test checks the department filter, both reconciliations, a patient timeline, all 12 reports and the latest 11 source scorecards. The handoff does not contain quarantine payloads. The message WARNING reflects the supplied quality checks. The screenshots and [silent video](../Evidence/Shreya/walkthrough.mp4) use the two team batches. The [timed script](../Evidence/Shreya/speaking_script.md) follows Shreya’s narrated version. The silent version uses ten seconds per scene.

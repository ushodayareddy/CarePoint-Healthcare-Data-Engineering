# CarePoint Healthcare Data Engineering

Day 10 capstone · Jyothsna, Ushodaya Namala and Shreya Thapa Magar

CarePoint links synthetic hospital records from registration through payment. The team loaded **59,105 business rows** into MySQL and checked the stored values against the combined snapshot. The Streamlit dashboard covers nine departments and 5,400 canonical patients.

**Review only.** The warehouse records a quality warning. Reconciliation and publication remain pending while the team reviews 140 overpaid bills and other exceptions.

[Team report](reports/CarePoint_Team_Report.md) · [Testing report](reports/CarePoint_Testing_Report.md) · [SQL exports](outputs/shreya/) · [Dashboard guide](docs/Shreya.md)

![Integrated dashboard showing six operational indicators and the review banner](Screenshots/Ushodaya/28A_Dashboard_Overview.png)

## How the data moves

1. [Jyothsna](reports/Jyothsna_Day10_Individual_Contribution.md) generated two batches, profiled the sources, resolved identities and tracked changes. The [data contract](docs/Jyothsna_Data_Contract.md) defines identifiers and quality rules.
2. [Ushodaya](reports/Ushodaya_Contribution_and_Testing.md) implemented the MySQL model, transactional loaders, checkpoints, recovery and shared warehouse verification. The [schema diagram](docs/ER_Diagram.pdf) and [dictionary](docs/Data_Dictionary.xlsx) cover 18 tables.
3. [Shreya](reports/Shreya_Contribution_Report.md) linked patient events, reconciled billing and pharmacy records, and implemented [eight views](sql/analytics/views.sql), [12 reports](sql/analytics/reports.sql) and the dashboard.

## Run against the populated warehouse

The integrated run used Python 3.11.18 and MySQL 8.4.13. Run from the repository root. Install dependencies in a virtual environment and configure the ignored local .env with DB_HOST, DB_PORT, DB_USER, DB_PASSWORD and DB_NAME. Select carepoint_healthcare_dw and keep credentials out of Git.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest tests/shared_acceptance.py -v --tb=short
python -m streamlit run dashboard/app.py
```

Open [the local dashboard](http://127.0.0.1:8501). Choose all departments and 1–30 December 2026 for the recorded overview. Patient histories and source quality cover their own full scope.

To reproduce the report exports in a separate directory, run `python -m src.reconciliation.analytics --export outputs/review`. The [combined suite](Evidence/Ushodaya/29_Combined_Team_Tests.txt) runs with `python -m pytest tests/ -v -rs`. Explicitly run the shared acceptance file as shown above. The separate demo tests require their own databases.

## Fresh installation only

Review the [SQL files](sql/) and apply 01 through 04 in order to an empty local warehouse. Use an account with appropriate schema permissions. The snapshot loader requires the original, unmodified Day10_CarePoint_Clean_Dataset_Handoff.zip from the team. The Git branch contains the two batches but omits the combined snapshot CSVs. Repacking them changes the archive checksum.

```bash
archive="$HOME/Downloads/Day10_CarePoint_Clean_Dataset_Handoff.zip"
python -m src.etl.check_handoff "$archive"
python -m src.etl.team_load "$archive"
```

The trial rolls back the inserts. Only after a successful trial on an empty target, run `python -m src.etl.team_load "$archive" --apply` once. Use `python -m src.etl.team_load "$archive" --verify` for subsequent read-only checks. Do not seed the demo database into the shared warehouse.

Install the eight views in file order before running analytics. The supplied installer uses CREATE OR REPLACE VIEW and requires replacement privileges. For the recorded first installation with limited permissions, the team used CREATE VIEW for missing views only. Existing views need separate definition review. See [installation evidence](Evidence/Ushodaya/27_Analytics_Installation.txt).

## Scope

The shared warehouse uses a verified full snapshot. [Incremental loading](docs/Mission_D.md) and [rollback and retry](Evidence/Ushodaya/17_Failure_Recovery.txt) were also exercised in isolated tables. The [early architecture diagram](docs/Architecture.pdf) and individual reports describe earlier milestones. The team and testing reports above describe the integrated results at commit 0f96e7e.

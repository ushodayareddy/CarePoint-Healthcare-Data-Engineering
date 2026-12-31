"""Contract checks and optional integration checks on the synthetic MySQL fixture."""

import os
from datetime import date, timedelta
import pytest

from src.reconciliation.analytics import REPORTS, frame, connect, report, filters
from src.reconciliation.demo import DEMO
from src.reconciliation.intake import correct_bill, screen


def test_report_catalog():
    assert sorted(REPORTS) == list(range(1, 13))
    assert all(q.startswith(("WITH", "SELECT")) for _, q in REPORTS.values())


@pytest.fixture
def db():
    if os.getenv("DB_NAME") != DEMO:
        pytest.skip("Requires dedicated MySQL demo")
    with connect() as db:
        filters(db)
        yield db
        db.rollback()


def scalar(db, sql):
    return frame(db, sql).iat[0, 0]


def test_all_reports(db):
    assert all(len(report(db, n)) > 0 for n in REPORTS if n != 6)
    assert (report(db, 6).age_hours >= 24).all()


def test_metrics(db):
    s = report(db, 12)
    assert (
        s.appointments.sum()
        == report(db, 1).appointments.sum()
        == scalar(db, "SELECT COUNT(*) FROM appointment")
    )
    assert s.completed.sum() == report(db, 11).completed.sum()
    assert report(db, 2).conversion_pct.between(0, 100).all()
    assert report(db, 2).converted.sum() == scalar(
        db, "SELECT COUNT(DISTINCT appointment_key) FROM visit"
    )
    assert s.labs.sum() == scalar(db, "SELECT COUNT(*) FROM lab_order")
    assert s.prescriptions.sum() == len(report(db, 7))
    assert (
        s.net_revenue.sum()
        == report(db, 8).net_revenue.sum()
        == scalar(db, "SELECT SUM(net_amount) FROM bill")
    )
    assert (
        s.collected.sum()
        == report(db, 9).collected.sum()
        == scalar(db, "SELECT SUM(amount) FROM payment WHERE payment_status='SUCCESS'")
    )


def test_journey_links(db):
    data = frame(
        db,
        "SELECT * FROM cp_journey WHERE canonical_patient_id='CP00001' AND visit_id='V1'",
    )
    assert set(data.stage) == {
        "Visit",
        "Prescription",
        "Dispensing",
        "Lab order",
        "Lab result",
        "Admission",
        "Discharge",
        "Payment",
        "Bill",
    }
    assert len(data[data.stage == "Payment"]) == 2
    assert set(data[data.stage == "Dispensing"].parent_id) == {"RX1"}
    assert set(data.appointment_id) == {"A1"}


def test_no_fanout(db):
    assert scalar(
        db, "SELECT COUNT(*) FROM cp_journey WHERE stage='Payment'"
    ) == scalar(db, "SELECT COUNT(*) FROM payment")
    assert scalar(
        db, "SELECT COUNT(*) FROM cp_journey WHERE stage='Dispensing'"
    ) == scalar(db, "SELECT COUNT(*) FROM pharmacy_dispensing")


def test_pharmacy(db):
    fills = report(db, 7)
    assert set(fills.fill_status) == {"MATCHED", "PARTIAL", "EXCESS", "UNDISPENSED"}
    assert fills.loc[fills.prescription_id == "RX1", "dispensed_quantity"].item() == 10
    assert (fills.loc[fills.fill_status == "PARTIAL", "variance_qty"] < 0).all()
    assert (fills.loc[fills.fill_status == "EXCESS", "variance_qty"] > 0).all()


def test_quarantine_replay(db):
    rows = [
        dict(dispense_id="Z1", prescription_id="RX1", medicine_code="M0"),
        dict(dispense_id="Z2", prescription_id="RX1", medicine_code="M1"),
    ]
    for _ in range(2):
        assert screen(db, "pharmacy_dispensing.csv", rows, "test", "test") == rows[1:]
    assert (
        scalar(db, "SELECT COUNT(*) FROM quarantine_records WHERE run_id='test'") == 1
    )
    assert set(frame(db, "SELECT reason_code FROM quarantine_records").reason_code) >= {
        "MEDICINE_MISMATCH",
        "UNMATCHED_DISPENSING",
        "LAB_WITHOUT_VISIT",
        "ORPHAN_PAYMENT",
    }


def test_bills(db):
    bills = report(db, 9)
    assert set(bills.payment_state) == {"UNPAID", "FULLY_PAID", "OVERPAID", "PARTIAL"}
    assert bills.loc[bills.bill_id == "B4", "collected"].item() == 0
    assert (bills.balance == bills.net_amount - bills.collected).all()
    assert bills.loc[bills.bill_id == "B1", "balance"].item() == 150


def test_correction_replay(db):
    revision = (
        "CAREPOINT",
        "B1",
        (500, 200, 100, 50, 750),
        date.today() + timedelta(days=1),
        "test",
    )
    assert correct_bill(db, *revision)
    assert not correct_bill(db, *revision)
    assert (
        scalar(db, "SELECT payment_state FROM cp_billing WHERE bill_id='B1'")
        == "FULLY_PAID"
    )
    with pytest.raises(ValueError):
        correct_bill(
            db, "CAREPOINT", "B1", (500, 200, 100, 50, 650), date.today(), "test"
        )


def test_wait_and_labs(db):
    for n, col in [
        (3, "avg_wait_min"),
        (4, "avg_consult_min"),
        (5, "avg_turnaround_min"),
    ]:
        assert report(db, n)[col].dropna().ge(0).all()
    assert report(db, 10).pending_discharge.sum() == scalar(
        db, "SELECT COUNT(*) FROM admission WHERE discharged_at IS NULL"
    )
    assert {"NO_VISIT", "NO_APPOINTMENT", "STAY_PENDING"} <= set(
        frame(db, "SELECT DISTINCT reason FROM cp_exceptions").reason
    )


def test_lineage(db):
    assert (
        scalar(
            db, "SELECT SUM(amount) FROM cp_collection_lineage WHERE run_id='DEMO-001'"
        )
        == report(db, 12).collected.sum()
    )
    with db.cursor() as cur:
        cur.execute("""INSERT INTO etl_run_control(run_id,batch_id,source_name,load_mode,status,rows_updated)
        VALUES('retry','shreya_demo_001','payments.csv','RECOVERY','SUCCESS',1)""")
    assert scalar(db, "SELECT COUNT(run_id) FROM cp_collection_lineage") == 0


def test_filters(db):
    day = scalar(db, "SELECT MIN(bill_date) FROM bill")
    filters(db, day, day, 1)
    assert len(report(db, 12)) == 1
    assert set(report(db, 9).department_name) == {"General Medicine"}
    assert set(report(db, 9).bill_date) == {day}
    assert report(db, 12).net_revenue.sum() == report(db, 8).net_revenue.sum()


def test_dashboard(db):
    from streamlit.testing.v1 import AppTest

    ui = AppTest.from_file("../dashboard/app.py", default_timeout=15).run()
    assert not ui.exception and not ui.error
    for section in ui.radio[0].options:
        ui.radio[0].set_value(section).run()
        assert not ui.exception and not ui.error


@pytest.mark.skipif(
    os.getenv("DB_NAME") != "carepoint_shreya_handoff", reason="Needs team handoff"
)
def test_team_dashboard():
    from streamlit.testing.v1 import AppTest

    ui = AppTest.from_file("../dashboard/app.py", default_timeout=20).run()

    def check():
        assert not ui.exception and not ui.error
        return " ".join(x.proto.body for x in ui.get("html"))

    screen = check()
    for metric in (
        "8,900",
        "6,800",
        "₹6.02M",
        "93.2%",
        "ANALYTICS-batch_002",
        "WARNING",
    ):
        assert metric in screen
    assert len(ui.selectbox[0].options) == 10
    with connect() as team:
        rehab = scalar(
            team,
            "SELECT department_key FROM department WHERE department_name='Rehabilitation'",
        )
    ui.selectbox[0].set_value(int(rehab)).run()
    assert "52,210" in check()
    ui.selectbox[0].set_value(None).run()
    ui.radio[0].set_value("Reconciliation").run()
    check()
    assert len(ui.dataframe[0].value) == 6635
    ui.selectbox[1].select("Pharmacy").run()
    check()
    assert len(ui.dataframe[0].value) == 6800
    ui.radio[0].set_value("Patient journey").run()
    check()
    assert len(ui.dataframe[0].value) > 0
    ui.radio[0].set_value("SQL reports").run()
    for n in range(1, 13):
        ui.selectbox[1].set_value(n).run()
        check()
        assert len(ui.dataframe) == 1
    ui.radio[0].set_value("Data quality").run()
    check()
    assert len(ui.dataframe[0].value) == 11

"""
CarePoint Healthcare Data Engineering
Mission C - Automated Warehouse Validation
Developer: Ushodaya Namala
"""

from config.database import get_connection

EXPECTED_TABLES = {
    "department",
    "doctor",
    "patient",
    "patient_cross_reference",
    "appointment",
    "visit",
    "lab_order",
    "prescription",
    "pharmacy_dispensing",
    "admission",
    "bill",
    "payment",
    "etl_run_control",
    "etl_watermark",
    "quarantine_records",
    "data_quality_results",
    "recovery_log",
    "publication_status"
}

EXPECTED_RELATIONSHIPS = {
    ("doctor", "department"),
    ("patient_cross_reference", "patient"),
    ("appointment", "patient"),
    ("appointment", "department"),
    ("appointment", "doctor"),
    ("visit", "appointment"),
    ("visit", "patient"),
    ("visit", "department"),
    ("lab_order", "visit"),
    ("prescription", "visit"),
    ("pharmacy_dispensing", "prescription"),
    ("admission", "patient"),
    ("admission", "visit"),
    ("bill", "visit"),
    ("payment", "bill")
}


def test_warehouse():

    conn = get_connection()
    cursor = conn.cursor()

    results = []

    def check(name, condition):
        status = "PASS" if condition else "FAIL"
        results.append(condition)
        print(f"{len(results):02d}. {name:<48} {status}")

    def scalar(query):
        cursor.execute(query)
        return cursor.fetchone()[0]

    try:

        print("=" * 65)
        print("CAREPOINT HEALTHCARE DATA ENGINEERING")
        print("MISSION C - AUTOMATED WAREHOUSE VALIDATION")
        print("=" * 65)

        cursor.execute("""
            SELECT TABLE_NAME
            FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = DATABASE()
            AND TABLE_TYPE = 'BASE TABLE'
        """)

        actual_tables = {row[0] for row in cursor.fetchall()}

        print(f"Total Tables Found: {len(actual_tables)}")
        print("-" * 65)

        check(
            "All 18 required tables exist",
            EXPECTED_TABLES.issubset(actual_tables)
        )

        missing = EXPECTED_TABLES - actual_tables

        if missing:
            print("Missing tables:", sorted(missing))

        cursor.execute("""
            SELECT TABLE_NAME
            FROM information_schema.TABLE_CONSTRAINTS
            WHERE TABLE_SCHEMA = DATABASE()
            AND CONSTRAINT_TYPE = 'PRIMARY KEY'
        """)

        primary_tables = {row[0] for row in cursor.fetchall()}

        check(
            "All required tables have primary keys",
            EXPECTED_TABLES.issubset(primary_tables)
        )

        cursor.execute("""
            SELECT DISTINCT
                TABLE_NAME,
                REFERENCED_TABLE_NAME
            FROM information_schema.KEY_COLUMN_USAGE
            WHERE TABLE_SCHEMA = DATABASE()
            AND REFERENCED_TABLE_NAME IS NOT NULL
        """)

        relationships = set(cursor.fetchall())

        check(
            "All 15 expected foreign key relationships",
            EXPECTED_RELATIONSHIPS.issubset(relationships)
        )

        if EXPECTED_RELATIONSHIPS - relationships:
            print("Missing relationships:",
                  EXPECTED_RELATIONSHIPS - relationships)

        unique_count = scalar("""
            SELECT COUNT(*)
            FROM information_schema.TABLE_CONSTRAINTS
            WHERE TABLE_SCHEMA = DATABASE()
            AND CONSTRAINT_TYPE = 'UNIQUE'
        """)

        check("Unique constraints available", unique_count > 0)

        check_count = scalar("""
            SELECT COUNT(*)
            FROM information_schema.TABLE_CONSTRAINTS
            WHERE TABLE_SCHEMA = DATABASE()
            AND CONSTRAINT_TYPE = 'CHECK'
        """)

        check("Check constraints available", check_count > 0)

        index_count = scalar("""
            SELECT COUNT(DISTINCT TABLE_NAME, INDEX_NAME)
            FROM information_schema.STATISTICS
            WHERE TABLE_SCHEMA = DATABASE()
            AND INDEX_NAME <> 'PRIMARY'
        """)

        check("Secondary indexes available", index_count > 0)

        cursor.execute("""
            SELECT CONSTRAINT_NAME
            FROM information_schema.TABLE_CONSTRAINTS
            WHERE TABLE_SCHEMA = DATABASE()
            AND ENFORCED = 'YES'
        """)

        constraints = {row[0] for row in cursor.fetchall()}

        check(
            "Duplicate payment prevention",
            "uq_payment_transaction" in constraints
        )

        check(
            "Patient identity uniqueness",
            "uq_source_patient" in constraints
        )

        check(
            "Negative payment protection",
            "chk_payment_amount" in constraints
        )

        check(
            "Financial calculation validation",
            "chk_bill_calculation" in constraints
        )

        check(
            "Consultation chronology protection",
            {"chk_visit_start", "chk_visit_end"}
            .issubset(constraints)
        )

        check(
            "Admission chronology protection",
            "chk_admission_chronology" in constraints
        )

        check(
            "Laboratory chronology protection",
            {"chk_lab_collection", "chk_lab_result"}
            .issubset(constraints)
        )

        check(
            "Prescription medicine relationship",
            "fk_dispense_prescription_medicine" in constraints
        )

        check(
            "Publication quality gate",
            "chk_publication_gate" in constraints
        )

        cursor.execute("""
            SELECT TABLE_NAME
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE()
            AND COLUMN_NAME = 'source_updated_at'
        """)

        incremental_tables = {row[0] for row in cursor.fetchall()}

        check(
            "Incremental loading timestamp support",
            {"lab_order", "bill", "payment"}
            .issubset(incremental_tables)
        )

        cursor.execute("""
            SELECT TABLE_NAME
            FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = DATABASE()
            AND ENGINE = 'InnoDB'
        """)

        innodb_tables = {row[0] for row in cursor.fetchall()}

        check(
            "InnoDB transactional storage",
            EXPECTED_TABLES.issubset(innodb_tables)
        )

        check(
            "ETL audit and recovery tables",
            {
                "etl_run_control",
                "etl_watermark",
                "quarantine_records",
                "data_quality_results",
                "recovery_log",
                "publication_status"
            }.issubset(actual_tables)
        )

        print("=" * 65)
        print("WAREHOUSE VALIDATION SUMMARY")
        print("=" * 65)

        print(f"Total Tables         : {len(actual_tables)}")
        print(f"Primary Key Tables   : {len(primary_tables)}")
        print(f"Table Relationships  : {len(relationships)}")
        print(f"Unique Constraints   : {unique_count}")
        print(f"Check Constraints    : {check_count}")
        print(f"Secondary Indexes    : {index_count}")
        print(f"Total Tests          : {len(results)}")
        print(f"Passed Tests         : {sum(results)}")
        print(f"Failed Tests         : {len(results)-sum(results)}")

        print("=" * 65)

        assert all(results), "Warehouse validation failed"

        print("ALL WAREHOUSE SCHEMA CHECKS PASSED")
        print("=" * 65)

    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    test_warehouse()

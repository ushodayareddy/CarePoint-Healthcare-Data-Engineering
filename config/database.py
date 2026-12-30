"""
CarePoint Healthcare Data Engineering
Mission C - Database Connectivity
Developer: Ushodaya Namala
"""

import os
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv
from sqlalchemy import create_engine, URL

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def get_db_config():
    config = {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "3306")),
        "user": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD"),
        "database": os.getenv("DB_NAME"),
    }

    if not all(config.values()):
        raise ValueError("Missing database configuration")

    return config


def get_connection():
    return mysql.connector.connect(
        **get_db_config(),
        autocommit=False,
        connection_timeout=15
    )


def get_engine():
    config = get_db_config()

    url = URL.create(
        drivername="mysql+mysqlconnector",
        username=config["user"],
        password=config["password"],
        host=config["host"],
        port=config["port"],
        database=config["database"]
    )

    return create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=1800
    )


def test_connection():
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute("""
            SELECT DATABASE(), VERSION(), CURRENT_USER(), NOW()
        """)

        database, version, user, timestamp = cursor.fetchone()

        print("=" * 60)
        print("CAREPOINT HEALTHCARE DATA ENGINEERING")
        print("MISSION C - DATABASE CONNECTION VALIDATION")
        print("=" * 60)
        print(f"Database       : {database}")
        print(f"MySQL Version  : {version}")
        print(f"Connected User : {user}")
        print(f"Timestamp      : {timestamp}")
        print(f"Connection     : SUCCESS")

        cursor.execute("SHOW TABLES")
        tables = cursor.fetchall()

        print(f"Total Tables   : {len(tables)}")

        engine = get_engine()

        try:
            with engine.connect() as conn:
                result = conn.exec_driver_sql("SELECT 1").scalar_one()
                if result != 1:
                    raise RuntimeError("SQLAlchemy validation failed")
                print("SQLAlchemy     : SUCCESS")
        finally:
            engine.dispose()

        print("=" * 60)
        print("ALL DATABASE CONNECTION CHECKS PASSED")
        print("=" * 60)

    finally:
        cursor.close()
        connection.close()


if __name__ == "__main__":
    test_connection()

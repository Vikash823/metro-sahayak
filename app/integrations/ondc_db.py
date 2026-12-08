
import os
import psycopg

from pathlib import Path
from dotenv import load_dotenv
from psycopg.rows import dict_row


# =========================================
# LOAD DATABASE CONFIGURATION
# =========================================

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

DATABASE_URL = os.getenv("ONDC_DATABASE_URL")


# =========================================
# DATABASE CONNECTION
# =========================================

def get_connection():

    if not DATABASE_URL:

        raise RuntimeError(
            "ONDC_DATABASE_URL is missing in .env"
        )

    return psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row,
        connect_timeout=15,
        sslmode="require"
    )


# =========================================
# TEST CLOUD DATABASE CONNECTION
# =========================================

def test_connection():

    try:

        with get_connection() as conn:

            with conn.cursor() as cursor:

                cursor.execute("""
                    SELECT
                        current_database() AS database_name,
                        version() AS postgres_version,
                        CURRENT_TIMESTAMP AS server_time
                """)

                result = cursor.fetchone()

                print("Cloud database connection: PASS")

                print(
                    "Database:",
                    result["database_name"]
                )

                print(
                    "PostgreSQL:",
                    result["postgres_version"]
                )

                print(
                    "Server time:",
                    result["server_time"]
                )

    except Exception as error:

        print("Cloud database connection: FAIL")

        print("Error type:", type(error).__name__)

        raise SystemExit(1)


if __name__ == "__main__":

    test_connection()

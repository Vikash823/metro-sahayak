
from psycopg.types.json import Jsonb

from app.integrations.ondc_db import (
    get_connection
)


# =========================================
# VERIFY TRANSACTION DATABASE
# =========================================

def initialize_transaction_db():

    required_tables = {
        "ondc_transactions",
        "ondc_requests",
        "ondc_received_callbacks"
    }

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""

                SELECT table_name

                FROM information_schema.tables

                WHERE table_schema = 'public'

                AND table_name IN (
                    'ondc_transactions',
                    'ondc_requests',
                    'ondc_received_callbacks'
                )

            """)

            available_tables = {
                row["table_name"]
                for row in cursor.fetchall()
            }

    missing_tables = required_tables - available_tables

    if missing_tables:

        raise RuntimeError(
            f"Missing PostgreSQL tables: {missing_tables}"
        )

    print("ONDC PostgreSQL transaction database ready")


# =========================================
# REGISTER OUTGOING REQUEST
# =========================================

def register_request(
    payload,
    status="DRY_RUN"
):

    context = payload["context"]

    transaction_id = context["transaction_id"]

    message_id = context["message_id"]

    action = context["action"]

    # Only local sandbox testing allowed

    if status not in {
        "DRY_RUN",
        "LOCAL_TEST"
    }:

        raise ValueError(
            "Only local testing is supported"
        )

    with get_connection() as conn:

        with conn.cursor() as cursor:

            # Register transaction

            cursor.execute("""

                INSERT INTO ondc_transactions (
                    transaction_id,
                    created_at,
                    updated_at
                )

                VALUES (
                    %s,
                    CURRENT_TIMESTAMP,
                    CURRENT_TIMESTAMP
                )

                ON CONFLICT (transaction_id)

                DO UPDATE SET

                    updated_at = CURRENT_TIMESTAMP

            """, (
                transaction_id,
            ))


            # Register outgoing request

            cursor.execute("""

                INSERT INTO ondc_requests (

                    message_id,
                    transaction_id,
                    action,
                    expected_callback,
                    status,
                    payload

                )

                VALUES (
                    %s, %s, %s,
                    %s, %s, %s
                )

            """, (

                message_id,

                transaction_id,

                action,

                f"on_{action}",

                status,

                Jsonb(payload)

            ))

    return {

        "transaction_id": transaction_id,

        "message_id": message_id,

        "status": status

    }


# =========================================
# CORRELATE AUTHENTICATED CALLBACK
# =========================================

def record_callback(
    payload,
    sender_key_id
):

    context = payload["context"]

    transaction_id = context["transaction_id"]

    message_id = context["message_id"]

    action = context["action"]

    with get_connection() as conn:

        with conn.cursor() as cursor:

            # Lock request row to prevent
            # concurrent duplicate processing

            cursor.execute("""

                SELECT *

                FROM ondc_requests

                WHERE message_id = %s

                FOR UPDATE

            """, (
                message_id,
            ))

            request_record = cursor.fetchone()


            # ---------------------------------
            # VALIDATE MESSAGE ID
            # ---------------------------------

            if request_record is None:

                return {
                    "success": False,
                    "reason": "Unknown message ID"
                }


            # ---------------------------------
            # VALIDATE TRANSACTION ID
            # ---------------------------------

            if (
                request_record["transaction_id"]
                != transaction_id
            ):

                return {
                    "success": False,
                    "reason": "Transaction ID mismatch"
                }


            # ---------------------------------
            # VALIDATE CALLBACK ACTION
            # ---------------------------------

            if (
                request_record["expected_callback"]
                != action
            ):

                return {
                    "success": False,
                    "reason": "Unexpected callback action"
                }


            # ---------------------------------
            # VALIDATE REQUEST STATUS
            # ---------------------------------

            if request_record["status"] not in {

                "LOCAL_TEST",

                "CALLBACK_RECEIVED"

            }:

                return {
                    "success": False,
                    "reason": "Request is not active"
                }


            # ---------------------------------
            # CHECK EXISTING CALLBACK
            # ---------------------------------

            cursor.execute("""

                SELECT payload

                FROM ondc_received_callbacks

                WHERE transaction_id = %s

                AND message_id = %s

                AND action = %s

                AND sender_key_id = %s

            """, (

                transaction_id,

                message_id,

                action,

                sender_key_id

            ))

            existing = cursor.fetchone()


            # ---------------------------------
            # HANDLE DUPLICATE CALLBACK
            # ---------------------------------

            if existing is not None:

                if existing["payload"] == payload:

                    return {

                        "success": True,

                        "duplicate": True,

                        "reason": "Already processed"

                    }

                return {

                    "success": False,

                    "reason":
                        "Conflicting duplicate callback"

                }


            # ---------------------------------
            # STORE AUTHENTICATED CALLBACK
            # ---------------------------------

            cursor.execute("""

                INSERT INTO ondc_received_callbacks (

                    transaction_id,

                    message_id,

                    action,

                    sender_key_id,

                    payload

                )

                VALUES (
                    %s, %s, %s, %s, %s
                )

            """, (

                transaction_id,

                message_id,

                action,

                sender_key_id,

                Jsonb(payload)

            ))


            # ---------------------------------
            # UPDATE REQUEST STATUS
            # ---------------------------------

            cursor.execute("""

                UPDATE ondc_requests

                SET status = 'CALLBACK_RECEIVED'

                WHERE message_id = %s

            """, (
                message_id,
            ))


            # ---------------------------------
            # UPDATE TRANSACTION TIMESTAMP
            # ---------------------------------

            cursor.execute("""

                UPDATE ondc_transactions

                SET updated_at = CURRENT_TIMESTAMP

                WHERE transaction_id = %s

            """, (
                transaction_id,
            ))


    return {

        "success": True,

        "duplicate": False,

        "reason": "Callback stored"

    }


# =========================================
# RETRIEVE COMPLETE TRANSACTION
# =========================================

def get_transaction_details(transaction_id):

    with get_connection() as conn:

        with conn.cursor() as cursor:

            # Retrieve transaction

            cursor.execute("""

                SELECT *

                FROM ondc_transactions

                WHERE transaction_id = %s

            """, (
                transaction_id,
            ))

            transaction = cursor.fetchone()

            if transaction is None:

                return None


            # Retrieve requests

            cursor.execute("""

                SELECT *

                FROM ondc_requests

                WHERE transaction_id = %s

                ORDER BY created_at

            """, (
                transaction_id,
            ))

            requests = cursor.fetchall()


            # Retrieve callbacks

            cursor.execute("""

                SELECT *

                FROM ondc_received_callbacks

                WHERE transaction_id = %s

                ORDER BY callback_id

            """, (
                transaction_id,
            ))

            callbacks = cursor.fetchall()


    return {

        "transaction": transaction,

        "requests": requests,

        "callbacks": callbacks

    }


# =========================================
# LOCAL DATABASE TEST
# =========================================

if __name__ == "__main__":

    initialize_transaction_db()

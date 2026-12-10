
from datetime import datetime, timezone, timedelta

from psycopg.types.json import Jsonb

from app.integrations.ondc_db import get_connection


# =========================================
# SANDBOX CONFIGURATION
# =========================================

CALLBACK_TIMEOUT_SECONDS = 120

ALLOWED_ACTIONS = {
    "search",
    "select",
    "init",
    "confirm",
    "status",
    "cancel"
}


# =========================================
# VERIFY SANDBOX TABLES
# =========================================

def initialize_sandbox_db():

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'public'
                AND table_name IN (
                    'ondc_sandbox_requests',
                    'ondc_sandbox_callbacks'
                )
            """)

            tables = {
                row["table_name"]
                for row in cursor.fetchall()
            }

    required = {
        "ondc_sandbox_requests",
        "ondc_sandbox_callbacks"
    }

    if not required.issubset(tables):

        raise RuntimeError(
            "Sandbox tables are missing"
        )

    print("ONDC sandbox database ready")


# =========================================
# REGISTER OUTGOING REQUEST
# =========================================

def register_sandbox_request(payload):

    context = payload["context"]

    action = context["action"]

    if action not in ALLOWED_ACTIONS:

        raise ValueError("Unsupported action")

    if (
        context["domain"] != "ONDC:TRV11"
        or context["version"] != "2.1.0"
    ):

        raise ValueError("Invalid protocol")

    transaction_id = context["transaction_id"]

    message_id = context["message_id"]

    expires_at = (
        datetime.now(timezone.utc)
        + timedelta(seconds=CALLBACK_TIMEOUT_SECONDS)
    )

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""

                INSERT INTO ondc_sandbox_requests (

                    message_id,
                    transaction_id,
                    action,
                    expected_callback,
                    status,
                    payload,
                    expires_at

                )

                VALUES (
                    %s, %s, %s, %s,
                    'PREPARED', %s, %s
                )

            """, (

                message_id,
                transaction_id,
                action,
                f"on_{action}",
                Jsonb(payload),
                expires_at

            ))

    return {
        "transaction_id": transaction_id,
        "message_id": message_id,
        "status": "PREPARED"
    }


# =========================================
# UPDATE REQUEST BEFORE DISPATCH
# =========================================

def mark_request_sent(message_id):

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""

                UPDATE ondc_sandbox_requests

                SET
                    status = 'SENT',
                    updated_at = CURRENT_TIMESTAMP

                WHERE message_id = %s

                AND status = 'PREPARED'

                AND expires_at > CURRENT_TIMESTAMP

            """, (message_id,))

            if cursor.rowcount != 1:

                raise RuntimeError(
                    "Request cannot be dispatched"
                )


# =========================================
# STORE IMMEDIATE HTTP RESPONSE
# =========================================

def record_ack(message_id, http_status, response):

    message = response.get("message", {})

    ack = message.get("ack", {})

    ack_status = ack.get("status")

    if 200 <= http_status < 300 and ack_status == "ACK":

        status = "ACK_RECEIVED"

    elif ack_status == "NACK":

        status = "NACK_RECEIVED"

    else:

        status = "HTTP_ERROR"

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""

                UPDATE ondc_sandbox_requests

                SET

                    http_status = %s,

                    ack_response = %s,

                    status = CASE

                        WHEN status = 'CALLBACK_RECEIVED'

                        THEN status

                        ELSE %s

                    END,

                    updated_at = CURRENT_TIMESTAMP

                WHERE message_id = %s

                AND status IN (
                    'SENT',
                    'ACK_RECEIVED',
                    'CALLBACK_RECEIVED'
                )

            """, (

                http_status,

                Jsonb(response),

                status,

                message_id

            ))


# =========================================
# RECORD SANDBOX CALLBACK
# =========================================

def record_sandbox_callback(payload):

    context = payload.get("context", {})

    transaction_id = context.get("transaction_id")

    message_id = context.get("message_id")

    action = context.get("action")

    bpp_id = context.get("bpp_id")

    if (
        context.get("domain") != "ONDC:TRV11"
        or context.get("version") != "2.1.0"
    ):

        return {
            "success": False,
            "reason": "Invalid protocol"
        }

    if not all(
        isinstance(value, str) and value.strip()
        for value in [
            transaction_id,
            message_id,
            action,
            bpp_id
        ]
    ):

        return {
            "success": False,
            "reason": "Invalid callback context"
        }

    if not isinstance(payload.get("message"), dict):

        return {
            "success": False,
            "reason": "Invalid callback message"
        }

    with get_connection() as conn:

        with conn.cursor() as cursor:

            # Lock matching request

            cursor.execute("""

                SELECT *

                FROM ondc_sandbox_requests

                WHERE message_id = %s

                FOR UPDATE

            """, (message_id,))

            request = cursor.fetchone()

            # Validate message ID

            if request is None:

                return {
                    "success": False,
                    "reason": "Unknown message ID"
                }

            # Validate transaction ID

            if request["transaction_id"] != transaction_id:

                return {
                    "success": False,
                    "reason": "Transaction mismatch"
                }

            # Validate expected callback

            if request["expected_callback"] != action:

                return {
                    "success": False,
                    "reason": "Unexpected callback"
                }

            # Validate buyer identity

            original_context = request["payload"]["context"]

            if (
                context.get("bap_id")
                != original_context.get("bap_id")
            ):

                return {
                    "success": False,
                    "reason": "Buyer identity mismatch"
                }

            if (
                context.get("bap_uri")
                != original_context.get("bap_uri")
            ):

                return {
                    "success": False,
                    "reason": "Buyer URI mismatch"
                }

            # Validate active request

            if request["status"] not in {

                "SENT",
                "ACK_RECEIVED",
                "CALLBACK_RECEIVED"

            }:

                return {
                    "success": False,
                    "reason": "Request is not active"
                }

            # Reject expired callbacks

            if request["expires_at"] < datetime.now(
                timezone.utc
            ):

                return {
                    "success": False,
                    "reason": "Request expired"
                }

            # Check duplicate

            cursor.execute("""

                SELECT payload

                FROM ondc_sandbox_callbacks

                WHERE transaction_id = %s

                AND message_id = %s

                AND action = %s

                AND bpp_id = %s

            """, (

                transaction_id,
                message_id,
                action,
                bpp_id

            ))

            existing = cursor.fetchone()

            if existing is not None:

                if existing["payload"] == payload:

                    return {
                        "success": True,
                        "duplicate": True
                    }

                return {
                    "success": False,
                    "reason": "Conflicting duplicate"
                }

            # Store callback

            cursor.execute("""

                INSERT INTO ondc_sandbox_callbacks (

                    transaction_id,
                    message_id,
                    action,
                    bpp_id,
                    payload,
                    authentication_verified

                )

                VALUES (
                    %s, %s, %s,
                    %s, %s, FALSE
                )

            """, (

                transaction_id,
                message_id,
                action,
                bpp_id,
                Jsonb(payload)

            ))

            # Update request status

            cursor.execute("""

                UPDATE ondc_sandbox_requests

                SET

                    status = 'CALLBACK_RECEIVED',

                    updated_at = CURRENT_TIMESTAMP

                WHERE message_id = %s

            """, (message_id,))

    return {
        "success": True,
        "duplicate": False,
        "authentication_verified": False
    }


# =========================================
# RETRIEVE SANDBOX TRANSACTION
# =========================================

def get_sandbox_transaction(transaction_id):

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""

                SELECT *

                FROM ondc_sandbox_requests

                WHERE transaction_id = %s

                ORDER BY created_at

            """, (transaction_id,))

            requests = cursor.fetchall()

            cursor.execute("""

                SELECT *

                FROM ondc_sandbox_callbacks

                WHERE transaction_id = %s

                ORDER BY callback_id

            """, (transaction_id,))

            callbacks = cursor.fetchall()

    return {
        "transaction_id": transaction_id,
        "requests": requests,
        "callbacks": callbacks
    }


if __name__ == "__main__":

    initialize_sandbox_db()

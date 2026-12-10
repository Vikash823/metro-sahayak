
from psycopg.types.json import Jsonb

from app.integrations.ondc_db import get_connection


def record_sandbox_status(payload):

    context = payload["context"]
    order = payload["message"]["order"]

    transaction_id = context["transaction_id"]
    message_id = context["message_id"]
    bpp_id = context["bpp_id"]

    order_id = order.get("id")
    order_status = order.get("status")

    if not order_id or not order_status:

        return {
            "success": False,
            "reason": "Missing order details"
        }

    if order_status not in {"ACTIVE", "COMPLETED"}:

        return {
            "success": False,
            "reason": "Unsupported order status"
        }

    with get_connection() as conn:

        with conn.cursor() as cursor:

            # Verify that a confirmed order exists

            cursor.execute(
                """
                SELECT payload
                FROM ondc_sandbox_callbacks
                WHERE transaction_id = %s
                  AND action = 'on_confirm'
                  AND bpp_id = %s
                ORDER BY received_at DESC
                LIMIT 1
                """,
                (transaction_id, bpp_id)
            )

            confirmed = cursor.fetchone()

            if not confirmed:

                return {
                    "success": False,
                    "reason": "Confirmed order not found"
                }

            confirmed_payload = confirmed["payload"]

            confirmed_context = confirmed_payload["context"]

            confirmed_order = confirmed_payload["message"]["order"]

            # Verify order identity

            if confirmed_order["id"] != order_id:

                return {
                    "success": False,
                    "reason": "Order ID mismatch"
                }

            # Verify buyer and seller context

            for field in (
                "bap_id",
                "bap_uri",
                "bpp_id",
                "bpp_uri"
            ):

                if context.get(field) != confirmed_context.get(field):

                    return {
                        "success": False,
                        "reason": "Participant mismatch"
                    }

            # Store event and prevent duplicates

            cursor.execute(
                """
                INSERT INTO ondc_sandbox_status_events
                (
                    transaction_id,
                    message_id,
                    order_id,
                    bpp_id,
                    order_status,
                    payload
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT
                    (transaction_id, message_id, bpp_id)
                DO NOTHING
                RETURNING event_id
                """,
                (
                    transaction_id,
                    message_id,
                    order_id,
                    bpp_id,
                    order_status,
                    Jsonb(payload)
                )
            )

            inserted = cursor.fetchone()

            if not inserted:

                cursor.execute(
                    """
                    SELECT payload
                    FROM ondc_sandbox_status_events
                    WHERE transaction_id = %s
                      AND message_id = %s
                      AND bpp_id = %s
                    """,
                    (transaction_id, message_id, bpp_id)
                )

                existing = cursor.fetchone()

                if existing["payload"] != payload:

                    return {
                        "success": False,
                        "reason": "Conflicting duplicate"
                    }

            conn.commit()

            return {
                "success": True,
                "duplicate": inserted is None
            }

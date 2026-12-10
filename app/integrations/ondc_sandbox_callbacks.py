
import os
import json
import secrets

from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app.integrations.ondc_sandbox_transactions import (
    record_sandbox_callback
)
from app.integrations.ondc_sandbox_status import (
    record_sandbox_status
)

router = APIRouter()

MAX_BODY_SIZE = 1024 * 1024

ALLOWED_CALLBACKS = {"on_search","on_select","on_init","on_confirm","on_status"}


# =========================================
# SAFE LOGGING
# =========================================

def log(message):

    print(
        f"[SANDBOX] {message}",
        flush=True
    )


def safe_id(value):

    try:

        return str(UUID(str(value)))

    except (ValueError, TypeError):

        return "INVALID_ID"


# =========================================
# SANDBOX CONFIGURATION
# =========================================

def sandbox_enabled():

    return os.getenv(
        "ONDC_SANDBOX_CALLBACK_ENABLED",
        "false"
    ).strip().lower() == "true"


# =========================================
# ACK RESPONSE
# =========================================

def acknowledgement():

    log("Returning ACK")

    return {
        "message": {
            "ack": {
                "status": "ACK"
            }
        }
    }


# =========================================
# NACK RESPONSE
# =========================================

def reject_request(reason, status_code=400):

    log(
        f"REJECTED | HTTP {status_code} | {reason}"
    )

    return JSONResponse(
        status_code=status_code,
        content={
            "message": {
                "ack": {
                    "status": "NACK"
                }
            },
            "error": {
                "message": reason
            }
        }
    )


# =========================================
# SANDBOX CALLBACK ENDPOINT
# =========================================

@router.post("/sandbox/{token}/{action}")
async def receive_sandbox_callback(
    token: str,
    action: str,
    request: Request
):

    log("=" * 45)

    log("Incoming callback received")

    # -------------------------------------
    # CHECK SANDBOX MODE
    # -------------------------------------

    if not sandbox_enabled():

        return reject_request(
            "Sandbox disabled",
            404
        )

    log("Sandbox mode: ENABLED")


    # -------------------------------------
    # VALIDATE ACCESS TOKEN
    # -------------------------------------

    expected_token = os.getenv(
        "ONDC_SANDBOX_CALLBACK_TOKEN",
        ""
    )

    if (
        not expected_token
        or not secrets.compare_digest(
            token.encode("utf-8"),
            expected_token.encode("utf-8")
        )
    ):

        return reject_request(
            "Access denied",
            403
        )

    log("Token validation: PASS")


    # -------------------------------------
    # VALIDATE ACTION
    # -------------------------------------

    if action not in ALLOWED_CALLBACKS:

        return reject_request(
            "Unsupported callback",
            404
        )

    log(f"Callback action: {action}")


    try:

        # ---------------------------------
        # READ REQUEST BODY
        # ---------------------------------

        body = bytearray()

        async for chunk in request.stream():

            if len(body) + len(chunk) > MAX_BODY_SIZE:

                return reject_request(
                    "Request too large",
                    413
                )

            body.extend(chunk)

        log(f"Body received: {len(body)} bytes")


        # ---------------------------------
        # PARSE JSON
        # ---------------------------------

        payload = json.loads(body)

        if not isinstance(payload, dict):

            return reject_request(
                "Invalid payload"
            )

        log("JSON parsing: PASS")


        # ---------------------------------
        # VALIDATE CONTEXT AND MESSAGE
        # ---------------------------------

        context = payload.get("context")

        message = payload.get("message")

        if not isinstance(context, dict):

            return reject_request(
                "Invalid context"
            )

        if not isinstance(message, dict):

            return reject_request(
                "Invalid message"
            )

        log("Context and message validation: PASS")


        # ---------------------------------
        # VALIDATE PROTOCOL
        # ---------------------------------

        if context.get("domain") != "ONDC:TRV11":

            return reject_request(
                "Invalid domain"
            )

        if context.get("version") != "2.1.0":

            return reject_request(
                "Invalid version"
            )

        if context.get("action") != action:

            return reject_request(
                "Action mismatch"
            )

        log("Protocol validation: PASS")


        # ---------------------------------
        # TRANSACTION DETAILS
        # ---------------------------------

        transaction_id = safe_id(
            context.get("transaction_id")
        )

        message_id = safe_id(
            context.get("message_id")
        )

        log(f"Transaction ID: {transaction_id}")

        log(f"Message ID: {message_id}")

        if (
            transaction_id == "INVALID_ID"
            or message_id == "INVALID_ID"
        ):

            return reject_request(
                "Invalid transaction or message ID"
            )


        # ---------------------------------
        # VALIDATE METRO CATALOGUE
        # ---------------------------------

        if action == "on_search":

            catalog = message.get("catalog")

            if not isinstance(catalog, dict):

                return reject_request(
                    "Invalid catalogue"
                )

            providers = catalog.get("providers")

            if not isinstance(providers, list):

                return reject_request(
                    "Invalid providers"
                )

            log("Catalogue validation: PASS")

            log(
                f"Providers received: {len(providers)}"
            )
                # ---------------------------------
        # VALIDATE SELECT RESPONSE
        # ---------------------------------

        if action == "on_select":

            order = message.get("order")

            if not isinstance(order, dict):

                return reject_request(
                    "Invalid order"
                )

            quote = order.get("quote")

            if not isinstance(quote, dict):

                return reject_request(
                    "Invalid quotation"
                )

            price = quote.get("price")

            if not isinstance(price, dict):

                return reject_request(
                    "Invalid quotation price"
                )

            if not price.get("currency"):

                return reject_request(
                    "Missing currency"
                )

            if price.get("value") is None:

                return reject_request(
                    "Missing quotation amount"
                )

            log("Order validation: PASS")

            log("Quotation validation: PASS")
                # ---------------------------------
        # VALIDATE INIT RESPONSE
        # ---------------------------------

        if action == "on_init":

            order = message.get("order")

            if not isinstance(order, dict):
                return reject_request("Invalid order")

            quote = order.get("quote")

            if not isinstance(quote, dict):
                return reject_request("Invalid quotation")

            price = quote.get("price")

            if not isinstance(price, dict):
                return reject_request("Invalid price")

            if price.get("currency") != "INR":
                return reject_request("Invalid currency")

            if price.get("value") is None:
                return reject_request("Missing price")

            payments = order.get("payments")

            if not isinstance(payments, list) or not payments:
                return reject_request("Missing payment details")

            for payment in payments:

                if not isinstance(payment, dict):
                    return reject_request("Invalid payment")

                if not payment.get("id"):
                    return reject_request("Missing payment ID")

                if payment.get("status") != "NOT-PAID":
                    return reject_request("Unexpected payment status")

            fulfillments = order.get("fulfillments")

            if not isinstance(fulfillments, list):
                return reject_request("Missing fulfillments")

            log("Order validation: PASS")

            log("Quotation validation: PASS")

            log("Payment validation: PASS")

            log("Fulfillment validation: PASS")
        # ---------------------------------
                # ---------------------------------
        # VALIDATE CONFIRM RESPONSE
        # ---------------------------------

        if action == "on_confirm":

            order = message.get("order")

            if not isinstance(order, dict):
                return reject_request("Invalid order")

            if not order.get("id"):
                return reject_request("Missing order ID")

            if order.get("status") != "ACTIVE":
                return reject_request("Unexpected order status")

            quote = order.get("quote", {}).get("price", {})

            if quote.get("currency") != "INR":
                return reject_request("Invalid currency")

            if quote.get("value") is None:
                return reject_request("Missing quotation amount")

            payments = order.get("payments")

            if not isinstance(payments, list) or not payments:
                return reject_request("Missing payments")

            for payment in payments:

                if payment.get("status") != "PAID":
                    return reject_request("Unexpected payment status")

            fulfillments = order.get("fulfillments")

            if not isinstance(fulfillments, list):
                return reject_request("Missing fulfillments")

            tickets = [
                f for f in fulfillments
                if f.get("type") == "TICKET"
            ]

            items = order.get("items", [])

            expected_count = sum(
                item["quantity"]["selected"]["count"]
                for item in items
            )

            if expected_count <= 0 or len(tickets) != expected_count:
                return reject_request("Ticket quantity mismatch")

            for ticket in tickets:

                if not ticket.get("id"):
                    return reject_request("Missing fulfillment ID")

                authorizations = [
                    stop.get("authorization", {})
                    for stop in ticket.get("stops", [])
                ]

                valid_qr = any(
                    auth.get("type") == "QR"
                    and auth.get("token")
                    and auth.get("valid_to")
                    for auth in authorizations
                )

                if not valid_qr:
                    return reject_request("Missing QR authorization")

            log("Order validation: PASS")

            log("Mock payment validation: PASS")

            log(f"Ticket fulfillments received: {len(tickets)}")

            log("QR authorization validation: PASS")
                # ---------------------------------
        # PROCESS UNSOLICITED STATUS UPDATE
        # ---------------------------------

        if action == "on_status":

            if not isinstance(message.get("order"), dict):
                return reject_request("Invalid status order")

            if not context.get("bpp_id"):
                return reject_request("Missing seller ID")

            result = await run_in_threadpool(
                record_sandbox_status,
                payload
            )

            if not result["success"]:

                return reject_request(
                    result["reason"]
                )

            if result.get("duplicate"):

                log("Duplicate status event")

            else:

                log("Status event stored successfully")

            return acknowledgement()
        # CORRELATE AND STORE CALLBACK
        # ---------------------------------

        log("Checking transaction in PostgreSQL")

        result = await run_in_threadpool(
            record_sandbox_callback,
            payload
        )

        if not result["success"]:

            # Only log predefined rejection reasons

            allowed_reasons = {

                "Invalid protocol",
                "Invalid callback context",
                "Invalid callback message",
                "Unknown message ID",
                "Transaction mismatch",
                "Unexpected callback",
                "Buyer identity mismatch",
                "Buyer URI mismatch",
                "Request is not active",
                "Request expired",
                "Conflicting duplicate"

            }

            reason = result.get(
                "reason",
                "Transaction validation failed"
            )

            if reason not in allowed_reasons:

                reason = "Transaction validation failed"

            return reject_request(reason)


        log("Transaction correlation: PASS")


        # ---------------------------------
        # HANDLE DUPLICATE CALLBACK
        # ---------------------------------

        if result.get("duplicate"):

            log("Duplicate callback detected")

            return acknowledgement()


        # ---------------------------------
        # SUCCESSFUL CALLBACK
        # ---------------------------------

        log("Database storage: PASS")

        log("Callback stored successfully")

        log("Signature verified: NO")

        log("=" * 45)

        return acknowledgement()


    # -------------------------------------
    # HANDLE INVALID JSON
    # -------------------------------------

    except (
        json.JSONDecodeError,
        UnicodeDecodeError
    ):

        return reject_request(
            "Invalid JSON"
        )


    # -------------------------------------
    # HANDLE INTERNAL ERRORS
    # -------------------------------------

    except Exception as error:

        log(
            f"INTERNAL ERROR: {type(error).__name__}"
        )

        return reject_request(
            "Unable to process callback",
            500
        )

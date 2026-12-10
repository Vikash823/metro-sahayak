
import os
import json
import secrets

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app.integrations.ondc_sandbox_transactions import (
    record_sandbox_callback
)


router = APIRouter()

MAX_BODY_SIZE = 1024 * 1024

# Initially support search only
ALLOWED_CALLBACKS = {"on_search"}


# =========================================
# SANDBOX CONFIGURATION
# =========================================

def sandbox_enabled():

    return os.getenv(
        "ONDC_SANDBOX_CALLBACK_ENABLED",
        "false"
    ).lower() == "true"


# =========================================
# ACK / NACK RESPONSE
# =========================================

def acknowledgement():

    return {
        "message": {
            "ack": {
                "status": "ACK"
            }
        }
    }


def reject_request(reason, status_code=400):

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

    # Check whether sandbox is enabled

    if not sandbox_enabled():

        return reject_request(
            "Sandbox disabled", 404
        )

    # Check sandbox access token

    expected_token = os.getenv(
        "ONDC_SANDBOX_CALLBACK_TOKEN", ""
    )

    if (
        not expected_token
        or not secrets.compare_digest(
            token, expected_token
        )
    ):

        return reject_request(
            "Access denied", 403
        )

    # Validate action

    if action not in ALLOWED_CALLBACKS:

        return reject_request(
            "Unsupported callback", 404
        )

    try:

        # Read request with size restriction

        body = bytearray()

        async for chunk in request.stream():

            if len(body) + len(chunk) > MAX_BODY_SIZE:

                return reject_request(
                    "Request too large", 413
                )

            body.extend(chunk)

        # Parse JSON

        payload = json.loads(body)

        if not isinstance(payload, dict):

            return reject_request(
                "Invalid payload"
            )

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

        # Validate protocol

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

        # Validate catalogue structure

        if action == "on_search":

            catalog = message.get("catalog")

            if not isinstance(catalog, dict):

                return reject_request(
                    "Invalid catalogue"
                )

            if not isinstance(
                catalog.get("providers"), list
            ):

                return reject_request(
                    "Invalid providers"
                )

        # Correlate and store sandbox callback

        result = await run_in_threadpool(
            record_sandbox_callback,
            payload
        )

        if not result["success"]:

            return reject_request(
                result["reason"]
            )

        if result.get("duplicate"):

            print("[SANDBOX] Duplicate callback")

            return acknowledgement()

        print("[SANDBOX] Callback stored")
        print("[SANDBOX] Signature verified: NO")
        print(
            "[SANDBOX] Action:",
            action
        )

        return acknowledgement()

    except (
        json.JSONDecodeError,
        UnicodeDecodeError
    ):

        return reject_request(
            "Invalid JSON"
        )

    except Exception as error:

        print(
            "[SANDBOX ERROR]",
            type(error).__name__
        )

        return reject_request(
            "Unable to process callback",
            500
        )


import os
import json

from pathlib import Path
from datetime import datetime, timezone
from collections import deque

from dotenv import dotenv_values
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.integrations.ondc_verification import (
    verify_authorization,
    parse_authorization_header
)

from app.integrations.ondc_transactions import (
    initialize_transaction_db,
    record_callback
)


# =========================================
# BASE DIRECTORY
# =========================================

BASE_DIR = Path(__file__).resolve().parents[2]


# =========================================
# TRUSTED SANDBOX KEYS
# =========================================

TRUSTED_KEYS = {}

LOCAL_AUTH_TEST = (
    os.getenv("ONDC_LOCAL_AUTH_TEST", "false")
    .lower() == "true"
)

if LOCAL_AUTH_TEST:

    keys = dotenv_values(
        BASE_DIR / ".env.ondc"
    )

    public_key = keys.get(
        "ONDC_SIGNING_PUBLIC_KEY"
    )

    if not public_key:

        raise RuntimeError(
            "Local signing public key not found"
        )

    TRUSTED_KEYS = {
        "metro-sahayak.onrender.com|local-test-key-001|ed25519":
            public_key
    }

    print("[AUTH] Local authentication test enabled")

else:

    print("[AUTH] Local authentication test disabled")


# =========================================
# INITIALIZE SANDBOX SERVER
# =========================================

app = FastAPI(
    title="Metro Sahayak - ONDC Sandbox",
    version="2.1.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None
)


# =========================================
# INITIALIZE TRANSACTION DATABASE
# =========================================

initialize_transaction_db()


# =========================================
# CALLBACK STORAGE AND CONFIGURATION
# =========================================

callback_history = deque(maxlen=50)

MAX_BODY_SIZE = 1024 * 1024

ALLOWED_ACTIONS = {
    "on_search",
    "on_select",
    "on_init",
    "on_confirm",
    "on_status",
    "on_cancel"
}


# =========================================
# HEALTH CHECK
# =========================================

@app.get("/")
async def health_check():

    return {
        "service": "Metro Sahayak",
        "module": "ONDC Callback Server",
        "domain": "ONDC:TRV11",
        "version": "2.1.0",
        "environment": "sandbox",
        "authentication": "required",
        "local_auth_test": LOCAL_AUTH_TEST,
        "transaction_tracking": "enabled",
        "duplicate_detection": "enabled",
        "status": "running"
    }


# =========================================
# ACKNOWLEDGEMENT RESPONSE
# =========================================

def acknowledgement():

    return {
        "message": {
            "ack": {
                "status": "ACK"
            }
        }
    }


# =========================================
# REJECTION RESPONSE
# =========================================

def reject_request(
    reason,
    status_code=400
):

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
# PROCESS INCOMING CALLBACK
# =========================================

@app.post("/{action}")
async def receive_callback(
    action: str,
    request: Request
):

    # -------------------------------------
    # VALIDATE CALLBACK ACTION
    # -------------------------------------

    if action not in ALLOWED_ACTIONS:

        return reject_request(
            "Unsupported callback",
            404
        )

    try:

        # ---------------------------------
        # READ ORIGINAL REQUEST BODY
        # ---------------------------------

        body = bytearray()

        async for chunk in request.stream():

            if len(body) + len(chunk) > MAX_BODY_SIZE:

                return reject_request(
                    "Request too large",
                    413
                )

            body.extend(chunk)

        body = bytes(body)


        # ---------------------------------
        # VERIFY SENDER AUTHENTICATION
        # ---------------------------------

        authorization = request.headers.get(
            "Authorization", ""
        )

        verified, reason = verify_authorization(
            body,
            authorization,
            TRUSTED_KEYS
        )

        if not verified:

            print("[AUTH REJECTED]", reason)

            return reject_request(
                "Authentication failed",
                401
            )

        print("[AUTH SUCCESS] Signature verified")


        # ---------------------------------
        # EXTRACT AUTHENTICATED SENDER
        # ---------------------------------

        authorization_fields = (
            parse_authorization_header(
                authorization
            )
        )

        sender_key_id = authorization_fields[
            "keyId"
        ]


        # ---------------------------------
        # PARSE JSON PAYLOAD
        # ---------------------------------

        payload = json.loads(body)

        if not isinstance(payload, dict):

            return reject_request(
                "Invalid payload"
            )

        context = payload.get("context", {})

        if not isinstance(context, dict):

            return reject_request(
                "Invalid context"
            )


        # ---------------------------------
        # VALIDATE ONDC CONTEXT
        # ---------------------------------

        if context.get("action") != action:

            return reject_request(
                "Action mismatch"
            )

        if context.get("domain") != "ONDC:TRV11":

            return reject_request(
                "Invalid domain"
            )

        if context.get("version") != "2.1.0":

            return reject_request(
                "Unsupported version"
            )


        # ---------------------------------
        # EXTRACT TRANSACTION INFORMATION
        # ---------------------------------

        transaction_id = context.get(
            "transaction_id"
        )

        message_id = context.get(
            "message_id"
        )

        if (
            not isinstance(transaction_id, str)
            or not transaction_id.strip()
            or not isinstance(message_id, str)
            or not message_id.strip()
        ):

            return reject_request(
                "Missing or invalid transaction/message ID"
            )


        # ---------------------------------
        # VALIDATE MESSAGE
        # ---------------------------------

        message = payload.get("message")

        if not isinstance(message, dict):

            return reject_request(
                "Invalid message"
            )


        # ---------------------------------
        # CORRELATE AUTHENTICATED CALLBACK
        # ---------------------------------

        result = record_callback(
            payload,
            sender_key_id
        )

        if not result["success"]:

            print(
                "[TRANSACTION REJECTED]",
                result["reason"]
            )

            return reject_request(
                result["reason"],
                400
            )


        # ---------------------------------
        # HANDLE DUPLICATE CALLBACK
        # ---------------------------------

        if result.get("duplicate"):

            print(
                "[DUPLICATE CALLBACK] "
                "Already processed"
            )

            return acknowledgement()


        # ---------------------------------
        # DATABASE STORAGE SUCCESS
        # ---------------------------------

        print(
            "[DB] Callback correlated and stored"
        )


        # ---------------------------------
        # STORE RECENT CALLBACK IN MEMORY
        # ---------------------------------

        callback_history.append({

            "received_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "action": action,

            "transaction_id": transaction_id,

            "message_id": message_id,

            "sender_key_id": sender_key_id,

            "verified": True,

            "payload": payload
        })


        # ---------------------------------
        # PRINT CALLBACK METADATA
        # ---------------------------------

        print("\n" + "=" * 50)

        print("ONDC SANDBOX CALLBACK RECEIVED")

        print("Action:", action)

        print(
            "Transaction ID:",
            repr(transaction_id)
        )

        print(
            "Message ID:",
            repr(message_id)
        )

        print("Signature verified: Yes")

        print("Transaction correlated: Yes")

        print("Duplicate callback: No")

        print("Database storage: Success")

        print(
            "Recent callbacks:",
            len(callback_history)
        )

        print("=" * 50)


        # ---------------------------------
        # RETURN ACK
        # ---------------------------------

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
            "[CALLBACK ERROR]",
            type(error).__name__
        )

        return reject_request(
            "Unable to process callback",
            500
        )


import os
import json
import argparse
import requests

from copy import deepcopy
from pathlib import Path
from dotenv import load_dotenv

from app.integrations.ondc_sandbox_payloads import (
    build_sandbox_init_payload,
    generate_timestamp,
    WORKBENCH_URL
)

from app.integrations.ondc_sandbox_transactions import (
    get_sandbox_transaction,
    register_sandbox_request,
    mark_request_sent,
    record_ack
)


# =========================================
# CONFIGURATION
# =========================================

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

INIT_URL = WORKBENCH_URL + "/init"

NETWORK_ENABLED = os.getenv(
    "ONDC_SANDBOX_NETWORK_ENABLED",
    "false"
).lower() == "true"


# =========================================
# RETRIEVE STORED CALLBACK
# =========================================

def get_callback(details, action):

    callbacks = [
        row for row in details["callbacks"]
        if row["action"] == action
    ]

    if not callbacks:
        raise RuntimeError(
            f"No {action} callback found"
        )

    payload = callbacks[-1]["payload"]

    if isinstance(payload, str):
        payload = json.loads(payload)

    return payload


# =========================================
# INITIALISE METRO BOOKING
# =========================================

def init_metro(transaction_id, send=False):

    details = get_sandbox_transaction(
        transaction_id
    )

    # Retrieve previous responses

    search_callback = get_callback(
        details,
        "on_search"
    )

    print("Search callback retrieval: PASS")

    select_callback = get_callback(
        details,
        "on_select"
    )

    print("Select callback retrieval: PASS")

    # Generate INIT payload

    payload = build_sandbox_init_payload(
        select_callback=select_callback,
        search_callback=search_callback
    )

    context = payload["context"]

    order = payload["message"]["order"]

    message_id = context["message_id"]

    # Verify transaction continuity

    if context["transaction_id"] != transaction_id:
        raise RuntimeError(
            "Transaction ID mismatch"
        )

    # Validate callback URL

    token = os.getenv(
        "ONDC_SANDBOX_CALLBACK_TOKEN",
        ""
    )

    expected_bap_uri = (
        "https://metro-sahayak.onrender.com/"
        f"sandbox/{token}"
    )

    if (
        not token
        or context["bap_uri"] != expected_bap_uri
    ):
        raise RuntimeError(
            "Sandbox callback URL mismatch"
        )

    # Ensure payment remains unpaid

    for payment in order["payments"]:

        if payment["status"] != "NOT-PAID":
            raise RuntimeError(
                "Unexpected payment status"
            )

    # Display request summary

    print("=" * 55)
    print("ONDC METRO INIT REQUEST")
    print("=" * 55)

    print("Transaction ID:", transaction_id)
    print("Message ID:", message_id)

    print(
        "Provider ID:",
        order["provider"]["id"]
    )

    print(
        "Item ID:",
        order["items"][0]["id"]
    )

    print(
        "Quantity:",
        order["items"][0]["quantity"]["selected"]["count"]
    )

    print(
        "Payment status:",
        order["payments"][0]["status"]
    )

    # Protect callback token

    safe_payload = deepcopy(payload)

    safe_payload["context"]["bap_uri"] = (
        "[HIDDEN]"
    )

    print(json.dumps(safe_payload, indent=2))

    # Dry run

    if not send:

        print("=" * 55)

        print("INIT preparation: PASS")

        print("Network request sent: NO")

        print("Payment made: NO")

        return

    # Verify sandbox networking

    if not NETWORK_ENABLED:

        print("Sandbox network access disabled")

        return

    if os.getenv(
        "ONDC_ENABLE_NETWORK",
        "false"
    ).lower() != "false":

        raise RuntimeError(
            "Non-sandbox networking must remain disabled"
        )

    expected_url = (
        "https://workbench.ondc.tech/"
        "api-service/ONDC:TRV11/2.1.0/"
        "seller/init"
    )

    if INIT_URL != expected_url:

        raise RuntimeError(
            "Unexpected Workbench endpoint"
        )

    # Prevent repeated INIT attempts

    if any(
        row["action"] == "init"
        for row in details["requests"]
    ):

        raise RuntimeError(
            "INIT already attempted. "
            "Review existing request status first."
        )

    # Refresh timestamp

    context["timestamp"] = generate_timestamp()

    # Register request

    register_sandbox_request(payload)

    print("[DB] INIT request registered")

    mark_request_sent(message_id)

    # Send INIT request

    try:

        response = requests.post(

            INIT_URL,

            json=payload,

            headers={
                "Content-Type": "application/json"
            },

            timeout=60,

            allow_redirects=False
        )

    except requests.exceptions.RequestException:

        print("Network request failed")

        print("Delivery status: UNKNOWN")

        print("Do not retry automatically")

        raise SystemExit(1) from None

    # Process acknowledgement

    try:

        response_data = response.json()

        if not isinstance(response_data, dict):

            response_data = {
                "error": "Unexpected response format"
            }

    except ValueError:

        response_data = {
            "error": "Non-JSON response"
        }

    record_ack(
        message_id,
        response.status_code,
        response_data
    )

    # Retrieve updated transaction

    details = get_sandbox_transaction(
        transaction_id
    )

    init_request = next(

        row for row in details["requests"]

        if row["message_id"] == message_id

    )

    init_callbacks = [

        row for row in details["callbacks"]

        if row["action"] == "on_init"

        and row["message_id"] == message_id

    ]

    print("=" * 55)

    print("HTTP Status:", response.status_code)

    print(
        "Request Status:",
        init_request["status"]
    )

    print(
        "INIT callbacks:",
        len(init_callbacks)
    )

    print("Transaction ID:", transaction_id)

    print("Payment made: NO")

    print("=" * 55)


# =========================================
# COMMAND LINE EXECUTION
# =========================================

if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--transaction-id",
        required=True
    )

    parser.add_argument(
        "--send",
        action="store_true"
    )

    args = parser.parse_args()

    init_metro(

        transaction_id=args.transaction_id,

        send=args.send
    )

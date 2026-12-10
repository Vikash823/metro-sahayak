
import os
import json
import argparse
import requests

from copy import deepcopy
from pathlib import Path
from dotenv import load_dotenv

from app.integrations.ondc_sandbox_payloads import (
    build_sandbox_select_payload,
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

SELECT_URL = WORKBENCH_URL + "/select"

NETWORK_ENABLED = os.getenv(
    "ONDC_SANDBOX_NETWORK_ENABLED",
    "false"
).lower() == "true"


# =========================================
# RETRIEVE SEARCH CALLBACK
# =========================================

def get_search_callback(transaction_id):

    details = get_sandbox_transaction(
        transaction_id
    )

    callbacks = [
        row for row in details["callbacks"]
        if row["action"] == "on_search"
    ]

    if not callbacks:

        raise RuntimeError(
            "No on_search callback found"
        )

    callback = callbacks[-1]["payload"]

    if isinstance(callback, str):

        callback = json.loads(callback)

    return callback


# =========================================
# SELECT METRO TICKET
# =========================================

def select_metro(
    transaction_id,
    provider_id="P1",
    item_id="I1",
    quantity=2,
    send=False
):

    callback = get_search_callback(
        transaction_id
    )

    print("Search callback retrieval: PASS")

    payload = build_sandbox_select_payload(

        search_callback=callback,

        provider_id=provider_id,

        item_id=item_id,

        quantity=quantity
    )

    context = payload["context"]

    message_id = context["message_id"]

    # Verify callback token configuration

    token = os.getenv(
        "ONDC_SANDBOX_CALLBACK_TOKEN", ""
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

    print("=" * 55)

    print("ONDC METRO SELECT REQUEST")

    print("=" * 55)

    print("Transaction ID:", transaction_id)
    print("Message ID:", message_id)
    print("Provider ID:", provider_id)
    print("Item ID:", item_id)
    print("Quantity:", quantity)

    # Hide callback token

    safe_payload = deepcopy(payload)

    safe_payload["context"]["bap_uri"] = (
        "[HIDDEN]"
    )

    print(json.dumps(safe_payload, indent=2))

    # Dry run

    if not send:

        print("=" * 55)
        print("SELECT preparation: PASS")
        print("Network request sent: NO")

        return

    if not NETWORK_ENABLED:

        print("Sandbox network access disabled")

        return

    expected_url = (
        "https://workbench.ondc.tech/"
        "api-service/ONDC:TRV11/2.1.0/"
        "seller/select"
    )

    if SELECT_URL != expected_url:

        raise RuntimeError(
            "Unexpected Workbench endpoint"
        )

    # Prevent duplicate selection attempts

    details = get_sandbox_transaction(
        transaction_id
    )

    if any(
        row["action"] == "select"
        for row in details["requests"]
    ):

        raise RuntimeError(
            "SELECT already attempted. "
            "Review existing request status first."
        )

    # Refresh timestamp

    context["timestamp"] = (
        generate_timestamp()
    )

    # Register outgoing request

    register_sandbox_request(payload)

    print("[DB] SELECT request registered")

    mark_request_sent(message_id)

    try:

        response = requests.post(

            SELECT_URL,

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

    select_request = next(

        row for row in details["requests"]

        if row["message_id"] == message_id

    )

    select_callbacks = [

        row for row in details["callbacks"]

        if row["action"] == "on_select"

        and row["message_id"] == message_id

    ]

    print("=" * 55)

    print("HTTP Status:", response.status_code)

    print(
        "Request Status:",
        select_request["status"]
    )

    print(
        "SELECT callbacks:",
        len(select_callbacks)
    )

    print("Transaction ID:", transaction_id)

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
        "--provider",
        default="P1"
    )

    parser.add_argument(
        "--item",
        default="I1"
    )

    parser.add_argument(
        "--quantity",
        type=int,
        default=2
    )

    parser.add_argument(
        "--send",
        action="store_true"
    )

    args = parser.parse_args()

    select_metro(

        transaction_id=args.transaction_id,

        provider_id=args.provider,

        item_id=args.item,

        quantity=args.quantity,

        send=args.send
    )

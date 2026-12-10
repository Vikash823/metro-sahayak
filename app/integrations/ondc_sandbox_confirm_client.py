
import os
import json
import argparse
import requests

from pathlib import Path
from dotenv import load_dotenv

from app.integrations.ondc_sandbox_payloads import (
    build_sandbox_confirm_payload,
    generate_timestamp,
    WORKBENCH_URL
)

from app.integrations.ondc_sandbox_transactions import (
    get_sandbox_transaction,
    register_sandbox_request,
    mark_request_sent,
    record_ack
)


BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

CONFIRM_URL = WORKBENCH_URL + "/confirm"


def parse_payload(row):

    payload = row["payload"]

    if isinstance(payload, str):
        payload = json.loads(payload)

    return payload


def confirm_metro(
    transaction_id,
    send=False,
    simulate_payment=False
):

    # -------------------------------------
    # SANDBOX SAFETY CHECKS
    # -------------------------------------

    if os.getenv("ONDC_ENV") != "sandbox":
        raise RuntimeError("Sandbox environment required")

    if os.getenv("ONDC_ENABLE_NETWORK", "false").lower() != "false":
        raise RuntimeError("Production networking must be disabled")

    if not simulate_payment:
        raise RuntimeError("Explicit mock payment flag required")

    expected_url = (
        "https://workbench.ondc.tech/"
        "api-service/ONDC:TRV11/2.1.0/"
        "seller/confirm"
    )

    if CONFIRM_URL != expected_url:
        raise RuntimeError("Unexpected endpoint")

    # -------------------------------------
    # RETRIEVE EXISTING TRANSACTION
    # -------------------------------------

    details = get_sandbox_transaction(transaction_id)

    callbacks = [
        row for row in details["callbacks"]
        if row["action"] == "on_init"
    ]

    if not callbacks:
        raise RuntimeError("No on_init callback found")

    init_callback = parse_payload(callbacks[-1])

    print("INIT callback retrieval: PASS")

    init_message_id = init_callback["context"]["message_id"]

    init_requests = [
        row for row in details["requests"]
        if row["action"] == "init"
        and row["message_id"] == init_message_id
    ]

    if not init_requests:
        raise RuntimeError("Matching INIT request not found")

    init_request = parse_payload(init_requests[-1])

    # -------------------------------------
    # GENERATE CONFIRM PAYLOAD
    # -------------------------------------

    payload = build_sandbox_confirm_payload(
        init_callback=init_callback,
        init_request=init_request,
        simulate_payment=simulate_payment
    )

    context = payload["context"]

    order = payload["message"]["order"]

    payment = order["payments"][0]

    message_id = context["message_id"]

    # -------------------------------------
    # VERIFY CALLBACK URL
    # -------------------------------------

    token = os.getenv(
        "ONDC_SANDBOX_CALLBACK_TOKEN", ""
    )

    expected_bap_uri = (
        "https://metro-sahayak.onrender.com/"
        f"sandbox/{token}"
    )

    if not token or context["bap_uri"] != expected_bap_uri:
        raise RuntimeError("Sandbox callback URL mismatch")

    # -------------------------------------
    # DISPLAY SAFE SUMMARY
    # -------------------------------------

    print("=" * 55)

    print("ONDC METRO CONFIRM REQUEST")

    print("=" * 55)

    print("Transaction ID:", transaction_id)

    print("Message ID:", message_id)

    print("Provider ID:", order["provider"]["id"])

    print("Item ID:", order["items"][0]["id"])

    print(
        "Quantity:",
        order["items"][0]["quantity"]["selected"]["count"]
    )

    print("Payment ID:", payment["id"])

    print("Amount:", payment["params"]["amount"])

    print("Payment status: SIMULATED PAID")

    print("Real payment made: NO")

    # -------------------------------------
    # DRY RUN
    # -------------------------------------

    if not send:

        print("CONFIRM preparation: PASS")

        print("Network request sent: NO")

        return

    if os.getenv(
        "ONDC_SANDBOX_NETWORK_ENABLED", "false"
    ).lower() != "true":

        raise RuntimeError("Sandbox networking disabled")

    # -------------------------------------
    # PREVENT DUPLICATE CONFIRM
    # -------------------------------------

    if any(
        row["action"] == "confirm"
        for row in details["requests"]
    ):

        raise RuntimeError(
            "CONFIRM already attempted. "
            "Review existing transaction."
        )

    # -------------------------------------
    # REGISTER REQUEST
    # -------------------------------------

    context["timestamp"] = generate_timestamp()

    register_sandbox_request(payload)

    print("[DB] CONFIRM request registered")

    mark_request_sent(message_id)

    # -------------------------------------
    # SEND WORKBENCH REQUEST
    # -------------------------------------

    try:

        response = requests.post(

            CONFIRM_URL,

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

    # -------------------------------------
    # RECORD ACKNOWLEDGEMENT
    # -------------------------------------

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

    # -------------------------------------
    # VERIFY TRANSACTION
    # -------------------------------------

    details = get_sandbox_transaction(transaction_id)

    confirm_request = next(

        row for row in details["requests"]

        if row["message_id"] == message_id
    )

    confirm_callbacks = [

        row for row in details["callbacks"]

        if row["action"] == "on_confirm"

        and row["message_id"] == message_id
    ]

    print("=" * 55)

    print("HTTP Status:", response.status_code)

    print("Request Status:", confirm_request["status"])

    print("CONFIRM callbacks:", len(confirm_callbacks))

    print("Transaction ID:", transaction_id)

    print("Real payment made: NO")

    print("=" * 55)


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--transaction-id",
        required=True
    )

    parser.add_argument(
        "--simulate-payment",
        action="store_true"
    )

    parser.add_argument(
        "--send",
        action="store_true"
    )

    args = parser.parse_args()

    confirm_metro(

        transaction_id=args.transaction_id,

        send=args.send,

        simulate_payment=args.simulate_payment
    )

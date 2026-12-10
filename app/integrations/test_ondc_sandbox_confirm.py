
import json

from pathlib import Path
from copy import deepcopy
from decimal import Decimal
from dotenv import load_dotenv

from app.integrations.ondc_sandbox_transactions import (
    get_sandbox_transaction
)

from app.integrations.ondc_sandbox_payloads import (
    build_sandbox_confirm_payload
)


BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")


TRANSACTION_ID = (
    "1acba8a2-3445-4c03-a29c-01a252301845"
)


def parse_payload(row):

    payload = row["payload"]

    if isinstance(payload, str):

        payload = json.loads(payload)

    return payload


def run_test():

    print("=" * 55)

    print("ONDC METRO CONFIRM PAYLOAD TEST")

    print("=" * 55)

    # Retrieve existing transaction

    details = get_sandbox_transaction(
        TRANSACTION_ID
    )

    # Retrieve actual on_init callback

    callbacks = [

        row for row in details["callbacks"]

        if row["action"] == "on_init"

    ]

    if not callbacks:

        raise RuntimeError(
            "No on_init callback found"
        )

    init_callback = parse_payload(
        callbacks[-1]
    )

    print("INIT callback retrieval: PASS")

    # Retrieve matching original INIT request

    message_id = init_callback["context"]["message_id"]

    requests = [

        row for row in details["requests"]

        if row["action"] == "init"

        and row["message_id"] == message_id

    ]

    if not requests:

        raise RuntimeError(
            "Matching INIT request not found"
        )

    init_request = parse_payload(
        requests[-1]
    )

    print("Original INIT request retrieval: PASS")

    # Generate CONFIRM payload

    payload = build_sandbox_confirm_payload(

        init_callback=init_callback,

        init_request=init_request,

        simulate_payment=True

    )

    context = payload["context"]

    order = payload["message"]["order"]

    payment = order["payments"][0]

    # Validate transaction

    assert context["action"] == "confirm"

    assert context["transaction_id"] == TRANSACTION_ID

    assert context["message_id"] != message_id

    print("Transaction continuity: PASS")

    print("Message ID generation: PASS")

    # Validate booking information

    assert order["provider"]["id"] == "P1"

    assert order["items"][0]["id"] == "I1"

    assert order["items"][0]["quantity"]["selected"]["count"] == 2

    print("Booking information: PASS")

    # Validate simulated payment

    original_order = init_callback["message"]["order"]

    original_payment = original_order["payments"][0]

    original_quote = original_order["quote"]["price"]

    assert payment["id"] == original_payment["id"]

    assert payment["status"] == "PAID"

    assert Decimal(payment["params"]["amount"]) == Decimal(
        original_quote["value"]
    )

    assert payment["params"]["transaction_id"] == TRANSACTION_ID

    assert original_payment["status"] == "NOT-PAID"

    print("Payment ID validation: PASS")

    print("Payment amount validation: PASS")

    print("Mock payment preparation: PASS")

    # Validate commercial terms

    tag_codes = {

        tag["descriptor"]["code"]

        for tag in order["tags"]

    }

    assert "BAP_TERMS" in tag_codes

    assert "BPP_TERMS" in tag_codes

    print("Commercial terms validation: PASS")

    # Booking summary

    print("=" * 55)

    print("Provider ID:", order["provider"]["id"])

    print("Item ID:", order["items"][0]["id"])

    print(
        "Quantity:",
        order["items"][0]["quantity"]["selected"]["count"]
    )

    print("Payment ID:", payment["id"])

    print("Amount:", payment["params"]["amount"])

    print("Currency:", payment["params"]["currency"])

    print("Mock payment status:", payment["status"])

    # Mask sensitive fields

    safe_payload = deepcopy(payload)

    safe_payload["context"]["bap_uri"] = "[HIDDEN]"

    safe_payload["message"]["order"]["billing"] = {
        "name": "[HIDDEN]",
        "email": "[HIDDEN]",
        "phone": "[HIDDEN]"
    }

    for tag in safe_payload["message"]["order"]["tags"]:

        for term in tag.get("list", []):

            if term["descriptor"]["code"] in {

                "SETTLEMENT_BANK_CODE",

                "SETTLEMENT_BANK_ACCOUNT_NUMBER"

            }:

                term["value"] = "[HIDDEN]"

    print("=" * 55)

    print(json.dumps(safe_payload, indent=2))

    print("=" * 55)

    print("CONFIRM payload generation: PASS")

    print("Network request sent: NO")

    print("Real payment made: NO")


if __name__ == "__main__":

    run_test()

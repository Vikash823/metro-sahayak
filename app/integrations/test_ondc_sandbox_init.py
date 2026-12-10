
import json

from copy import deepcopy

from app.integrations.ondc_sandbox_transactions import (
    get_sandbox_transaction
)

from app.integrations.ondc_sandbox_payloads import (
    build_sandbox_init_payload
)


TRANSACTION_ID = (
    "1acba8a2-3445-4c03-a29c-01a252301845"
)


def get_callback(details, action):

    callbacks = [

        row for row in details["callbacks"]

        if row["action"] == action

    ]

    if not callbacks:

        raise RuntimeError(
            f"{action} callback not found"
        )

    payload = callbacks[-1]["payload"]

    if isinstance(payload, str):

        payload = json.loads(payload)

    return payload


def run_test():

    print("=" * 55)
    print("ONDC METRO INIT PAYLOAD TEST")
    print("=" * 55)

    # Retrieve transaction from Neon

    details = get_sandbox_transaction(
        TRANSACTION_ID
    )

    # Retrieve previous callbacks

    search_callback = get_callback(
        details,
        "on_search"
    )

    print("Search catalogue retrieval: PASS")

    select_callback = get_callback(
        details,
        "on_select"
    )

    print("Seller quotation retrieval: PASS")

    # Generate INIT payload

    payload = build_sandbox_init_payload(

        select_callback=select_callback,

        search_callback=search_callback

    )

    context = payload["context"]

    order = payload["message"]["order"]

    # Validate transaction continuity

    assert (
        context["transaction_id"]
        == TRANSACTION_ID
    )

    assert (
        context["message_id"]
        != select_callback["context"]["message_id"]
    )

    assert context["action"] == "init"

    print("Transaction continuity: PASS")
    print("Message ID generation: PASS")

    # Validate booking details

    assert order["provider"]["id"] == "P1"

    assert order["items"][0]["id"] == "I1"

    assert (
        order["items"][0]["quantity"]["selected"]["count"]
        == 2
    )

    assert (
        order["payments"][0]["status"]
        == "NOT-PAID"
    )

    print("Booking details validation: PASS")
    print("Payment status validation: PASS")

    # Display booking summary

    quote = select_callback["message"]["order"]["quote"]

    print("=" * 55)

    print("Provider ID:", order["provider"]["id"])

    print("Item ID:", order["items"][0]["id"])

    print(
        "Quantity:",
        order["items"][0]["quantity"]["selected"]["count"]
    )

    print("Quoted fare:", quote["price"]["value"])

    print("Payment status:", order["payments"][0]["status"])

    for term in order["tags"][0]["list"]:

        if term["descriptor"]["code"] == "SETTLEMENT_AMOUNT":

            print("Settlement amount:", term["value"])

    # Hide secret callback URL

    safe_payload = deepcopy(payload)

    safe_payload["context"]["bap_uri"] = "[HIDDEN]"

    print("=" * 55)

    print(json.dumps(safe_payload, indent=2))

    print("=" * 55)

    print("INIT payload generation: PASS")

    print("Network request sent: NO")

    print("Payment made: NO")


if __name__ == "__main__":

    run_test()

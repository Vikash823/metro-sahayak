
import json

from copy import deepcopy
from decimal import Decimal

from app.integrations.ondc_sandbox_transactions import (
    get_sandbox_transaction
)

from app.integrations.ondc_sandbox_payloads import (
    build_sandbox_select_payload
)


TRANSACTION_ID = (
    "1acba8a2-3445-4c03-a29c-01a252301845"
)

PROVIDER_ID = "P1"

ITEM_ID = "I1"

QUANTITY = 2


def run_test():

    print("=" * 55)

    print("ONDC METRO SELECT PAYLOAD TEST")

    print("=" * 55)

    # Retrieve existing transaction

    details = get_sandbox_transaction(
        TRANSACTION_ID
    )

    callbacks = [

        row for row in details["callbacks"]

        if row["action"] == "on_search"

    ]

    if not callbacks:

        raise RuntimeError(
            "No on_search callback found"
        )

    print("Search callback retrieval: PASS")

    callback = callbacks[-1]["payload"]

    if isinstance(callback, str):

        callback = json.loads(callback)

    # Generate SELECT payload

    payload = build_sandbox_select_payload(

        search_callback=callback,

        provider_id=PROVIDER_ID,

        item_id=ITEM_ID,

        quantity=QUANTITY

    )

    # Verify transaction continuity

    assert (
        payload["context"]["transaction_id"]
        == TRANSACTION_ID
    )

    assert (
        payload["context"]["message_id"]
        != callback["context"]["message_id"]
    )

    print("Transaction continuity: PASS")

    print("New message ID generation: PASS")

    # Extract selected ticket information

    catalog = callback["message"]["catalog"]

    provider = next(

        p for p in catalog["providers"]

        if p["id"] == PROVIDER_ID

    )

    item = next(

        i for i in provider["items"]

        if i["id"] == ITEM_ID

    )

    unit_price = Decimal(
        item["price"]["value"]
    )

    total_price = unit_price * QUANTITY

    print("=" * 55)

    print("Provider:", provider["descriptor"]["name"])

    print("Provider ID:", PROVIDER_ID)

    print("Ticket:", item["descriptor"]["name"])

    print("Item ID:", ITEM_ID)

    print("Quantity:", QUANTITY)

    print("Unit Price:", unit_price)

    print("Estimated Total:", total_price)

    # Hide secret callback URL before printing

    safe_payload = deepcopy(payload)

    safe_payload["context"]["bap_uri"] = (
        "[HIDDEN]"
    )

    print("=" * 55)

    print(json.dumps(safe_payload, indent=2))

    print("=" * 55)

    print("SELECT payload generation: PASS")

    print("Network request sent: NO")


if __name__ == "__main__":

    run_test()

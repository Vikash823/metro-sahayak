
import json

from uuid import uuid4
from datetime import datetime, timezone


# =========================================
# SANDBOX CONFIGURATION
# =========================================

DOMAIN = "ONDC:TRV11"
VERSION = "2.1.0"

BAP_ID = "metro-sahayak.onrender.com"

BAP_URI = "https://metro-sahayak.onrender.com"

BPP_ID = "dev-automation.ondc.org"

# Placeholder from official mock payload
BPP_URI = "https://bpp.example.com"

COUNTRY_CODE = "IND"
CITY_CODE = "std:011"

WORKBENCH_URL = (
    "https://workbench.ondc.tech/api-service/"
    "ONDC:TRV11/2.1.0/seller"
)


# =========================================
# GENERATE UNIQUE ID
# =========================================

def generate_id():

    return str(uuid4())


# =========================================
# GENERATE CURRENT UTC TIMESTAMP
# =========================================

def generate_timestamp():

    return datetime.now(
        timezone.utc
    ).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


# =========================================
# BUILD SANDBOX CONTEXT
# =========================================

def build_context(
    action,
    transaction_id=None
):

    return {

        "domain": DOMAIN,

        "action": action,

        "timestamp": generate_timestamp(),

        "transaction_id": (
            transaction_id or generate_id()
        ),

        "message_id": generate_id(),

        "bap_id": BAP_ID,

        "bap_uri": BAP_URI,

        "ttl": "PT30S",

        "version": VERSION,

        "location": {

            "country": {
                "code": COUNTRY_CODE
            },

            "city": {
                "code": CITY_CODE
            }

        },

        "bpp_id": BPP_ID,

        "bpp_uri": BPP_URI

    }


# =========================================
# BUILD METRO SEARCH PAYLOAD
# =========================================

def build_sandbox_search_payload(
    source="SHAHEED_STHAL",
    destination="AZADPUR"
):

    if source == destination:

        raise ValueError(
            "Source and destination must be different"
        )

    return {

        "context": build_context("search"),

        "message": {

            "intent": {

                "fulfillment": {

                    "stops": [

                        {

                            "type": "START",

                            "location": {

                                "descriptor": {
                                    "code": source
                                }

                            }

                        },

                        {

                            "type": "END",

                            "location": {

                                "descriptor": {
                                    "code": destination
                                }

                            }

                        }

                    ],

                    "vehicle": {
                        "category": "METRO"
                    }

                },

                "payment": {
                    "collected_by": "BPP"
                },

                "tags": [

                    {

                        "descriptor": {

                            "code": "BAP_TERMS",

                            "name": "BAP Terms of Engagement"

                        },

                        "display": False,

                        "list": [

                            {

                                "descriptor": {

                                    "code":
                                        "BUYER_FINDER_FEES_PERCENTAGE"

                                },

                                "value": "1"

                            },

                            {

                                "descriptor": {
                                    "code": "STATIC_TERMS"
                                },

                                "value": (
                                    "https://api.example-bap.com/"
                                    "booking/terms"
                                )

                            },

                            {

                                "descriptor": {
                                    "code": "DELAY_INTEREST"
                                },

                                "value": "2.5"

                            }

                        ]

                    }

                ]

            }

        }

    }


# =========================================
# LOCAL PAYLOAD TEST
# =========================================

# =========================================
# BUILD METRO SELECT PAYLOAD
# =========================================

def build_sandbox_select_payload(
    search_callback,
    provider_id="P1",
    item_id="I1",
    quantity=2
):

    from copy import deepcopy

    callback_context = search_callback["context"]

    if callback_context["action"] != "on_search":

        raise ValueError(
            "Expected on_search callback"
        )

    catalog = search_callback["message"]["catalog"]

    # Find selected provider

    provider = next(
        (
            p for p in catalog["providers"]
            if p["id"] == provider_id
        ),
        None
    )

    if provider is None:

        raise ValueError("Provider not found")

    # Find selected ticket

    item = next(
        (
            i for i in provider["items"]
            if i["id"] == item_id
        ),
        None
    )

    if item is None:

        raise ValueError("Ticket item not found")

    # Validate ticket quantity

    minimum = item["quantity"]["minimum"]["count"]

    maximum = item["quantity"]["maximum"]["count"]

    if (
        type(quantity) is not int
        or not minimum <= quantity <= maximum
    ):

        raise ValueError(
            f"Quantity must be between "
            f"{minimum} and {maximum}"
        )

    # Preserve transaction context

    context = deepcopy(callback_context)

    context.update({

        "action": "select",

        "message_id": generate_id(),

        "timestamp": generate_timestamp(),

        "ttl": "PT30S"

    })

    # Build SELECT request

    return {

        "context": context,

        "message": {

            "order": {

                "items": [

                    {

                        "id": item_id,

                        "quantity": {

                            "selected": {

                                "count": quantity

                            }

                        }

                    }

                ],

                "provider": {

                    "id": provider_id

                }

            }

        }

    }

# =========================================
# BUILD METRO INIT PAYLOAD
# =========================================

def build_sandbox_init_payload(
    select_callback,
    search_callback
):

    from copy import deepcopy
    from decimal import Decimal

    callback_context = select_callback["context"]

    if callback_context["action"] != "on_select":
        raise ValueError("Expected on_select callback")

    order = select_callback["message"]["order"]

    # Retrieve seller quotation

    quote = order["quote"]["price"]

    total_amount = Decimal(quote["value"])

    currency = quote["currency"]

    if currency != "INR" or total_amount <= 0:
        raise ValueError("Invalid quotation")

    # Retrieve provider and selected items

    provider_id = order["provider"]["id"]

    items = [
        {
            "id": item["id"],
            "quantity": {
                "selected": {
                    "count": item["quantity"]["selected"]["count"]
                }
            }
        }
        for item in order["items"]
    ]

    # Retrieve seller terms from search catalogue

    catalog = search_callback["message"]["catalog"]

    fee_percentage = None

    for tag in catalog.get("tags", []):

        if tag["descriptor"]["code"] == "BPP_TERMS":

            for term in tag.get("list", []):

                if (
                    term["descriptor"]["code"]
                    == "BUYER_FINDER_FEES_PERCENTAGE"
                ):

                    fee_percentage = Decimal(term["value"])

    if fee_percentage is None:

        raise ValueError("Buyer finder fee not found")

    # Calculate proposed mock settlement amount

    settlement_amount = (
        total_amount * fee_percentage / Decimal("100")
    ).quantize(Decimal("0.01"))

    # Preserve transaction context

    context = deepcopy(callback_context)

    context.update({

        "action": "init",

        "message_id": generate_id(),

        "timestamp": generate_timestamp(),

        "ttl": "PT30S"

    })

    # Synthetic billing details for sandbox

    billing = {

        "name": "Test Customer",

        "email": "test.customer@example.com",

        "phone": "+91-0000000000"

    }

    # Payment information

    payments = [

        {

            "collected_by": "BPP",

            "status": "NOT-PAID",

            "type": "PRE-ORDER"

        }

    ]

    # Mock BAP commercial terms

    terms = {

        "BUYER_FINDER_FEES_PERCENTAGE": str(fee_percentage),

        "SETTLEMENT_AMOUNT": str(settlement_amount),

        "SETTLEMENT_TYPE": "NEFT",

        "DELAY_INTEREST": "2.5",

        "STATIC_TERMS":
            "https://api.example-bap.com/booking/terms",

        "MANDATORY_ARBITRATION": "true",

        "COURT_JURISDICTION": "New Delhi"

    }

    tags = [

        {

            "descriptor": {

                "code": "BAP_TERMS",

                "name": "BAP Terms of Engagement"

            },

            "display": False,

            "list": [

                {

                    "descriptor": {"code": code},

                    "value": value

                }

                for code, value in terms.items()

            ]

        }

    ]

    # Final INIT payload

    return {

        "context": context,

        "message": {

            "order": {

                "items": items,

                "provider": {

                    "id": provider_id

                },

                "billing": billing,

                "payments": payments,

                "tags": tags

            }

        }

    }

# =========================================
# BUILD METRO CONFIRM PAYLOAD
# =========================================

def build_sandbox_confirm_payload(
    init_callback,
    init_request,
    simulate_payment=False
):

    import os

    from copy import deepcopy
    from decimal import Decimal

    # Sandbox safety checks

    if os.getenv("ONDC_ENV", "") != "sandbox":

        raise RuntimeError(
            "Mock confirmation requires sandbox environment"
        )

    if os.getenv("ONDC_ENABLE_NETWORK", "false").lower() != "false":

        raise RuntimeError(
            "Production networking must remain disabled"
        )

    if not simulate_payment:

        raise RuntimeError(
            "Explicit mock payment simulation required"
        )

    callback_context = init_callback["context"]

    if callback_context["action"] != "on_init":

        raise ValueError("Expected on_init callback")

    transaction_id = callback_context["transaction_id"]

    if init_request["context"]["transaction_id"] != transaction_id:

        raise ValueError("Transaction mismatch")

    if init_request["context"]["message_id"] != callback_context["message_id"]:

        raise ValueError("Message ID mismatch")

    if init_request["context"]["action"] != "init":

        raise ValueError("Expected original init request")

    order = init_callback["message"]["order"]

    requested_order = init_request["message"]["order"]

    # Retrieve final quotation

    quote = order["quote"]["price"]

    amount = Decimal(quote["value"])

    currency = quote["currency"]

    if not amount.is_finite() or amount <= 0:

        raise ValueError("Invalid quotation amount")

    if currency != "INR":

        raise ValueError("Invalid currency")

    # Retrieve selected ticket items

    items = [

        {

            "id": item["id"],

            "quantity": {

                "selected": {

                    "count": item["quantity"]["selected"]["count"]

                }

            }

        }

        for item in order["items"]

    ]

    if items != requested_order["items"]:

        raise ValueError("Selected items mismatch")

    provider_id = order["provider"]["id"]

    if provider_id != requested_order["provider"]["id"]:

        raise ValueError("Provider mismatch")

    # Retrieve billing information

    billing = deepcopy(order["billing"])

    # Retrieve seller-generated payment

    seller_payments = order["payments"]

    if len(seller_payments) != 1:

        raise ValueError(
            "Expected one sandbox payment"
        )

    payment = seller_payments[0]

    if payment["status"] != "NOT-PAID":

        raise ValueError("Unexpected payment status")

    if payment["collected_by"] != "BPP":

        raise ValueError("Unexpected payment collector")

    if payment["type"] != "PRE-ORDER":

        raise ValueError("Unexpected payment type")

    # SIMULATED PAYMENT — SANDBOX ONLY

    payments = [

        {

            "id": payment["id"],

            "collected_by": payment["collected_by"],

            "status": "PAID",

            "type": payment["type"],

            "params": {

                "transaction_id": transaction_id,

                "currency": currency,

                "amount": format(amount, ".2f")

            }

        }

    ]

    # Retrieve original buyer terms

    bap_terms = next(

        deepcopy(tag)

        for tag in requested_order["tags"]

        if tag["descriptor"]["code"] == "BAP_TERMS"

    )

    # Add additional terms from CONFIRM sample

    additional_terms = {

        "SETTLEMENT_WINDOW": "P30D",

        "SETTLEMENT_BASIS": "Delivery"

    }

    existing_codes = {

        term["descriptor"]["code"]

        for term in bap_terms["list"]

    }

    for code, value in additional_terms.items():

        if code not in existing_codes:

            bap_terms["list"].append({

                "descriptor": {"code": code},

                "value": value

            })

    # Retrieve actual seller terms

    bpp_terms = next(

        deepcopy(tag)

        for tag in order["tags"]

        if tag["descriptor"]["code"] == "BPP_TERMS"

    )

    # Preserve transaction context

    context = deepcopy(callback_context)

    context.update({

        "action": "confirm",

        "message_id": generate_id(),

        "timestamp": generate_timestamp(),

        "ttl": "PT30S"

    })

    # Final CONFIRM payload

    return {

        "context": context,

        "message": {

            "order": {

                "items": items,

                "provider": {

                    "id": provider_id

                },

                "billing": billing,

                "payments": payments,

                "tags": [

                    bap_terms,

                    bpp_terms

                ]

            }

        }

    }

if __name__ == "__main__":

    payload = build_sandbox_search_payload()

    print("=" * 55)
    print("METRO SANDBOX SEARCH PAYLOAD")
    print("=" * 55)

    print(
        json.dumps(
            payload,
            indent=2
        )
    )

    print("=" * 55)

    print("Target:", WORKBENCH_URL + "/search")

    print("Payload generation: PASS")

    print("Network request sent: NO")

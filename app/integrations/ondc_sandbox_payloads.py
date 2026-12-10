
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

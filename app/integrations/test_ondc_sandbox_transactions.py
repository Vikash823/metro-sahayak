
from copy import deepcopy
from uuid import uuid4

from app.integrations.ondc_sandbox_payloads import (
    build_sandbox_search_payload,
    generate_timestamp
)

from app.integrations.ondc_sandbox_transactions import (
    initialize_sandbox_db,
    register_sandbox_request,
    mark_request_sent,
    record_ack,
    record_sandbox_callback,
    get_sandbox_transaction
)


def check(name, result):

    print(
        f"{name}: {'PASS' if result else 'FAIL'}"
    )

    return bool(result)


def run_tests():

    initialize_sandbox_db()

    results = []

    # Generate request

    payload = build_sandbox_search_payload()

    context = payload["context"]

    transaction_id = context["transaction_id"]

    message_id = context["message_id"]

    # Register request

    registered = register_sandbox_request(payload)

    results.append(check(
        "Request registration",
        registered["status"] == "PREPARED"
    ))

    # Generate simulated callback

    callback = {
        "context": {
            **context,
            "action": "on_search",
            "timestamp": generate_timestamp()
        },
        "message": {
            "catalog": {
                "providers": []
            }
        }
    }

    # Reject callback before dispatch

    result = record_sandbox_callback(callback)

    results.append(check(
        "Inactive request rejection",
        not result["success"]
    ))

    # Simulate dispatch

    mark_request_sent(message_id)

    # Store callback

    result = record_sandbox_callback(callback)

    results.append(check(
        "Sandbox callback storage",
        result["success"]
    ))

    # Test duplicate

    result = record_sandbox_callback(callback)

    results.append(check(
        "Duplicate callback detection",
        result.get("duplicate") is True
    ))

    # Test unknown message

    invalid = deepcopy(callback)

    invalid["context"]["message_id"] = str(uuid4())

    result = record_sandbox_callback(invalid)

    results.append(check(
        "Unknown message rejection",
        not result["success"]
    ))

    # Test wrong transaction

    invalid = deepcopy(callback)

    invalid["context"]["transaction_id"] = str(uuid4())

    result = record_sandbox_callback(invalid)

    results.append(check(
        "Transaction mismatch rejection",
        not result["success"]
    ))

    # Test conflicting duplicate

    invalid = deepcopy(callback)

    invalid["message"]["catalog"]["providers"] = [
        {"id": "P999"}
    ]

    result = record_sandbox_callback(invalid)

    results.append(check(
        "Conflicting duplicate rejection",
        not result["success"]
    ))

    # Simulate ACK arriving after callback

    record_ack(
        message_id,
        200,
        {
            "message": {
                "ack": {
                    "status": "ACK"
                }
            }
        }
    )

    # Verify database records

    details = get_sandbox_transaction(
        transaction_id
    )

    results.append(check(
        "Database storage verification",
        len(details["callbacks"]) == 1
        and len(details["requests"]) == 1
    ))

    results.append(check(
        "Final request status",
        details["requests"][0]["status"]
        == "CALLBACK_RECEIVED"
    ))

    results.append(check(
        "Authentication bypass recorded",
        details["callbacks"][0][
            "authentication_verified"
        ] is False
    ))

    print("=" * 50)

    print("SANDBOX TRANSACTION TEST SUMMARY")

    print("Transaction ID:", transaction_id)

    print(
        "Tests passed:",
        f"{sum(results)}/{len(results)}"
    )

    print("External network request: NO")

    print("=" * 50)

    if not all(results):

        raise SystemExit(1)


if __name__ == "__main__":

    run_tests()

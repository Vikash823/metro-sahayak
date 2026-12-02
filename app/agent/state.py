from typing import TypedDict, Optional


class MetroState(TypedDict, total=False):

    # Customer input and response
    user_input: str
    response: str

    # Customer information
    phone_number: str
    customer_name: str

    # Journey details
    source: Optional[str]
    destination: Optional[str]
    passengers: Optional[int]

    # Validated station IDs
    source_id: Optional[int]
    destination_id: Optional[int]

    # Station confirmation
    pending_field: Optional[str]
    station_options: list

    # Intent
    intent: str

    # Backend results
    route_details: dict
    fare_details: dict

    # Transaction details
    booking_id: Optional[str]
    booking_details: dict
    payment_details: dict
    tickets: list

    # Workflow control
    stage: str
    next_action: str


def initial_state():

    return MetroState(
        user_input="",
        response="",

        phone_number="TEST_USER_001",
        customer_name="Demo Customer",

        source=None,
        destination=None,
        passengers=None,

        source_id=None,
        destination_id=None,

        pending_field=None,
        station_options=[],

        intent="booking",

        route_details={},
        fare_details={},

        booking_id=None,
        booking_details={},
        payment_details={},
        tickets=[],

        stage="COLLECT_DETAILS",
        next_action="extract"
    )
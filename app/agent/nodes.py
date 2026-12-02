import json
from typing import Optional, Literal

from pydantic import BaseModel
from google.genai import types

from app.agent.state import MetroState, initial_state
from app.agent.llm_client import client, MODEL_NAME

from app.services.station_service import search_station
from app.services.route_service import find_shortest_route
from app.services.fare_service import get_fare

from app.services.booking_service import (
    create_booking,
    process_simulated_payment,
    get_booking_details
)


# ----------------------------------
# STRUCTURED LLM OUTPUT
# ----------------------------------

class JourneyExtraction(BaseModel):

    intent: Literal[
        "booking",
        "route",
        "fare",
        "greeting",
        "unknown"
    ]

    source: Optional[str] = None
    destination: Optional[str] = None
    passengers: Optional[int] = None


# ----------------------------------
# NODE 1: HANDLE CUSTOMER INPUT
# ----------------------------------

def handle_input(state: MetroState):

    text = state["user_input"].strip().lower()
    stage = state["stage"]

    # Reset conversation
    if text in ["restart", "new booking", "reset"]:

        return {
            **initial_state(),
            "response": (
                "Welcome to Metro Sahayak! "
                "Please enter your journey details."
            ),
            "next_action": "end"
        }

    # Handle cancellation before booking creation
    if text in ["cancel", "stop"]:

        booking_id = state.get("booking_id")

        message = "Current journey session cleared."

        if booking_id:
            message += (
                f" Existing test booking {booking_id} "
                "remains in the database."
            )

        return {
            **initial_state(),
            "response": message,
            "next_action": "end"
        }

    # Station selection
    if stage == "CONFIRM_STATION":

        options = state["station_options"]
        selected = None

        if text.isdigit():

            index = int(text) - 1

            if 0 <= index < len(options):
                selected = options[index]

        elif text in ["yes", "y", "haan", "confirm"]:

            if len(options) == 1:
                selected = options[0]

        else:

            for option in options:

                if text == option["station_name"].lower():
                    selected = option
                    break

        if selected is None:

            return {
                "response": (
                    "Please select a valid station "
                    "from the displayed options, or type cancel."
                ),
                "next_action": "end"
            }

        field = state["pending_field"]

        return {
            field: selected["station_name"],
            f"{field}_id": selected["station_id"],
            "pending_field": None,
            "station_options": [],
            "stage": "COLLECT_DETAILS",
            "next_action": "validate"
        }

    # Booking confirmation
    if stage == "CONFIRM_BOOKING":

        if text in [
            "yes", "y", "confirm",
            "confirm booking", "haan"
        ]:

            return {
                "next_action": "book"
            }

        if text in ["no", "n", "nahi"]:

            return {
                **initial_state(),
                "response": "Booking cancelled. No booking created.",
                "next_action": "end"
            }

        return {
            "response": (
                "Type 'confirm' to create your test booking, "
                "or 'cancel' to restart."
            ),
            "next_action": "end"
        }

    # Separate payment confirmation
    if stage == "CONFIRM_PAYMENT":

        if text in [
            "yes", "y",
            "pay", "simulate payment", "haan"
        ]:

            return {
                "next_action": "pay"
            }

        return {
            "response": (
                "Type 'pay' to simulate payment, "
                "or 'cancel' to leave the booking pending."
            ),
            "next_action": "end"
        }

    # After completed booking
    if stage == "COMPLETED":

        return {
            "response": (
                "Your test booking is already confirmed. "
                "Type 'new booking' to start another journey."
            ),
            "next_action": "end"
        }

    return {
        "next_action": "extract"
    }


# ----------------------------------
# NODE 2: EXTRACT JOURNEY DETAILS
# ----------------------------------

def extract_details(state: MetroState):

    print("[NODE] Extracting journey details")

    current_details = {
        "source": state.get("source"),
        "destination": state.get("destination"),
        "passengers": state.get("passengers"),
        "intent": state.get("intent")
    }

    prompt = f"""
    You extract metro journey information.

    Support English, Hindi and Hinglish.

    Current conversation details:
    {json.dumps(current_details)}

    Latest customer message:
    {state['user_input']}

    Rules:

    - Extract the customer's source and destination.
    - Preserve previously collected information unless
      the customer changes it.
    - Preserve station names as entered by the customer.
      Do not silently correct spelling.
    - Never invent missing information.
    - Do not assume a passenger count.
    - Extract zero or invalid passenger counts as provided.
    - Identify whether the user wants booking, route
      information or fare information.
    - If the customer provides a new complete journey,
      do not carry over an old passenger count unless
      explicitly requested.
    - Use null for missing values.
    """

    try:

        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=JourneyExtraction,
                temperature=0
            )
        )

        extracted = JourneyExtraction.model_validate_json(
            response.text
        )

    except Exception as error:

        print(f"[LLM ERROR] {error}")

        return {
            "response": (
                "I could not process your message. "
                "Please try again or type cancel."
            ),
            "next_action": "end"
        }

    print("[EXTRACTED]", extracted.model_dump())

    if extracted.intent == "greeting":

        return {
            "response": (
                "Namaste! Welcome to Metro Sahayak.\n"
                "Please enter your source station, "
                "destination and number of passengers."
            ),
            "next_action": "end"
        }

    if extracted.intent == "unknown":

        return {
            "response": (
                "I can help with metro routes, fares and "
                "simulated ticket bookings for Lines 2A and 7."
            ),
            "next_action": "end"
        }

    return {
        "source": extracted.source,
        "destination": extracted.destination,
        "passengers": extracted.passengers,
        "intent": extracted.intent,

        # Reset IDs if station names have changed
        "source_id": (
            state.get("source_id")
            if extracted.source == state.get("source")
            else None
        ),

        "destination_id": (
            state.get("destination_id")
            if extracted.destination == state.get("destination")
            else None
        ),

        "next_action": "validate"
    }


# ----------------------------------
# NODE 3: VALIDATE JOURNEY
# ----------------------------------

def validate_journey(state: MetroState):

    print("[NODE] Validating journey")

    passengers = state.get("passengers")

    if passengers is not None:

        if not 1 <= passengers <= 6:

            return {
                "passengers": None,
                "response": (
                    "Passenger count must be between 1 and 6. "
                    "How many tickets do you need?"
                ),
                "next_action": "end"
            }

    updates = {}

    for field in ["source", "destination"]:

        station_name = state.get(field)

        if not station_name:

            return {
                **updates,
                "response": f"Please enter your {field} station.",
                "next_action": "end"
            }

        # Already validated
        if state.get(f"{field}_id"):
            continue

        matches = search_station(station_name)

        if not matches:

            return {
                **updates,
                field: None,
                f"{field}_id": None,
                "response": (
                    f"Station '{station_name}' was not found. "
                    f"Please enter a valid {field} station."
                ),
                "next_action": "end"
            }

        # Exact match
        if (
            len(matches) == 1
            and matches[0]["match_type"] == "EXACT"
        ):

            updates[field] = matches[0]["station_name"]
            updates[f"{field}_id"] = matches[0]["station_id"]

        # Partial, fuzzy or ambiguous match
        else:

            options_text = "\n".join(
                f"{i}. {station['station_name']}"
                for i, station in enumerate(matches, start=1)
            )

            return {
                **updates,
                "pending_field": field,
                "station_options": matches,
                "stage": "CONFIRM_STATION",
                "response": (
                    f"Please confirm your {field} station:\n"
                    f"{options_text}\n"
                    "Enter the option number."
                ),
                "next_action": "end"
            }

    source_id = updates.get(
        "source_id", state.get("source_id")
    )

    destination_id = updates.get(
        "destination_id", state.get("destination_id")
    )

    if source_id == destination_id:

        return {
            **updates,
            "destination": None,
            "destination_id": None,
            "response": (
                "Source and destination cannot be the same. "
                "Please enter another destination."
            ),
            "next_action": "end"
        }

    if passengers is None and state["intent"] != "route":

        return {
            **updates,
            "response": "How many passengers?",
            "next_action": "end"
        }

    return {
        **updates,
        "next_action": "calculate"
    }


# ----------------------------------
# NODE 4: CALCULATE ROUTE AND FARE
# ----------------------------------

def calculate_journey(state: MetroState):

    print("[NODE] Calculating route and fare")

    route = find_shortest_route(
        state["source_id"],
        state["destination_id"]
    )

    if "error" in route:

        return {
            "response": route["error"],
            "next_action": "end"
        }

    route_text = " -> ".join(route["route"])

    summary = (
        f"Journey Summary\n\n"
        f"From: {route['source']}\n"
        f"To: {route['destination']}\n"
        f"Lines: {', '.join(route['lines_used'])}\n"
        f"Stops: {route['total_stops']}\n"
        f"Interchanges: {route['total_interchanges']}\n"
        f"Route: {route_text}\n"
    )

    # Route enquiry does not require booking
    if state["intent"] == "route":

        return {
            "route_details": route,
            "response": summary,
            "stage": "COLLECT_DETAILS",
            "next_action": "end"
        }

    fare = get_fare(
        state["source_id"],
        state["destination_id"],
        state["passengers"]
    )

    if "error" in fare:

        return {
            "response": fare["error"],
            "next_action": "end"
        }

    summary += (
        f"Passengers: {fare['passengers']}\n"
        f"Fare per person: Rs. {fare['fare_per_person']:.2f}\n"
        f"Total test fare: Rs. {fare['total_fare']:.2f}\n\n"
        "Prototype only. No real tickets or payments.\n"
    )

    # Fare enquiry does not create a booking
    if state["intent"] == "fare":

        return {
            "route_details": route,
            "fare_details": fare,
            "response": summary,
            "stage": "COLLECT_DETAILS",
            "next_action": "end"
        }

    return {
        "route_details": route,
        "fare_details": fare,
        "response": (
            summary +
            "\nType 'confirm' to create your test booking."
        ),
        "stage": "CONFIRM_BOOKING",
        "next_action": "end"
    }


# ----------------------------------
# NODE 5: CREATE BOOKING
# ----------------------------------

def book_journey(state: MetroState):

    print("[NODE] Creating booking")

    # Deterministic guardrail
    if state["stage"] != "CONFIRM_BOOKING":

        return {
            "response": "Booking confirmation required.",
            "next_action": "end"
        }

    booking = create_booking(
        state["phone_number"],
        state["customer_name"],
        state["source_id"],
        state["destination_id"],
        state["passengers"]
    )

    if "error" in booking:

        return {
            "response": booking["error"],
            "next_action": "end"
        }

    return {
        "booking_id": booking["booking_id"],
        "booking_details": booking,
        "stage": "CONFIRM_PAYMENT",
        "response": (
            "Test booking created successfully!\n\n"
            f"Booking ID: {booking['booking_id']}\n"
            f"Amount: Rs. {booking['total_fare']:.2f}\n"
            "Status: PENDING\n\n"
            "Type 'pay' to simulate payment."
        ),
        "next_action": "end"
    }


# ----------------------------------
# NODE 6: PROCESS SIMULATED PAYMENT
# ----------------------------------

def pay_journey(state: MetroState):

    print("[NODE] Processing simulated payment")

    # Deterministic guardrail
    if state["stage"] != "CONFIRM_PAYMENT":

        return {
            "response": "Payment confirmation required.",
            "next_action": "end"
        }

    result = process_simulated_payment(
        state["booking_id"],
        success=True
    )

    if "error" in result:

        return {
            "response": result["error"],
            "next_action": "end"
        }

    if result.get("booking_status") != "CONFIRMED":

        return {
            "response": "Payment could not be confirmed.",
            "next_action": "end"
        }

    # Read persisted records, including on duplicate confirmation
    details = get_booking_details(state["booking_id"])

    tickets = details.get("tickets", [])

    ticket_text = "\n".join(
        f"Passenger {ticket['passenger_number']}: "
        f"{ticket['ticket_id']}"
        for ticket in tickets
    )

    return {
        "payment_details": result,
        "tickets": tickets,
        "stage": "COMPLETED",
        "response": (
            "Simulated payment successful!\n\n"
            "Test booking confirmed.\n\n"
            f"Booking ID: {state['booking_id']}\n"
            f"Tickets generated: {len(tickets)}\n\n"
            f"{ticket_text}\n\n"
            "SIMULATED TICKETS - NOT VALID FOR TRAVEL.\n"
            "Type 'new booking' for another journey."
        ),
        "next_action": "end"
    }
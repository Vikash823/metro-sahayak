from fastapi.responses import StreamingResponse

from app.services.ticket_service import (
    generate_ticket_qr
)
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from app.services.station_service import (
    get_all_stations,
    search_station,
    get_station_lines
)

from app.services.route_service import (
    find_shortest_route
)

from app.services.fare_service import get_fare

from app.services.booking_service import (
    create_booking,
    process_simulated_payment,
    get_booking_details
)


app = FastAPI(
    title="Metro Sahayak API",
    description="AI Public Transport Booking Platform - Simulation",
    version="1.0.0"
)


# ------------------------------
# REQUEST MODELS
# ------------------------------

class BookingRequest(BaseModel):

    phone_number: str = Field(min_length=1, max_length=20)
    customer_name: str = Field(min_length=1, max_length=100)
    source_station_id: int = Field(gt=0)
    destination_station_id: int = Field(gt=0)
    passengers: int = Field(ge=1, le=6)


class PaymentRequest(BaseModel):

    booking_id: str
    success: bool


# ------------------------------
# ERROR HANDLER
# ------------------------------

def validate_result(result, status_code=400):

    if "error" in result:

        raise HTTPException(
            status_code=status_code,
            detail=result["error"]
        )

    return result


# ------------------------------
# HEALTH CHECK
# ------------------------------

@app.get("/")
def home():

    return {
        "application": "Metro Sahayak",
        "status": "Running",
        "version": "1.0.0",
        "environment": "SIMULATION"
    }


# ------------------------------
# STATION APIs
# ------------------------------

@app.get("/stations")
def stations():

    results = get_all_stations()

    return {
        "total_stations": len(results),
        "stations": results
    }


@app.get("/stations/search")
def station_search(
    query: str = Query(min_length=1)
):

    results = search_station(query)

    return {
        "query": query,
        "total_matches": len(results),
        "stations": results
    }


@app.get("/stations/{station_id}/lines")
def station_lines(station_id: int):

    results = get_station_lines(station_id)

    if not results:
        raise HTTPException(
            status_code=404,
            detail="Station or metro line not found"
        )

    return {
        "station_id": station_id,
        "lines": results
    }


# ------------------------------
# ROUTE API
# ------------------------------

@app.get("/route")
def calculate_route(
    source_id: int = Query(gt=0),
    destination_id: int = Query(gt=0)
):

    result = find_shortest_route(
        source_id,
        destination_id
    )

    return validate_result(result)


# ------------------------------
# FARE API
# ------------------------------

@app.get("/fare")
def calculate_fare(
    source_id: int = Query(gt=0),
    destination_id: int = Query(gt=0),
    passengers: int = Query(default=1, ge=1, le=6)
):

    result = get_fare(
        source_id,
        destination_id,
        passengers
    )

    return validate_result(result)


# ------------------------------
# BOOKING API
# ------------------------------

@app.post("/bookings", status_code=201)
def book_ticket(request: BookingRequest):

    result = create_booking(
        request.phone_number,
        request.customer_name,
        request.source_station_id,
        request.destination_station_id,
        request.passengers
    )

    return validate_result(result)


# ------------------------------
# SIMULATED PAYMENT API
# ------------------------------

@app.post("/bookings/payment")
def make_payment(request: PaymentRequest):

    result = process_simulated_payment(
        request.booking_id,
        request.success
    )

    return validate_result(result)


# ------------------------------
# BOOKING DETAILS API
# ------------------------------

@app.get("/bookings/{booking_id}")
def booking_details(booking_id: str):

    result = get_booking_details(booking_id)

    return validate_result(
        result,
        status_code=404
    )

@app.get("/tickets/{ticket_id}/qr")
def ticket_qr(ticket_id: str):

    try:

        image = generate_ticket_qr(ticket_id)

        return StreamingResponse(
            image,
            media_type="image/png"
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )
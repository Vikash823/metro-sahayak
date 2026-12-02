import uuid
import json

from app.db import get_connection
from app.services.fare_service import get_fare
from app.services.route_service import resolve_station


def generate_id(prefix):

    return f"{prefix}_{uuid.uuid4().hex.upper()}"


def get_or_create_user(conn, phone_number, customer_name):

    conn.execute("""
        INSERT INTO users (
            phone_number,
            customer_name
        )
        VALUES (?, ?)
        ON CONFLICT(phone_number) DO NOTHING
    """, (phone_number, customer_name))

    user = conn.execute("""
        SELECT user_id
        FROM users
        WHERE phone_number = ?
    """, (phone_number,)).fetchone()

    return user["user_id"]


def create_booking(
    phone_number,
    customer_name,
    source_id,
    destination_id,
    passengers
):

    fare = get_fare(
        source_id,
        destination_id,
        passengers
    )

    if "error" in fare:
        return fare

    booking_id = generate_id("BK")

    conn = get_connection()

    try:

        user_id = get_or_create_user(
            conn,
            phone_number,
            customer_name
        )

        conn.execute("""
            INSERT INTO bookings (
                booking_id,
                user_id,
                source_station_id,
                destination_station_id,
                passengers,
                fare_per_person_paise,
                total_fare_paise,
                booking_status,
                is_simulated
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            booking_id,
            user_id,
            source_id,
            destination_id,
            passengers,
            fare["total_fare_paise"] // passengers,
            fare["total_fare_paise"],
            "PENDING",
            1
        ))

        conn.commit()

        return {
            "booking_id": booking_id,
            **fare,
            "booking_status": "PENDING",
            "is_simulated": True
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def process_simulated_payment(booking_id, success=True):

    conn = get_connection()

    try:

        # Prevent concurrent duplicate confirmation
        conn.execute("BEGIN IMMEDIATE")

        booking = conn.execute("""
            SELECT *
            FROM bookings
            WHERE booking_id = ?
        """, (booking_id,)).fetchone()

        if booking is None:
            return {"error": "Booking not found"}

        if booking["booking_status"] == "CONFIRMED":

            return {
                "booking_id": booking_id,
                "booking_status": "CONFIRMED",
                "message": "Booking already confirmed"
            }

        if booking["booking_status"] != "PENDING":
            return {"error": "Booking is not pending"}

        if not booking["is_simulated"]:
            return {"error": "Not a simulated booking"}

        payment_id = generate_id("PAY")

        payment_status = "SUCCESS" if success else "FAILED"

        conn.execute("""
            INSERT INTO payments (
                payment_id,
                booking_id,
                amount_paise,
                payment_method,
                payment_status
            )
            VALUES (?, ?, ?, ?, ?)

            ON CONFLICT(booking_id)
            DO UPDATE SET
                payment_status = excluded.payment_status

        """, (
            payment_id,
            booking_id,
            booking["total_fare_paise"],
            "SIMULATED_UPI",
            payment_status
        ))

        if not success:

            conn.commit()

            return {
                "booking_id": booking_id,
                "payment_status": "FAILED",
                "booking_status": "PENDING"
            }

        tickets = []

        for passenger_number in range(
            1, booking["passengers"] + 1
        ):

            ticket_id = generate_id("TEST_TKT")

            qr_payload = json.dumps({
                "ticket_id": ticket_id,
                "booking_id": booking_id,
                "passenger_number": passenger_number,
                "type": "SIMULATED",
                "valid_for_travel": False
            })

            conn.execute("""
                INSERT INTO tickets (
                    ticket_id,
                    booking_id,
                    passenger_number,
                    ticket_status,
                    qr_payload
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                ticket_id,
                booking_id,
                passenger_number,
                "TEST_ISSUED",
                qr_payload
            ))

            tickets.append({
                "ticket_id": ticket_id,
                "passenger_number": passenger_number,
                "ticket_status": "TEST_ISSUED"
            })

        conn.execute("""
            UPDATE bookings
            SET booking_status = 'CONFIRMED'
            WHERE booking_id = ?
        """, (booking_id,))

        conn.commit()

        payment = conn.execute("""
            SELECT payment_id
            FROM payments
            WHERE booking_id = ?
        """, (booking_id,)).fetchone()

        return {
            "booking_id": booking_id,
            "payment_id": payment["payment_id"],
            "payment_status": "SUCCESS",
            "booking_status": "CONFIRMED",
            "total_fare": booking["total_fare_paise"] / 100,
            "tickets": tickets,
            "is_simulated": True,
            "valid_for_travel": False
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def get_booking_details(booking_id):

    conn = get_connection()

    try:

        booking = conn.execute("""
            SELECT *
            FROM bookings
            WHERE booking_id = ?
        """, (booking_id,)).fetchone()

        if booking is None:
            return {"error": "Booking not found"}

        payment = conn.execute("""
            SELECT *
            FROM payments
            WHERE booking_id = ?
        """, (booking_id,)).fetchone()

        tickets = conn.execute("""
            SELECT *
            FROM tickets
            WHERE booking_id = ?
        """, (booking_id,)).fetchall()

        return {
            "booking": dict(booking),
            "payment": dict(payment) if payment else None,
            "tickets": [dict(ticket) for ticket in tickets]
        }

    finally:
        conn.close()


if __name__ == "__main__":

    try:

        phone = input("Enter test customer phone: ")
        name = input("Enter customer name: ")

        source = input("Enter source station: ")
        destination = input("Enter destination station: ")

        passengers = int(
            input("Enter number of passengers: ")
        )

        source_id = resolve_station(source)
        destination_id = resolve_station(destination)

        booking = create_booking(
            phone,
            name,
            source_id,
            destination_id,
            passengers
        )

        print("\nBooking Details:")
        print(json.dumps(booking, indent=4))

        if "error" not in booking:

            choice = input(
                "\nSimulate successful payment? (y/n): "
            )

            result = process_simulated_payment(
                booking["booking_id"],
                success=choice.lower().strip() == "y"
            )

            print("\nTransaction Result:")
            print(json.dumps(result, indent=4))

    except ValueError as error:

        print(f"Error: {error}")
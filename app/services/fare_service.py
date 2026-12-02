import json

from app.db import get_connection

from app.services.route_service import (
    find_shortest_route,
    resolve_station
)


def get_fare(source_id, destination_id, passengers=1):

    if type(passengers) is not int or passengers < 1:
        return {
            "error": "Passenger count must be a positive integer"
        }

    if source_id == destination_id:
        return {
            "error": "Source and destination cannot be same"
        }

    route = find_shortest_route(
        source_id,
        destination_id
    )

    if "error" in route:
        return route

    conn = get_connection()

    try:

        row = conn.execute("""
            SELECT
                fare_amount_paise,
                is_simulated
            FROM fares
            WHERE source_station_id = ?
              AND destination_station_id = ?
        """, (
            source_id,
            destination_id
        )).fetchone()

        if row is None:
            return {
                "error": "Fare not available"
            }

        fare_paise = row["fare_amount_paise"]

        total_paise = fare_paise * passengers

        return {
            "source": route["source"],
            "destination": route["destination"],
            "total_stops": route["total_stops"],
            "lines_used": route["lines_used"],
            "total_interchanges": route["total_interchanges"],
            "interchanges": route["interchanges"],
            "passengers": passengers,
            "fare_per_person": fare_paise / 100,
            "total_fare": total_paise / 100,
            "total_fare_paise": total_paise,
            "currency": "INR",
            "fare_type": (
                "SIMULATED"
                if row["is_simulated"]
                else "VERIFIED"
            )
        }

    finally:
        conn.close()


if __name__ == "__main__":

    try:

        source = input("Enter source station: ")

        destination = input("Enter destination station: ")

        passengers = int(
            input("Enter number of passengers: ")
        )

        source_id = resolve_station(source)

        destination_id = resolve_station(destination)

        result = get_fare(
            source_id,
            destination_id,
            passengers
        )

        print("\nFare Details:")

        print(json.dumps(result, indent=4))

    except ValueError as error:

        print(f"Error: {error}")
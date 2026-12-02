from app.services.station_service import search_station
from app.services.route_service import find_shortest_route
from app.services.fare_service import get_fare


def search_metro_station(station_name: str) -> dict:
    """
    Search for a metro station using its name.

    Args:
        station_name: Name of the metro station.

    Returns:
        Matching station IDs, names and match types.
    """

    print(f"[TOOL] Station search: {station_name}")

    results = search_station(station_name)

    return {
        "total_matches": len(results),
        "stations": results
    }


def calculate_metro_route(
    source_id: int,
    destination_id: int
) -> dict:
    """
    Calculate the shortest metro route.

    Args:
        source_id: Confirmed source station ID.
        destination_id: Confirmed destination station ID.

    Returns:
        Journey route, stops, lines and interchanges.
    """

    print(
        f"[TOOL] Route: {source_id} -> {destination_id}"
    )

    return find_shortest_route(
        source_id,
        destination_id
    )


def calculate_metro_fare(
    source_id: int,
    destination_id: int,
    passengers: int = 1
) -> dict:
    """
    Calculate the simulated metro ticket fare.

    Args:
        source_id: Confirmed source station ID.
        destination_id: Confirmed destination station ID.
        passengers: Number of passengers between 1 and 6.

    Returns:
        Fare per passenger and total simulated fare.
    """

    print(
        f"[TOOL] Fare: {source_id} -> "
        f"{destination_id}, Passengers: {passengers}"
    )

    if passengers < 1 or passengers > 6:
        return {
            "error": "Passengers must be between 1 and 6"
        }

    return get_fare(
        source_id,
        destination_id,
        passengers
    )


METRO_TOOLS = [
    search_metro_station,
    calculate_metro_route,
    calculate_metro_fare
]
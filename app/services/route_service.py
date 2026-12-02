from collections import defaultdict, deque

from app.db import get_connection
from app.services.station_service import search_station


def build_graph():

    conn = get_connection()

    try:

        rows = conn.execute("""
            SELECT
                ml.line_code,
                ls.station_id,
                s.station_name,
                ls.station_sequence
            FROM line_stations ls
            JOIN metro_lines ml
                ON ls.line_id = ml.line_id
            JOIN stations s
                ON ls.station_id = s.station_id
            ORDER BY ml.line_id, ls.station_sequence
        """).fetchall()

    finally:
        conn.close()

    graph = defaultdict(list)
    station_names = {}
    line_groups = defaultdict(list)

    # Group stations by metro line

    for row in rows:

        station_id = row["station_id"]

        station_names[station_id] = row["station_name"]

        line_groups[row["line_code"]].append(station_id)

        graph[station_id]

    # Connect adjacent stations

    for line_code, stations in line_groups.items():

        for i in range(len(stations) - 1):

            current_station = stations[i]
            next_station = stations[i + 1]

            graph[current_station].append(
                (next_station, line_code)
            )

            graph[next_station].append(
                (current_station, line_code)
            )

    return graph, station_names


def find_shortest_route(source_id, destination_id):

    graph, station_names = build_graph()

    if source_id not in graph:
        return {"error": "Invalid source station"}

    if destination_id not in graph:
        return {"error": "Invalid destination station"}

    if source_id == destination_id:
        return {
            "error": "Source and destination cannot be same"
        }

    queue = deque([
        (source_id, [source_id], [])
    ])

    visited = {source_id}

    while queue:

        current, path, lines = queue.popleft()

        # Destination reached

        if current == destination_id:

            return prepare_route_response(
                path,
                lines,
                station_names
            )

        # Explore neighbouring stations

        for neighbour, line_code in graph[current]:

            if neighbour not in visited:

                visited.add(neighbour)

                queue.append((
                    neighbour,
                    path + [neighbour],
                    lines + [line_code]
                ))

    return {"error": "No route found"}


def prepare_route_response(path, lines, station_names):

    route = [
        station_names[station_id]
        for station_id in path
    ]

    interchanges = []

    for i in range(1, len(lines)):

        if lines[i] != lines[i - 1]:

            interchanges.append({
                "station": station_names[path[i]],
                "from_line": lines[i - 1],
                "to_line": lines[i]
            })

    return {
        "source": route[0],
        "destination": route[-1],
        "total_stops": len(path) - 1,
        "total_stations": len(path),
        "lines_used": list(dict.fromkeys(lines)),
        "total_interchanges": len(interchanges),
        "interchanges": interchanges,
        "route": route
    }


def resolve_station(station_name):

    matches = search_station(station_name)

    if not matches:
        raise ValueError(
            f"Station not found: {station_name}"
        )

    if len(matches) == 1:

        station = matches[0]

        if station["match_type"] == "EXACT":
            return station["station_id"]

        confirmation = input(
            f"Did you mean {station['station_name']}? (y/n): "
        )

        if confirmation.lower().strip() == "y":
            return station["station_id"]

        raise ValueError("Station not confirmed")

    print("\nMultiple stations found:")

    for i, station in enumerate(matches, start=1):

        print(f"{i}. {station['station_name']}")

    try:

        choice = int(input("Select station number: "))

        if 1 <= choice <= len(matches):
            return matches[choice - 1]["station_id"]

    except ValueError:
        pass

    raise ValueError("Invalid station selection")


if __name__ == "__main__":

    import json

    try:

        source = input("Enter source station: ")
        destination = input("Enter destination station: ")

        source_id = resolve_station(source)

        destination_id = resolve_station(destination)

        result = find_shortest_route(
            source_id,
            destination_id
        )

        print("\nRoute Details:")

        print(json.dumps(result, indent=4))

    except ValueError as error:

        print(f"Error: {error}")
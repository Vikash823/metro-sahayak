import re
from difflib import SequenceMatcher
from app.db import get_connection


def normalize_text(text):
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def get_all_stations():

    conn = get_connection()

    try:
        rows = conn.execute("""
            SELECT
                station_id,
                station_name,
                station_code,
                city
            FROM stations
            ORDER BY station_name
        """).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def search_station(query):

    query = normalize_text(query)

    if not query:
        return []

    stations = get_all_stations()

    exact_matches = []
    partial_matches = []
    fuzzy_matches = []

    for station in stations:

        station_name = normalize_text(
            station["station_name"]
        )

        # Exact match
        if query == station_name:

            exact_matches.append({
                **station,
                "match_type": "EXACT",
                "confidence": 100
            })

        # Partial match
        elif query in station_name:

            partial_matches.append({
                **station,
                "match_type": "PARTIAL",
                "confidence": 90
            })

        # Fuzzy match
        else:

            similarity = SequenceMatcher(
                None,
                query,
                station_name
            ).ratio()

            if similarity >= 0.65:

                fuzzy_matches.append({
                    **station,
                    "match_type": "FUZZY",
                    "confidence": round(
                        similarity * 100, 2
                    )
                })

    if exact_matches:
        return exact_matches

    if partial_matches:
        return partial_matches

    return sorted(
        fuzzy_matches,
        key=lambda x: x["confidence"],
        reverse=True
    )[:5]


def get_station_lines(station_id):

    conn = get_connection()

    try:
        rows = conn.execute("""
            SELECT
                ml.line_code,
                ml.line_name,
                ls.station_sequence
            FROM line_stations ls
            JOIN metro_lines ml
                ON ls.line_id = ml.line_id
            WHERE ls.station_id = ?
            ORDER BY ml.line_code
        """, (station_id,)).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


if __name__ == "__main__":

    while True:

        query = input(
            "\nEnter station name (or exit): "
        )

        if query.lower().strip() == "exit":
            break

        results = search_station(query)

        if not results:
            print("No matching station found.")
            continue

        for station in results:

            print("\nStation:", station["station_name"])
            print("Station ID:", station["station_id"])
            print("Match:", station["match_type"])
            print("Confidence:", station["confidence"])

            lines = get_station_lines(
                station["station_id"]
            )

            for line in lines:

                print(
                    f"Line: {line['line_code']} - "
                    f"{line['line_name']}"
                )
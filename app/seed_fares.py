from itertools import permutations

from app.db import get_connection
from app.services.route_service import find_shortest_route


def calculate_simulated_fare(total_stops):

    if total_stops <= 0:
        raise ValueError("Invalid number of stops")

    elif total_stops <= 3:
        return 10

    elif total_stops <= 6:
        return 20

    elif total_stops <= 10:
        return 30

    elif total_stops <= 15:
        return 40

    elif total_stops <= 20:
        return 50

    else:
        return 60


def seed_fares():

    conn = get_connection()

    try:

        stations = conn.execute("""
            SELECT station_id, station_name
            FROM stations
        """).fetchall()

        fare_records = []

        for source, destination in permutations(stations, 2):

            route = find_shortest_route(
                source["station_id"],
                destination["station_id"]
            )

            if "error" in route:
                continue

            total_stops = route["total_stops"]

            fare = calculate_simulated_fare(total_stops)

            fare_records.append((
                source["station_id"],
                destination["station_id"],
                fare * 100,
                1
            ))

        conn.executemany("""
            INSERT INTO fares (
                source_station_id,
                destination_station_id,
                fare_amount_paise,
                is_simulated
            )
            VALUES (?, ?, ?, ?)

            ON CONFLICT (
                source_station_id,
                destination_station_id
            )
            DO UPDATE SET
                fare_amount_paise =
                    excluded.fare_amount_paise
            WHERE fares.is_simulated = 1
        """, fare_records)

        conn.commit()

        count = conn.execute("""
            SELECT COUNT(*)
            FROM fares
        """).fetchone()[0]

        print("Fare data inserted successfully!")
        print(f"Total fare records: {count}")

        print("\nFare distribution:")

        rows = conn.execute("""
            SELECT
                fare_amount_paise / 100.0 AS fare,
                COUNT(*) AS combinations
            FROM fares
            WHERE is_simulated = 1
            GROUP BY fare_amount_paise
            ORDER BY fare_amount_paise
        """).fetchall()

        for row in rows:
            print(
                f"Rs. {row['fare']}: "
                f"{row['combinations']} routes"
            )

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


if __name__ == "__main__":
    seed_fares()
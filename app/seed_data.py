from app.db import get_connection


CITY = "Mumbai"
OPERATOR = "MMMOCL"

METRO_LINES = {
    "2A": {
        "name": "Yellow Line",
        "stations": [
            "Dahisar East",
            "Anand Nagar",
            "Kandarpada",
            "Mandapeshwar-I C Colony",
            "Eksar",
            "Borivali West",
            "Pahadi Eksar",
            "Kandivali West",
            "Dahanukarwadi",
            "Valnai",
            "Malad West",
            "Lower Malad",
            "Pahadi Goregaon",
            "Goregaon West",
            "Oshiwara",
            "Lower Oshiwara",
            "Andheri West"
        ]
    },

    "7": {
        "name": "Red Line",
        "stations": [
            "Dahisar East",
            "Ovaripada",
            "Rashtriya Udyan",
            "Devipada",
            "Magathane",
            "Poisar",
            "Akurli",
            "Kurar",
            "Dindoshi",
            "Aarey",
            "Goregaon East",
            "Jogeshwari East",
            "Mogra",
            "Gundavali"
        ]
    }
}


def seed_metro_data():

    conn = get_connection()

    try:

        for line_code, details in METRO_LINES.items():

            # Step 1: Insert metro line

            conn.execute("""
                INSERT INTO metro_lines
                (line_code, line_name, city, operator)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(city, line_code) DO NOTHING
            """, (
                line_code,
                details["name"],
                CITY,
                OPERATOR
            ))

            # Step 2: Retrieve line ID

            line_id = conn.execute("""
                SELECT line_id
                FROM metro_lines
                WHERE line_code = ?
                  AND city = ?
            """, (line_code, CITY)).fetchone()["line_id"]

            # Step 3: Insert stations

            for sequence, station_name in enumerate(
                details["stations"], start=1
            ):

                station_code = (
                    "MUM_" +
                    station_name.upper()
                    .replace(" ", "_")
                    .replace("-", "_")
                )

                conn.execute("""
                    INSERT INTO stations
                    (station_name, station_code, city)
                    VALUES (?, ?, ?)
                    ON CONFLICT(station_code) DO NOTHING
                """, (
                    station_name,
                    station_code,
                    CITY
                ))

                # Step 4: Retrieve station ID

                station_id = conn.execute("""
                    SELECT station_id
                    FROM stations
                    WHERE station_code = ?
                """, (station_code,)).fetchone()["station_id"]

                # Step 5: Map station to metro line

                conn.execute("""
                    INSERT INTO line_stations
                    (line_id, station_id, station_sequence)
                    VALUES (?, ?, ?)
                    ON CONFLICT(line_id, station_id)
                    DO NOTHING
                """, (
                    line_id,
                    station_id,
                    sequence
                ))

        conn.commit()

        print("Metro data inserted successfully!")

        # Step 6: Validate record counts

        tables = [
            "metro_lines",
            "stations",
            "line_stations",
            "fares"
        ]

        print("\nDatabase summary:")

        for table in tables:

            count = conn.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            print(f"{table}: {count} records")

    except Exception:

        conn.rollback()
        raise

    finally:

        conn.close()


if __name__ == "__main__":
    seed_metro_data()
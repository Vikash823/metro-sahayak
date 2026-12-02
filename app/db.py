import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "metro_sahayak.db"


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


def initialize_database():

    conn = get_connection()

    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS metro_lines (
                line_id INTEGER PRIMARY KEY AUTOINCREMENT,
                line_code TEXT NOT NULL,
                line_name TEXT NOT NULL,
                city TEXT NOT NULL,
                operator TEXT,
                UNIQUE(city, line_code)
            );

            CREATE TABLE IF NOT EXISTS stations (
                station_id INTEGER PRIMARY KEY AUTOINCREMENT,
                station_name TEXT NOT NULL,
                station_code TEXT UNIQUE,
                city TEXT NOT NULL,
                latitude REAL,
                longitude REAL
            );

            CREATE TABLE IF NOT EXISTS line_stations (
                line_id INTEGER NOT NULL,
                station_id INTEGER NOT NULL,
                station_sequence INTEGER NOT NULL,
                PRIMARY KEY (line_id, station_id),
                UNIQUE (line_id, station_sequence),
                FOREIGN KEY (line_id)
                    REFERENCES metro_lines(line_id),
                FOREIGN KEY (station_id)
                    REFERENCES stations(station_id)
            );

            CREATE TABLE IF NOT EXISTS fares (
                fare_id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_station_id INTEGER NOT NULL,
                destination_station_id INTEGER NOT NULL,
                fare_amount_paise INTEGER NOT NULL
                    CHECK (fare_amount_paise >= 0),
                is_simulated INTEGER NOT NULL DEFAULT 1
                    CHECK (is_simulated IN (0, 1)),
                UNIQUE (
                    source_station_id,
                    destination_station_id
                ),
                FOREIGN KEY (source_station_id)
                    REFERENCES stations(station_id),
                FOREIGN KEY (destination_station_id)
                    REFERENCES stations(station_id)
            );
        """)

        conn.commit()

        print("Database initialized successfully!")
        print(f"Database location: {DB_PATH}")

        tables = conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """).fetchall()

        print("\nAvailable tables:")

        for table in tables:
            print(f"- {table['name']}")

    finally:
        conn.close()


if __name__ == "__main__":
    initialize_database()
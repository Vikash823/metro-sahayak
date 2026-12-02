from app.db import get_connection


def initialize_booking_tables():

    conn = get_connection()

    try:

        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                phone_number TEXT NOT NULL UNIQUE,
                customer_name TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS bookings (
                booking_id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                source_station_id INTEGER NOT NULL,
                destination_station_id INTEGER NOT NULL,
                passengers INTEGER NOT NULL
                    CHECK (passengers > 0),
                fare_per_person_paise INTEGER NOT NULL,
                total_fare_paise INTEGER NOT NULL,
                booking_status TEXT NOT NULL DEFAULT 'PENDING',
                is_simulated INTEGER NOT NULL DEFAULT 1,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,

                CHECK (
                    booking_status IN (
                        'PENDING',
                        'CONFIRMED',
                        'CANCELLED'
                    )
                ),

                FOREIGN KEY (user_id)
                    REFERENCES users(user_id),

                FOREIGN KEY (source_station_id)
                    REFERENCES stations(station_id),

                FOREIGN KEY (destination_station_id)
                    REFERENCES stations(station_id)
            );

            CREATE TABLE IF NOT EXISTS payments (
                payment_id TEXT PRIMARY KEY,
                booking_id TEXT NOT NULL UNIQUE,
                amount_paise INTEGER NOT NULL,
                payment_method TEXT NOT NULL,
                payment_status TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (booking_id)
                    REFERENCES bookings(booking_id)
            );

            CREATE TABLE IF NOT EXISTS tickets (
                ticket_id TEXT PRIMARY KEY,
                booking_id TEXT NOT NULL,
                passenger_number INTEGER NOT NULL,
                ticket_status TEXT NOT NULL,
                qr_payload TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,

                UNIQUE (booking_id, passenger_number),

                FOREIGN KEY (booking_id)
                    REFERENCES bookings(booking_id)
            );
        """)

        conn.commit()

        print("Booking tables created successfully!")

        tables = conn.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """).fetchall()

        print("\nAvailable tables:")

        for table in tables:
            print(table["name"])

    finally:
        conn.close()


if __name__ == "__main__":
    initialize_booking_tables()
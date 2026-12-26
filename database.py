import sqlite3
from pathlib import Path


# ==================================
# DATABASE CONFIGURATION
# ==================================

BASE_DIR = Path(__file__).resolve().parent

DB_DIR = BASE_DIR / "database"
DB_DIR.mkdir(exist_ok=True)

DB_PATH = DB_DIR / "bus_booking.db"


# ==================================
# DATABASE CONNECTION
# ==================================

def get_db_connection():

    conn = sqlite3.connect(DB_PATH)

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys = ON")

    return conn


# ==================================
# INITIALIZE DATABASE
# ==================================

def init_db():

    conn = get_db_connection()

    cursor = conn.cursor()

    try:

        # USERS TABLE
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                name TEXT NOT NULL,

                email TEXT UNIQUE NOT NULL,

                password_hash TEXT NOT NULL,

                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

            )
        """)

        # BUSES TABLE
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS buses (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                bus_name TEXT NOT NULL,

                source TEXT NOT NULL,

                destination TEXT NOT NULL,

                departure_time TEXT NOT NULL,

                arrival_time TEXT NOT NULL,

                fare REAL NOT NULL,

                total_seats INTEGER NOT NULL

            )
        """)

        # RESERVATIONS TABLE
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS reservations (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                booking_ref TEXT UNIQUE NOT NULL,

                user_id INTEGER NOT NULL,

                bus_id INTEGER NOT NULL,

                travel_date TEXT NOT NULL,

                total_fare REAL NOT NULL,

                status TEXT DEFAULT 'CONFIRMED',

                payment_status TEXT NOT NULL
                    DEFAULT 'NOT_REQUIRED',

                payment_method TEXT,

                transaction_id TEXT UNIQUE,

                paid_at TEXT,

                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (user_id)
                    REFERENCES users(id),

                FOREIGN KEY (bus_id)
                    REFERENCES buses(id)

            )
        """)

        # BOOKINGS TABLE
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS bookings (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                booking_ref TEXT UNIQUE NOT NULL,

                user_id INTEGER NOT NULL,

                bus_id INTEGER NOT NULL,

                travel_date TEXT NOT NULL,

                seat_number INTEGER NOT NULL,

                status TEXT DEFAULT 'CONFIRMED',

                reservation_id INTEGER,

                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (user_id)
                    REFERENCES users(id),

                FOREIGN KEY (bus_id)
                    REFERENCES buses(id),

                FOREIGN KEY (reservation_id)
                    REFERENCES reservations(id)

            )
        """)

        # ==================================
        # DATABASE MIGRATIONS
        # ==================================

        # Check existing reservation columns
        reservation_columns = [
            row["name"]
            for row in cursor.execute(
                "PRAGMA table_info(reservations)"
            ).fetchall()
        ]

        if "payment_status" not in reservation_columns:

            cursor.execute("""
                ALTER TABLE reservations
                ADD COLUMN payment_status TEXT NOT NULL
                DEFAULT 'NOT_REQUIRED'
            """)

        if "payment_method" not in reservation_columns:

            cursor.execute("""
                ALTER TABLE reservations
                ADD COLUMN payment_method TEXT
            """)

        if "transaction_id" not in reservation_columns:

            cursor.execute("""
                ALTER TABLE reservations
                ADD COLUMN transaction_id TEXT
            """)

        if "paid_at" not in reservation_columns:

            cursor.execute("""
                ALTER TABLE reservations
                ADD COLUMN paid_at TEXT
            """)

        # Check existing booking columns
        booking_columns = [
            row["name"]
            for row in cursor.execute(
                "PRAGMA table_info(bookings)"
            ).fetchall()
        ]

        if "reservation_id" not in booking_columns:

            cursor.execute("""
                ALTER TABLE bookings
                ADD COLUMN reservation_id INTEGER
                REFERENCES reservations(id)
            """)

        # ==================================
        # UNIQUE CONFIRMED SEAT PROTECTION
        # ==================================

        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS unique_confirmed_seat
            ON bookings (
                bus_id,
                travel_date,
                seat_number
            )
            WHERE status = 'CONFIRMED'
        """)

        conn.commit()

        print("Database initialized successfully!")

    except Exception:

        conn.rollback()

        raise

    finally:

        conn.close()


# ==================================
# SEED SAMPLE BUS DATA
# ==================================

def seed_buses():

    conn = get_db_connection()

    try:

        cursor = conn.cursor()

        existing_buses = cursor.execute(
            "SELECT COUNT(*) FROM buses"
        ).fetchone()[0]

        if existing_buses == 0:

            sample_buses = [

                (
                    "Express Travels",
                    "Mumbai",
                    "Pune",
                    "08:00",
                    "12:00",
                    450,
                    40
                ),

                (
                    "Royal Travels",
                    "Mumbai",
                    "Pune",
                    "10:30",
                    "14:30",
                    550,
                    40
                ),

                (
                    "City Express",
                    "Pune",
                    "Mumbai",
                    "09:00",
                    "13:00",
                    500,
                    40
                ),

                (
                    "Konkan Travels",
                    "Mumbai",
                    "Ratnagiri",
                    "21:00",
                    "06:00",
                    850,
                    40
                )

            ]

            cursor.executemany("""
                INSERT INTO buses (
                    bus_name,
                    source,
                    destination,
                    departure_time,
                    arrival_time,
                    fare,
                    total_seats
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, sample_buses)

            conn.commit()

            print("Sample buses added successfully!")

        else:

            print("Bus records already exist. Skipping seed.")

    finally:

        conn.close()


# ==================================
# RUN DATABASE
# ==================================

if __name__ == "__main__":

    init_db()

    seed_buses()

    print("BusGo database is ready!")
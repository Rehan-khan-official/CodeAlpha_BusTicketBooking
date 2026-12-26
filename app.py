import sqlite3
from datetime import date,datetime
import uuid

from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash
)

from werkzeug.security import generate_password_hash, check_password_hash

from database import init_db, seed_buses, get_db_connection

app = Flask(__name__)

# Development secret key — replace before deployment
app.secret_key = "busgo-development-secret-key"

# Initialize database
init_db()
seed_buses()


@app.route("/")
def home():
    return render_template("index.html")


# USER REGISTRATION
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not email or not password:
            flash("Please fill in all required fields.", "error")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "error")
            return redirect(url_for("register"))

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return redirect(url_for("register"))

        password_hash = generate_password_hash(password)

        conn = get_db_connection()

        try:
            conn.execute("""
                INSERT INTO users (name, email, password_hash)
                VALUES (?, ?, ?)
            """, (name, email, password_hash))

            conn.commit()

            flash("Account created successfully. Please sign in.", "success")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            flash("An account with this email already exists.", "error")
            return redirect(url_for("register"))

        finally:
            conn.close()

    return render_template("register.html")


# USER LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db_connection()

        user = conn.execute("""
            SELECT * FROM users WHERE email = ?
        """, (email,)).fetchone()

        conn.close()

        if user and check_password_hash(user["password_hash"], password):

            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]

            flash("Welcome back!", "success")
            return redirect(url_for("home"))

        flash("Invalid email or password.", "error")
        return redirect(url_for("login"))

    return render_template("login.html")


# USER LOGOUT
@app.route("/logout")
def logout():

    session.clear()
    flash("You have been logged out.", "success")

    return redirect(url_for("home"))


# BUS SEARCH
@app.route("/search", methods=["GET", "POST"])
def search_buses():

    buses = []
    travel_date = ""

    if request.method == "POST":

        source = request.form.get("source", "").strip()
        destination = request.form.get("destination", "").strip()
        travel_date = request.form.get("travel_date", "").strip()

        if not source or not destination or not travel_date:
            flash("Please select your source, destination and travel date.", "error")
            return redirect(url_for("home"))

        conn = get_db_connection()

        try:
            buses = conn.execute("""
                SELECT * FROM buses
                WHERE LOWER(source) = LOWER(?)
                AND LOWER(destination) = LOWER(?)
                ORDER BY departure_time
            """, (source, destination)).fetchall()

        finally:
            conn.close()

    return render_template(
        "buses.html",
        buses=buses,
        travel_date=travel_date
    )

# SEAT SELECTION
@app.route("/select-seats/<int:bus_id>")
def select_seats(bus_id):

    # Login check
    if "user_id" not in session:
        flash("Please login before booking a seat.", "error")
        return redirect(url_for("login"))

    travel_date = request.args.get("travel_date", "").strip()

    # Validate travel date
    try:
        selected_date = date.fromisoformat(travel_date)

        if selected_date < date.today():
            flash("Please select today or a future travel date.", "error")
            return redirect(url_for("home"))

    except ValueError:
        flash("Invalid travel date. Please search again.", "error")
        return redirect(url_for("home"))

    conn = get_db_connection()

    try:
        # Find selected bus
        bus = conn.execute("""
            SELECT * FROM buses
            WHERE id = ?
        """, (bus_id,)).fetchone()

        if bus is None:
            flash("Bus service not found.", "error")
            return redirect(url_for("home"))

        # Find already booked seats for this bus and date
        booked_seats = conn.execute("""
            SELECT seat_number
            FROM bookings
            WHERE bus_id = ?
            AND travel_date = ?
            AND status = 'CONFIRMED'
        """, (bus_id, travel_date)).fetchall()

        booked_seats = [
            row["seat_number"] for row in booked_seats
        ]

    finally:
        conn.close()

    return render_template(
        "seats.html",
        bus=bus,
        travel_date=travel_date,
        booked_seats=booked_seats
    )
# CONFIRM BOOKING - CREATE PENDING RESERVATION
@app.route("/confirm-booking", methods=["POST"])
def confirm_booking():

    if "user_id" not in session:
        flash("Please login before booking.", "error")
        return redirect(url_for("login"))

    bus_id = request.form.get("bus_id", type=int)
    travel_date = request.form.get("travel_date", "").strip()
    selected_seats = request.form.get("selected_seats", "").strip()

    # Validate travel date
    try:
        selected_date = date.fromisoformat(travel_date)

        if selected_date < date.today():
            flash("Please select today or a future travel date.", "error")
            return redirect(url_for("home"))

    except (ValueError, TypeError):
        flash("Invalid travel date.", "error")
        return redirect(url_for("home"))

    # Validate selected seats
    try:
        seats = [int(seat.strip()) for seat in selected_seats.split(",")]

        if not seats or len(seats) != len(set(seats)):
            raise ValueError

        if any(seat <= 0 for seat in seats):
            raise ValueError

    except ValueError:
        flash("Please select valid seats.", "error")
        return redirect(url_for("home"))

    conn = get_db_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        bus = conn.execute(
            "SELECT * FROM buses WHERE id = ?",
            (bus_id,)
        ).fetchone()

        if bus is None:
            conn.rollback()
            flash("Bus service not found.", "error")
            return redirect(url_for("home"))

        if any(seat > bus["total_seats"] for seat in seats):
            conn.rollback()
            flash("Invalid seat selection.", "error")
            return redirect(url_for("home"))

        placeholders = ",".join("?" for _ in seats)

        # Check already confirmed seats
        booked = conn.execute(
            f"""
            SELECT seat_number
            FROM bookings
            WHERE bus_id = ?
            AND travel_date = ?
            AND status = 'CONFIRMED'
            AND seat_number IN ({placeholders})
            """,
            (bus_id, travel_date, *seats)
        ).fetchall()

        if booked:
            conn.rollback()
            flash("One or more selected seats are already booked.", "error")
            return redirect(
                url_for(
                    "select_seats",
                    bus_id=bus_id,
                    travel_date=travel_date
                )
            )

        booking_ref = "BUS" + uuid.uuid4().hex[:10].upper()
        total_fare = bus["fare"] * len(seats)
        user_id = session["user_id"]

        # Create pending reservation
        cursor = conn.execute(
            """
            INSERT INTO reservations
            (
                booking_ref,
                user_id,
                bus_id,
                travel_date,
                total_fare,
                status,
                payment_status
            )
            VALUES (?, ?, ?, ?, ?, 'PENDING', 'PENDING')
            """,
            (
                booking_ref,
                user_id,
                bus_id,
                travel_date,
                total_fare
            )
        )

        reservation_id = cursor.lastrowid

        # Create pending seat records
        for index, seat in enumerate(seats, start=1):

            seat_ref = f"{booking_ref}-{index:02d}"

            conn.execute(
                """
                INSERT INTO bookings
                (
                    booking_ref,
                    user_id,
                    bus_id,
                    travel_date,
                    seat_number,
                    status,
                    reservation_id
                )
                VALUES (?, ?, ?, ?, ?, 'PENDING', ?)
                """,
                (
                    seat_ref,
                    user_id,
                    bus_id,
                    travel_date,
                    seat,
                    reservation_id
                )
            )

        conn.commit()

        # Redirect to demo payment page
        return redirect(
            url_for(
                "demo_payment",
                reservation_id=reservation_id
            )
        )

    except sqlite3.IntegrityError:
        conn.rollback()
        flash("Unable to create reservation. Please try again.", "error")
        return redirect(
            url_for(
                "select_seats",
                bus_id=bus_id,
                travel_date=travel_date
            )
        )

    except Exception as error:
        conn.rollback()
        print("Booking error:", error)
        flash("Something went wrong. Please try again.", "error")
        return redirect(url_for("home"))

    finally:
        conn.close()

# DEMO PAYMENT PAGE
@app.route("/demo-payment/<int:reservation_id>")
def demo_payment(reservation_id):

    if "user_id" not in session:
        flash("Please login to continue payment.", "error")
        return redirect(url_for("login"))

    conn = get_db_connection()

    try:
        reservation = conn.execute(
            """
            SELECT
                reservations.*,
                buses.bus_name,
                buses.source,
                buses.destination,
                buses.departure_time
            FROM reservations
            JOIN buses ON reservations.bus_id = buses.id
            WHERE reservations.id = ?
            AND reservations.user_id = ?
            """,
            (reservation_id, session["user_id"])
        ).fetchone()

    finally:
        conn.close()

    if reservation is None:
        flash("Reservation not found.", "error")
        return redirect(url_for("home"))

    if reservation["payment_status"] == "PAID":
        return redirect(
            url_for("booking_success", reservation_id=reservation_id)
        )

    if reservation["payment_status"] != "PENDING":
        flash("This reservation is no longer available for payment.", "error")
        return redirect(url_for("booking_history"))

    return render_template(
        "demo_payment.html",
        reservation=reservation
    )


# PROCESS DEMO PAYMENT
@app.route(
    "/process-demo-payment/<int:reservation_id>",
    methods=["POST"]
)
def process_demo_payment(reservation_id):

    if "user_id" not in session:
        flash("Please login before payment.", "error")
        return redirect(url_for("login"))

    payment_method = request.form.get("payment_method", "").strip()
    payment_action = request.form.get("payment_action", "").strip()

    if payment_method not in ["UPI", "CARD", "WALLET"]:
        flash("Please select a valid payment method.", "error")
        return redirect(
            url_for("demo_payment", reservation_id=reservation_id)
        )

    if payment_action not in ["SUCCESS", "FAILURE"]:
        flash("Invalid payment action.", "error")
        return redirect(
            url_for("demo_payment", reservation_id=reservation_id)
        )

    conn = get_db_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        reservation = conn.execute(
            """
            SELECT *
            FROM reservations
            WHERE id = ?
            AND user_id = ?
            """,
            (reservation_id, session["user_id"])
        ).fetchone()

        if reservation is None:
            conn.rollback()
            flash("Reservation not found.", "error")
            return redirect(url_for("home"))

        if reservation["payment_status"] != "PENDING":
            conn.rollback()

            if reservation["payment_status"] == "PAID":
                return redirect(
                    url_for(
                        "booking_success",
                        reservation_id=reservation_id
                    )
                )

            flash("This payment has already been processed.", "error")
            return redirect(url_for("booking_history"))

        if payment_action == "FAILURE":

            conn.execute(
                """
                UPDATE reservations
                SET payment_status = 'FAILED',
                    status = 'PAYMENT_FAILED',
                    payment_method = ?
                WHERE id = ?
                """,
                (payment_method, reservation_id)
            )

            conn.execute(
                """
                UPDATE bookings
                SET status = 'CANCELLED'
                WHERE reservation_id = ?
                AND status = 'PENDING'
                """,
                (reservation_id,)
            )

            conn.commit()

            flash("Demo payment failed. No money was deducted.", "error")
            return redirect(url_for("booking_history"))

        # Get pending seats
        pending_seats = conn.execute(
            """
            SELECT seat_number
            FROM bookings
            WHERE reservation_id = ?
            AND status = 'PENDING'
            """,
            (reservation_id,)
        ).fetchall()

        if not pending_seats:
            conn.rollback()
            flash("No pending seats found.", "error")
            return redirect(url_for("booking_history"))

        seats = [row["seat_number"] for row in pending_seats]

        placeholders = ",".join("?" for _ in seats)

        # Check seat availability again before confirmation
        booked = conn.execute(
            f"""
            SELECT seat_number
            FROM bookings
            WHERE bus_id = ?
            AND travel_date = ?
            AND status = 'CONFIRMED'
            AND seat_number IN ({placeholders})
            """,
            (
                reservation["bus_id"],
                reservation["travel_date"],
                *seats
            )
        ).fetchall()

        if booked:
            conn.execute(
                """
                UPDATE reservations
                SET payment_status = 'FAILED',
                    status = 'PAYMENT_FAILED',
                    payment_method = ?
                WHERE id = ?
                """,
                (payment_method, reservation_id)
            )

            conn.execute(
                """
                UPDATE bookings
                SET status = 'CANCELLED'
                WHERE reservation_id = ?
                """,
                (reservation_id,)
            )

            conn.commit()

            flash(
                "Selected seats are no longer available. "
                "Please make a new booking.",
                "error"
            )
            return redirect(url_for("booking_history"))

        # Generate simulated transaction details
        transaction_id = "DEMO" + uuid.uuid4().hex[:12].upper()
        paid_at = datetime.now().isoformat(timespec="seconds")

        # Confirm reservation
        conn.execute(
            """
            UPDATE reservations
            SET status = 'CONFIRMED',
                payment_status = 'PAID',
                payment_method = ?,
                transaction_id = ?,
                paid_at = ?
            WHERE id = ?
            AND payment_status = 'PENDING'
            """,
            (
                payment_method,
                transaction_id,
                paid_at,
                reservation_id
            )
        )

        # Confirm seats
        conn.execute(
            """
            UPDATE bookings
            SET status = 'CONFIRMED'
            WHERE reservation_id = ?
            AND status = 'PENDING'
            """,
            (reservation_id,)
        )

        conn.commit()

        flash(
            "Demo payment successful! No real money was deducted.",
            "success"
        )

        return redirect(
            url_for(
                "booking_success",
                reservation_id=reservation_id
            )
        )

    except sqlite3.IntegrityError:
        conn.rollback()
        flash("Seats are no longer available. Please try again.", "error")
        return redirect(url_for("booking_history"))

    except Exception as error:
        conn.rollback()
        print("Payment error:", error)
        flash("Payment processing failed. Please try again.", "error")
        return redirect(
            url_for("demo_payment", reservation_id=reservation_id)
        )

    finally:
        conn.close()

# BOOKING SUCCESS
@app.route("/booking-success/<int:reservation_id>")
def booking_success(reservation_id):

    if "user_id" not in session:
        flash("Please login to view your booking.", "error")
        return redirect(url_for("login"))

    conn = get_db_connection()

    try:
        reservation = conn.execute("""
            SELECT id, booking_ref, total_fare, status,
            payment_method, transaction_id, paid_at,payment_status
            FROM reservations
            WHERE id = ? AND user_id = ?
        """, (reservation_id, session["user_id"])).fetchone()

    finally:
        conn.close()

    if reservation is None:
        flash("Booking not found.", "error")
        return redirect(url_for("booking_history"))

    return render_template(
        "booking_success.html",
        reservation=reservation
    )

# MY BOOKINGS
@app.route("/my-bookings")
def booking_history():

    if "user_id" not in session:
        flash("Please login to view your bookings.", "error")
        return redirect(url_for("login"))

    conn = get_db_connection()

    try:
        bookings = conn.execute("""
            SELECT
                reservations.id AS reservation_id,
                reservations.booking_ref,
                reservations.travel_date,
                reservations.total_fare,
                reservations.status,
                reservations.created_at,
                reservations.paid_at,
                reservations.payment_method,
                reservations.transaction_id,
                reservations.payment_status,


                buses.bus_name,
                buses.source,
                buses.destination,
                buses.departure_time,
                buses.arrival_time,
                buses.fare,

                GROUP_CONCAT(
                    bookings.seat_number, ', '
                ) AS seat_numbers,

                COUNT(bookings.id) AS total_seats

            FROM reservations

            JOIN buses
                ON reservations.bus_id = buses.id

            LEFT JOIN bookings
                ON reservations.id = bookings.reservation_id
                AND bookings.status = 'CONFIRMED'

            WHERE reservations.user_id = ?

            GROUP BY reservations.id

            ORDER BY reservations.created_at DESC

        """, (session["user_id"],)).fetchall()

    finally:
        conn.close()

    return render_template("history.html", bookings=bookings)

# VIEW TICKET
@app.route("/ticket/<int:reservation_id>")
def view_ticket(reservation_id):

    if "user_id" not in session:
        flash("Please login to view your ticket.", "error")
        return redirect(url_for("login"))

    conn = get_db_connection()

    try:
        ticket = conn.execute("""
            SELECT
                reservations.id AS reservation_id,
                reservations.booking_ref,
                reservations.travel_date,
                reservations.total_fare,
                reservations.status,
                reservations.created_at,
                reservations.paid_at,
                reservations.payment_method,
                reservations.transaction_id,
                reservations.payment_status,

                buses.bus_name,
                buses.source,
                buses.destination,
                buses.departure_time,
                buses.arrival_time,
                buses.fare,

                users.name,
                users.email,

                GROUP_CONCAT(
                    bookings.seat_number, ', '
                ) AS seat_numbers,

                COUNT(bookings.id) AS total_seats

            FROM reservations

            JOIN buses
                ON reservations.bus_id = buses.id

            JOIN users
                ON reservations.user_id = users.id

            LEFT JOIN bookings
                ON reservations.id = bookings.reservation_id
                AND bookings.status = 'CONFIRMED'

            WHERE reservations.id = ?
            AND reservations.user_id = ?

            GROUP BY reservations.id

        """, (reservation_id, session["user_id"])).fetchone()

    finally:
        conn.close()

    if ticket is None:
        flash("Ticket not found.", "error")
        return redirect(url_for("booking_history"))

    return render_template("ticket.html", ticket=ticket)

@app.route("/cancel-booking/<int:reservation_id>", methods=["POST"])
def cancel_booking(reservation_id):

    if "user_id" not in session:
        flash("Please login to cancel your booking.", "error")
        return redirect(url_for("login"))

    conn = get_db_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")

        reservation = conn.execute("""
            SELECT id, status, travel_date
            FROM reservations
            WHERE id = ? AND user_id = ?
        """, (reservation_id, session["user_id"])).fetchone()

        if not reservation:
            conn.rollback()
            flash("Booking not found.", "error")
            return redirect(url_for("booking_history"))

        if reservation["status"] != "CONFIRMED":
            conn.rollback()
            flash("Only confirmed bookings can be cancelled.", "error")
            return redirect(url_for("booking_history"))

        if reservation["travel_date"] < date.today().isoformat():
            conn.rollback()
            flash("Past journeys cannot be cancelled.", "error")
            return redirect(url_for("booking_history"))

        # Cancel the reservation
        conn.execute("""
            UPDATE reservations
            SET status = 'CANCELLED'
            WHERE id = ? AND user_id = ?
        """, (reservation_id, session["user_id"]))

        # Release all confirmed seats
        conn.execute("""
            UPDATE bookings
            SET status = 'CANCELLED'
            WHERE reservation_id = ?
              AND status = 'CONFIRMED'
        """, (reservation_id,))

        conn.commit()

        flash(
            "Booking cancelled successfully. Your seats are now available. "
            "Demo payment is not refunded.",
            "success"
        )

    except sqlite3.Error:
        conn.rollback()
        flash("Unable to cancel booking. Please try again.", "error")

    finally:
        conn.close()

    return redirect(url_for("booking_history"))

if __name__ == "__main__":
    app.run(debug=True)
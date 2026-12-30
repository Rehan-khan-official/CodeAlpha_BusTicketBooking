BusGo – Cloud-Based Bus Ticket Booking System

A web-based bus ticket booking application built using Python Flask and SQLite, deployed on AWS EC2.

Project Overview

BusGo allows users to register, log in, search available bus routes, select seats, complete simulated payments, and manage their bookings through a simple web interface.

This project was developed as part of the CodeAlpha Cloud Computing Internship.

Key Features

- User registration and secure password hashing
- User authentication and session management
- Bus search by source and destination
- Travel-date-based seat selection
- Seat availability checking
- Double-booking prevention
- Demo payment simulation (UPI, Card and Wallet)
- Booking history and digital tickets
- Booking cancellation
- Printable ticket receipt

Technology Stack

Component| Technology
Backend| Python, Flask
Database| SQLite
Frontend| HTML, CSS, JavaScript
Authentication| Werkzeug Password Hashing
Application Server| Gunicorn
Web Server| Nginx
Cloud Platform| AWS EC2
Operating System| Ubuntu Server 24.04 LTS
Version Control| Git and GitHub

AWS Deployment Architecture

Browser → AWS EC2 → Nginx → Gunicorn → Flask Application → SQLite

The application was deployed on an Ubuntu EC2 instance. Nginx acts as a reverse proxy and Gunicorn runs the Flask application as a background system service.

Booking and Payment Safety

- Passwords are stored as secure hashes.
- Confirmed seat uniqueness is enforced using a SQLite partial unique index.
- Booking confirmation checks seat availability before completing a simulated payment.
- Demo payments do not process real money.

Installation – Local Setup

1. Clone the repository:

git clone YOUR_GITHUB_REPOSITORY_URL
cd CodeAlpha_BusTicketBooking

2. Create and activate a virtual environment:

python -m venv venv

Windows:

venv\Scripts\activate

3. Install dependencies:

pip install -r requirements.txt

4. Run the application:

python app.py

5. Open "http://127.0.0.1:5000" in your browser.

Important Notes

- This is an internship demonstration project.
- Payments are simulated; no real transactions are processed.
- SQLite is used for the demonstration deployment. It is not configured for horizontal scaling.
- The AWS EC2 instance used for the demonstration has been terminated after testing to avoid ongoing compute charges.

Project Status

Application development and AWS EC2 deployment completed.

Developed By

Rehan Shakil Khan

Cloud Computing | Python | Flask | AWS | Networking | Cybersecurity

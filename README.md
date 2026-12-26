# BusGo – CodeAlpha Project 3

Cloud-Based Online Bus Ticket Booking System. This version runs locally with Flask and SQLite; cloud deployment is a later phase.

## Requirements
- Python 3.10+
- VS Code (recommended)

## Setup (Windows PowerShell)
```powershell
cd CodeAlpha_BusTicketBooking
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```
If PowerShell blocks activation, use Command Prompt:
```bat
venv\Scripts\activate
```
Open http://127.0.0.1:5000

## Demo admin login
- Email: admin@busgo.com
- Password: Admin@123

Change the demo password and Flask secret key before deployment. The database is created automatically in `database/busgo.db` and sample buses are seeded on first run.

## Main features
Registration/login, route/date search, seat selection, server-side fare calculation, unique tickets, booking history, cancellation, and an admin dashboard for adding buses and enabling/disabling them.

## Important scope notes
This is an educational project starter. It does not process real payments, issue refunds, send emails/SMS, or yet use AWS. The seat inventory and booking transaction are protected against duplicate seat allocation in the local SQLite database. Before public deployment, add CSRF protection, stronger secret management, rate limiting, production server configuration, and a proper payment/refund integration.

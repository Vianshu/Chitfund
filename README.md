# ChitFund Finance Backend

## Overview

A backend system for managing the full lifecycle of traditional chit funds — from fund creation and member enrollment through bidding rounds, payment tracking, and analytics. Built with Django and Django REST Framework.

The system replaces manual ledgers with an automated service. Celery handles background jobs like closing expired bidding rounds, applying late fees, and debarring non-compliant members. Financial calculations (dividends, net installments, late fees) are handled deterministically through a shared utility layer.

## Tech Stack

| Technology | Version | Purpose |
| ---------- | ------- | ------- |
| Django | 5.0.4 | Web framework & ORM |
| DRF | 3.15.1 | REST API layer |
| SimpleJWT | 5.3.1 | Token-based authentication |
| Celery | 5.3.6 | Background task queue & scheduling |
| Redis | 5.0.4 | Message broker for Celery |
| PostgreSQL | 16+ | Production database (via `psycopg2-binary`) |
| SQLite | 3 | Dev database (zero-config) |
| drf-spectacular | 0.27.2 | OpenAPI 3 / Swagger schema generation |
| whitenoise | 6.6.0 | Static file serving in production |

## Project Structure

```
chitfund_backend/
├── config/
│   ├── settings/
│   │   ├── base.py
│   │   ├── development.py
│   │   └── production.py
│   ├── celery.py
│   ├── urls.py
│   └── wsgi.py
├── apps/
│   ├── accounts/     # Users, JWT auth, manager applications, RBAC
│   ├── chitfunds/    # Fund CRUD, memberships, lifecycle transitions
│   ├── rounds/       # Round progression, bidding engine, close logic
│   ├── payments/     # Installments, winner payouts, payment ledger
│   ├── analytics/    # Fund dashboards, member summaries, admin overview
│   └── core/         # Shared utils, custom exceptions, response helpers
├── tests/
│   └── test_suite.py # 79 unit/integration tests (Django TestCase)
├── smoke_test.py     # 60 HTTP-level smoke tests (requests-based)
├── manage.py
├── requirements.txt
├── .env.example
└── README.md
```

## Setup

1. Clone the repo and `cd` into `chitfund_backend/`
2. Create a virtual environment:
   ```
   python -m venv venv
   # Linux/Mac: source venv/bin/activate
   # Windows:   .\venv\Scripts\activate
   ```
3. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
4. Set up environment variables:
   ```
   cp .env.example .env
   ```
5. Run migrations:
   ```
   python manage.py migrate
   ```
6. Seed demo data (users, funds, memberships):
   ```
   python manage.py seed_demo_data
   ```
7. Start the dev server:
   ```
   python manage.py runserver
   ```
8. *(Optional)* Start the Celery worker (needs Redis running):
   ```
   celery -A config worker -l info
   ```
9. *(Optional)* Start Celery beat for scheduled background tasks:
   ```
   celery -A config beat -l info
   ```
10. Swagger UI is available at: `http://localhost:8000/api/docs/`

## Running Tests

**Unit / Integration tests** (79 tests, uses in-memory SQLite — no server needed):
```
python manage.py test tests -v 2
```

**Smoke tests** (60 tests, needs a running server with seeded data):
```
python manage.py runserver &
python smoke_test.py
```

## Demo Credentials

| Role | Email | Password |
| :--- | :--- | :--- |
| Super Admin | `admin@chitfund.com` | `Admin@1234` |
| Manager 1 | `manager1@chitfund.com` | `Manager@1234` |
| Manager 2 | `manager2@chitfund.com` | `Manager@1234` |
| Manager 3 | `manager3@chitfund.com` | `Manager@1234` |
| Member 1–9 | `member{1-9}@chitfund.com` | `Member@1234` |

Members 1–3 belong to Demo Fund 1, Members 4–6 to Demo Fund 2, Members 7–9 to Demo Fund 3.

## Role Permissions

| Action | Member | Approved Manager | Super Admin |
| :--- | :---: | :---: | :---: |
| View funds | Own | Own | All |
| Join fund | Yes | — | — |
| Create fund | No | Yes | Yes |
| Manage fund (publish/start) | No | Own funds | All |
| Cancel fund | No | No | Yes |
| Activate rounds / open bidding | No | Own funds | All |
| Place bids | Yes | — | — |
| Mark payments paid | No | Own funds | All |
| Manage users | No | No | Yes |

## API Endpoints

All endpoints are prefixed with `/api/v1/`. Auth routes are under `/api/v1/auth/auth/` (accounts module mounts its own `auth/` sub-path).

### Authentication

| Method | Endpoint | Auth | Description |
| :--- | :--- | :---: | :--- |
| `POST` | `/api/v1/auth/auth/register/` | No | Register a new user |
| `POST` | `/api/v1/auth/auth/login/` | No | Get JWT access + refresh tokens |
| `POST` | `/api/v1/auth/auth/refresh/` | No | Refresh an access token |
| `POST` | `/api/v1/auth/auth/logout/` | Yes | Blacklist the current session |
| `GET/PUT` | `/api/v1/auth/auth/me/` | Yes | View or update own profile |

### User Management (Super Admin)

| Method | Endpoint | Auth | Description |
| :--- | :--- | :---: | :--- |
| `GET` | `/api/v1/auth/users/` | SuperAdmin | List all users |
| `GET/PATCH` | `/api/v1/auth/users/<id>/` | SuperAdmin | View or update a user |
| `POST` | `/api/v1/auth/users/<id>/deactivate/` | SuperAdmin | Deactivate a user account |
| `POST` | `/api/v1/auth/users/<id>/debar/` | SuperAdmin | Debar a user (block all access) |

### Manager Applications

| Method | Endpoint | Auth | Description |
| :--- | :--- | :---: | :--- |
| `POST` | `/api/v1/auth/applications/manager/create/` | Member | Apply to become a manager |
| `GET` | `/api/v1/auth/applications/manager/my/` | Member | View own applications |
| `GET` | `/api/v1/auth/applications/manager/` | SuperAdmin | List all applications |
| `GET` | `/api/v1/auth/applications/manager/<id>/` | SuperAdmin | View application detail |
| `POST` | `/api/v1/auth/applications/manager/<id>/approve/` | SuperAdmin | Approve application |
| `POST` | `/api/v1/auth/applications/manager/<id>/reject/` | SuperAdmin | Reject application |

### Chit Funds

| Method | Endpoint | Auth | Description |
| :--- | :--- | :---: | :--- |
| `GET` | `/api/v1/chitfunds/` | Yes | List funds (filterable by status) |
| `POST` | `/api/v1/chitfunds/create/` | Manager | Create a new draft fund |
| `GET` | `/api/v1/chitfunds/<id>/` | Yes | Fund details with member list |
| `POST` | `/api/v1/chitfunds/<id>/publish/` | Manager | Move fund from draft → open |
| `POST` | `/api/v1/chitfunds/<id>/join/` | Member | Join an open fund |
| `POST` | `/api/v1/chitfunds/<id>/start/` | Manager | Start the fund (creates Round 1) |
| `POST` | `/api/v1/chitfunds/<id>/cancel/` | SuperAdmin | Cancel a fund |
| `DELETE` | `/api/v1/chitfunds/<id>/members/<uid>/` | Manager | Remove a member (draft/open only) |

### Rounds

| Method | Endpoint | Auth | Description |
| :--- | :--- | :---: | :--- |
| `GET` | `/api/v1/rounds/` | Yes | List rounds (filterable by fund, status) |
| `GET` | `/api/v1/rounds/<id>/` | Yes | Round detail with bids |
| `POST` | `/api/v1/rounds/<id>/activate/` | Manager | Activate a pending round |
| `POST` | `/api/v1/rounds/<id>/open-bidding/` | Manager | Open bidding (starts the timer) |
| `POST` | `/api/v1/rounds/<id>/bid/` | Member | Place a bid |
| `POST` | `/api/v1/rounds/<id>/close-bidding/` | Manager | Manually close bidding |

### Payments

| Method | Endpoint | Auth | Description |
| :--- | :--- | :---: | :--- |
| `GET` | `/api/v1/payments/` | Yes | List payments (filterable) |
| `GET` | `/api/v1/payments/<id>/` | Yes | Payment detail |
| `PATCH` | `/api/v1/payments/<id>/mark-paid/` | Manager | Mark a payment as paid |

### Analytics

| Method | Endpoint | Auth | Description |
| :--- | :--- | :---: | :--- |
| `GET` | `/api/v1/analytics/funds/<id>/dashboard/` | Yes | Fund-level stats (payments, rounds) |
| `GET` | `/api/v1/analytics/funds/<id>/members/<uid>/summary/` | Yes | Member payment summary for a fund |
| `GET` | `/api/v1/analytics/funds/<id>/trends/monthly/` | Yes | Monthly collection trends |
| `GET` | `/api/v1/analytics/admin/overview/` | SuperAdmin | System-wide stats |

### Schema & Docs

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/schema/` | OpenAPI 3.0 JSON schema |
| `GET` | `/api/docs/` | Swagger UI |
| `GET` | `/api/docs/redoc/` | ReDoc UI |

## Business Logic

1. **Fund lifecycle:** `draft` → `open` (accepting members) → `active` (rounds in progress) → `completed` or `cancelled`.
2. **Round lifecycle:** `pending` → `active` → `bidding` (timer starts, default 60 min) → `completed` (winner determined, payments created).
3. **Bidding:** Lowest bid wins. If no bids are placed, a lucky draw picks a random eligible member as the winner.
4. **Dividend:** `(chit_value - winning_bid) / number_of_members` — split equally among all members.
5. **Net installment:** `monthly_installment - dividend` — what each non-winner member pays.
6. **Late fees:** A flat 2% penalty is applied to overdue payments via a daily Celery task.
7. **Debarment:** Members with 3+ overdue payments are automatically debarred and blocked from all API access.

## Assumptions & Design Decisions

| Decision | Rationale |
| :--- | :--- |
| SQLite in dev, Postgres in prod | No setup needed locally; Postgres handles concurrency in production. |
| Celery beat checks bids every 60s | Avoids WebSocket complexity. The timer is soft — bids close when the next cron picks them up. |
| Soft-delete for memberships | Preserves FK integrity for payment and round history. `is_active=False` instead of row deletion. |
| Manager commission is a separate field | Kept independent from dividend calculations to avoid coupling. |
| Lucky draw fallback | Prevents the system from stalling if nobody bids in a round. |
| `select_for_update()` in close_bidding | Prevents race conditions between the Celery timer and manual close requests. |
| `CELERY_TASK_ALWAYS_EAGER` in dev | Tasks run synchronously during development/testing — no Redis needed locally. |
| `seed_demo_data` is idempotent | Uses `get_or_create` throughout, safe to run multiple times. |

## Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `SECRET_KEY` | *(required)* | Django secret key |
| `DEBUG` | `True` | Debug mode |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Allowed hostnames |
| `DJANGO_SETTINGS_MODULE` | `config.settings.development` | Settings module to use |
| `DATABASE_URL` | — | PostgreSQL connection URL (production) |
| `DB_NAME` / `DB_USER` / `DB_PASSWORD` / `DB_HOST` / `DB_PORT` | `chitfund_db` / `postgres` / — / `localhost` / `5432` | Individual DB connection params |
| `REDIS_URL` | `redis://localhost:6379/0` | Celery broker URL |
| `JWT_ACCESS_HOURS` | `24` | Access token lifetime |
| `JWT_REFRESH_DAYS` | `7` | Refresh token lifetime |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:3000` | Allowed frontend origins |
| `BID_WINDOW_MINUTES` | `60` | How long bidding stays open |
| `PAYMENT_DUE_DAYS` | `7` | Grace period before a payment is overdue |
| `LATE_FEE_PERCENT` | `2.00` | Daily late fee percentage |
| `DEBARMENT_OVERDUE_COUNT` | `3` | Overdue payments before auto-debarment |

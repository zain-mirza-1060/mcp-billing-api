# MCP Subscription Backend

> FastAPI subscription and usage-billing backend for MCP servers, built on Lago and JWT auth.

![Python](https://img.shields.io/badge/Python-3.10-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.116-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-4169E1?logo=postgresql&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00?logo=sqlalchemy&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)
![JWT](https://img.shields.io/badge/Auth-JWT-000000?logo=jsonwebtokens&logoColor=white)
![SendGrid](https://img.shields.io/badge/SendGrid-Email-1A82E2?logo=sendgrid&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![CircleCI](https://img.shields.io/badge/CircleCI-CI-343434?logo=circleci&logoColor=white)

## Overview

MCP Subscription Backend is a FastAPI service that manages users, plans, subscriptions, token balances and usage events for MCP (Model Context Protocol) servers. It synchronizes customers, subscriptions and usage events with the Lago billing API, issues JWT access and refresh tokens, and exposes a JWKS endpoint so ChatGPT MCP clients can verify signed tokens.

Beyond core billing, the service sends verification and invoice emails through SendGrid, offers dedicated endpoints for MCP servers to validate users and report usage, and manages its PostgreSQL schema with an ordered migration runner that also seeds plans. It ships with a Dockerfile, Docker Compose setup and a CircleCI pipeline.

## Features

- **Authentication.** Signup, signin and refresh endpoints with bcrypt password hashing and JWT access/refresh tokens, enforced by a global JWT middleware.
- **JWKS for MCP clients.** Publishes `/.well-known/jwks.json` so external MCP clients (such as ChatGPT) can verify tokens; see `RS256_MIGRATION.md` for the signing details.
- **Email verification.** Generate, send, verify, check status of and resend user verification tokens.
- **Subscription lifecycle.** Start, upgrade, cancel and list subscriptions against plans, synced with Lago.
- **Usage tracking.** Usage summary, time-series and plan-limit endpoints backed by usage events and per-user token balances.
- **MCP server billing API.** Endpoints for MCP servers to validate users and track usage, accessed with an API key.
- **Invoices and admin reporting.** Invoice generation and email delivery, plus admin endpoints for invoice listing and statistics.
- **Reusable email module.** A SendGrid client, configuration and manager in `email_service/`.
- **Migrations and seeding.** Ordered migration scripts run at container start, including plan and Lago seeding.
- **Deployment tooling.** Dockerfile, Compose with Postgres healthchecks, and a CircleCI pipeline.

## Architecture

The app is a layered monolith: FastAPI routers handle HTTP concerns behind a global JWT middleware, a service layer holds the business logic, and SQLAlchemy models persist state in PostgreSQL. Lago and SendGrid are external integrations called from the service layer.

```mermaid
flowchart LR
    subgraph sg1["Client"]
        n_client["Web client / MCP server"]
    end
    subgraph sg2["Backend"]
        n_api["FastAPI app with JWT middleware"]
        n_services["Service layer"]
        n_migrations["Migration manager"]
    end
    subgraph sg3["Data"]
        n_db[("PostgreSQL")]
    end
    subgraph sg5["External services"]
        n_lago{{"Lago billing API"}}
        n_sendgrid{{"SendGrid"}}
    end
    n_client -->|HTTPS requests with Bearer JWT| n_api
    n_api -->|Calls business logic| n_services
    n_services -->|SQLAlchemy queries| n_db
    n_services -->|Customers, subscriptions, usage | n_lago
    n_services -->|Verification and invoice emails| n_sendgrid
    n_migrations -->|Create and seed schema on startu| n_db
```

### How it works

1. A client or MCP server sends an HTTPS request with a Bearer JWT.
2. The JWT middleware validates the token, then the request is routed to the relevant router (users, plans, subscriptions, usage, billing, admin, verification).
3. The router delegates to a service, which reads and writes PostgreSQL via SQLAlchemy.
4. Services call Lago for customers, subscriptions and usage events, and SendGrid for verification and invoice emails.
5. On container start, the migration manager creates and seeds the schema before Uvicorn launches on port 8000.

## Tech Stack

| Layer | Technology |
| --- | --- |
| Language | Python 3.10 |
| Framework / Server | FastAPI, Uvicorn |
| ORM / Validation | SQLAlchemy 2.0, Pydantic v2 |
| Database | PostgreSQL 15 |
| Auth | PyJWT / python-jose, bcrypt / passlib |
| Billing | Lago |
| Email | SendGrid |
| Infrastructure | Docker Compose |
| CI | CircleCI |
| Tooling | pytest, black, isort, flake8 |

## Project Structure

```
.
├── app/
│   ├── main.py            # App entry point, router registration
│   ├── routes/            # users, plans, subscriptions, usage, billing, admin, verification, oauth
│   ├── services/          # subscription, usage, invoice, MCP billing/validation, verification
│   ├── models/            # user, plan, subscription, token_balance, usage_event, invoice, billing_event
│   ├── schemas/           # Pydantic schemas
│   ├── middleware/        # jwt_auth.py
│   ├── database/          # engine and session
│   └── utils/             # auth helpers
├── email_service/         # SendGrid client, config, manager
├── environments/          # Configuration
├── migrations/            # Ordered migrations and migration_manager.py
├── .circleci/config.yml
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

## Getting Started

### Prerequisites

- Docker and Docker Compose
- A Lago instance and API key
- A SendGrid API key (for emails)
- Access to the private CuddlyNest utils package listed in `requirements.txt`, or remove that dependency

### Installation

```bash
git clone https://github.com/zain-mirza-1060/mcp-billing-api.git
cd mcp-billing-api
cp .env.example .env
```

Also set `DB_NAME`, `DB_HOST` and `DB_PORT` in `.env`, as used by `docker-compose.yml`.

### Environment Variables

| Variable | Description | Required |
| --- | --- | --- |
| `ENV` | Environment name | Yes |
| `DB_USER` | Postgres user | Yes |
| `DB_PASSWORD` | Postgres password | Yes |
| `DATABASE_PASSWORD` | Database password variant read by config | No |
| `LAGO_API_URL` | Lago API URL | Yes |
| `LAGO_API_KEY` | Lago API key | Yes |
| `MCP_SERVER_API_KEY` | API key for MCP server calls | Yes |
| `SECRET_KEY` | JWT access token secret | Yes |
| `REFRESH_SECRET_KEY` | JWT refresh token secret | Yes |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access token lifetime | No |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh token lifetime | No |
| `SENDGRID_API_KEY` | SendGrid API key | Yes |
| `SENDER_EMAIL` | From address | Yes |
| `SENDER_NAME` | From name | No |
| `MONITORING_EMAIL` | Monitoring recipient | No |
| `VERIFICATION_BASE_URL` | Base URL for verification links | Yes |
| `OAUTH_ISSUER` | JWT issuer for JWKS | No |
| `OAUTH_AUDIENCE` | JWT audience | No |
| `TEMPLATE_ID_USER_VERIFICATION` | SendGrid verification template ID | No |
| `TEMPLATE_ID_INVOICE` | SendGrid invoice template ID | No |

### Running locally

```bash
docker-compose up --build -d
curl http://localhost:8000/health
```

The container runs `python3 migrations/migration_manager.py` before starting Uvicorn on port 8000. FastAPI's interactive docs are available at `/docs`.

### Running tests

```bash
pytest
```

### Building / Deployment

```bash
docker-compose build
```

A CircleCI pipeline is defined in `.circleci/config.yml`.

## Usage

Sign up and sign in:

```bash
curl -X POST http://localhost:8000/users/signup \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "password123"}'

curl -X POST http://localhost:8000/users/signin \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "password123"}'
```

Use the returned access token on protected routes:

```bash
curl http://localhost:8000/billing/subscriptions \
  -H "Authorization: Bearer <access-token>"
```

Key routes:

| Area | Routes |
| --- | --- |
| Users | `POST /users/signup`, `POST /users/signin`, `POST /users/refresh` |
| Verification | `POST /verification/verify`, `GET /verification/status/{user_id}`, `POST /verification/resend/{user_id}` |
| Plans | `GET /plans` |
| Subscriptions | `GET /billing/subscriptions`, `POST /billing/subscriptions/start`, `POST /billing/subscriptions/upgrade`, `DELETE /billing/subscriptions/cancel` |
| Usage | `GET /usage/summary`, `GET /usage/timeseries`, `GET /usage/limits` |
| MCP server billing | `POST /billing/validate-user`, `POST /billing/track-usage`, `GET /billing/usage-events` |
| Admin | `GET /admin/billing/invoices`, `GET /admin/billing/invoices/stats` |
| JWKS | `GET /.well-known/jwks.json` |

## License

Released under the MIT License, see [LICENSE](LICENSE).

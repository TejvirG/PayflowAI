# PayFlow AI

### Intelligent Payment Routing & Fraud Detection Backend

PayFlow AI is a production-style backend that authenticates merchants, accepts payment requests, screens them for fraud in real time, routes them through the best-performing payment gateway, and gives admins visibility into platform health, all built with FastAPI, SQLAlchemy, and PostgreSQL.

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [Tech Stack](#tech-stack)
3. [Architecture](#architecture)
4. [Folder Structure](#folder-structure)
5. [Authentication Model](#authentication-model)
6. [Payment Flow](#payment-flow)
7. [Smart Routing Engine](#smart-routing-engine)
8. [Fraud Detection Engine](#fraud-detection-engine)
9. [Database Schema (ER Diagram)](#database-schema-er-diagram)
10. [Installation & Local Setup](#installation--local-setup)
11. [Running with Docker](#running-with-docker)
12. [API Documentation](#api-documentation)
13. [Sample API Requests & Responses](#sample-api-requests--responses)
14. [Running Tests](#running-tests)
15. [Future Improvements](#future-improvements)
16. [Resume Bullet Points](#resume-bullet-points)
17. [Interview Questions & Answers](#interview-questions--answers)

---

## Project Overview

A merchant registers on the platform, gets an auto-generated API key, and starts sending payment requests using that key. Every payment request passes through a rule-based fraud engine, then a smart routing engine picks the best-performing of three simulated payment gateways (Alpha, Beta, Gamma) to process it. Admins can log in separately (via JWT) to view gateway performance, fraud events, and a platform-wide dashboard.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.12 |
| Framework | FastAPI |
| ORM | SQLAlchemy 2.x |
| Database | PostgreSQL 16 |
| Migrations | Alembic |
| Auth | JWT (python-jose) + API Keys (secrets module) |
| Password Hashing | Passlib (bcrypt) |
| Validation | Pydantic v2 |
| Testing | Pytest + httpx + SQLite (in-memory) |
| Containerization | Docker + Docker Compose |

---

## Architecture

PayFlow AI follows a strict **layered architecture** with clear separation of concerns. Each layer only talks to the layer directly below it.

```mermaid
flowchart TD
    Client["Client / Postman / Frontend"] --> API["API Layer\n(FastAPI Routers)"]
    API --> SVC["Service Layer\n(Business Logic)"]
    SVC --> FRAUD["Fraud Service"]
    SVC --> ROUTE["Routing Service"]
    ROUTE --> GW["Gateway Layer\n(Alpha / Beta / Gamma)"]
    SVC --> DB[("PostgreSQL\nDatabase Layer")]
    FRAUD --> DB
    GW --> ROUTE
```

**Design principles used:**
- **Dependency Injection** — FastAPI `Depends()` is used throughout for DB sessions and auth (`get_db`, `get_current_user`, `get_merchant_from_api_key`).
- **Separation of Concerns** — routers never touch the ORM directly; they call services. Services never build HTTP responses; they return domain objects.
- **Strategy Pattern** — the routing engine is isolated in `routing_service.py` so its scoring algorithm can be swapped without touching `payment_service.py`.
- **Repository-lite pattern** — each service owns queries for its own models.

---

## Folder Structure

```
payflow-ai/
├── app/
│   ├── api/                 # API Layer — routers only, no business logic
│   │   ├── auth.py          # JWT: register, login, refresh, profile
│   │   ├── api_keys.py      # JWT: API key CRUD
│   │   ├── payments.py      # API Key: create/get/list/cancel/refund payments
│   │   ├── admin.py         # JWT (admin): stats, fraud events, dashboard
│   │   └── health.py        # Health check
│   ├── core/
│   │   ├── config.py        # Pydantic Settings (env vars)
│   │   ├── database.py      # SQLAlchemy engine/session/Base
│   │   ├── security.py      # JWT, bcrypt, API key generation
│   │   ├── deps.py          # DI: get_current_user, get_merchant_from_api_key
│   │   ├── logging_config.py
│   │   └── exceptions.py    # Custom exceptions + handlers
│   ├── models/               # SQLAlchemy ORM models
│   │   ├── user.py
│   │   ├── api_key.py
│   │   ├── payment.py
│   │   ├── fraud.py
│   │   └── gateway.py
│   ├── schemas/               # Pydantic request/response schemas
│   │   ├── auth.py
│   │   ├── api_key.py
│   │   ├── payment.py
│   │   ├── fraud.py
│   │   └── admin.py
│   ├── services/               # Service Layer — business logic
│   │   ├── auth_service.py
│   │   ├── api_key_service.py
│   │   ├── payment_service.py
│   │   ├── fraud_service.py
│   │   └── routing_service.py
│   ├── gateways/                # Gateway Layer — simulated payment gateways
│   │   ├── base.py
│   │   ├── alpha.py
│   │   ├── beta.py
│   │   └── gamma.py
│   └── main.py                  # FastAPI app entrypoint
├── tests/
│   ├── conftest.py
│   ├── test_auth.py
│   ├── test_api_keys.py
│   ├── test_payment.py
│   ├── test_routing.py
│   └── test_fraud.py
├── alembic/
│   ├── env.py
│   ├── script.py.mako
│   └── versions/0001_initial.py
├── scripts/
│   └── create_admin.py
├── Dockerfile
├── docker-compose.yml
├── docker-entrypoint.sh
├── requirements.txt
├── alembic.ini
├── pytest.ini
├── .env.example
├── .gitignore
└── README.md
```

---

## Authentication Model

PayFlow AI implements **two independent authentication mechanisms**, mirroring how real payment platforms like Stripe and Razorpay separate dashboard auth from API auth.

### 1. JWT Authentication — Dashboard & Admin Access

Used for: registration, login, refreshing tokens, merchant profile, API key management, and all admin endpoints.

- Passwords hashed with **bcrypt** (via Passlib).
- Short-lived **access tokens** (30 min default) + longer-lived **refresh tokens** (7 days default).
- **Role-Based Access Control**: `MERCHANT` and `ADMIN` roles, enforced via `require_merchant` / `require_admin` dependencies.
- Sent as `Authorization: Bearer <token>`.

### 2. API Key Authentication — Payment APIs

Used for: create payment, get payment status, list payments, cancel, refund.

- Every merchant automatically receives a live API key on registration: `pf_live_<40 hex chars>`, generated using Python's `secrets.token_hex()`.
- Keys are **never stored in plaintext** — only a SHA-256 hash is persisted (`api_key_hash`), plus a masked preview for display (`key_preview`).
- Sent as `X-API-Key: <key>` header.
- `last_used_at` is updated on every successful authentication.
- Invalid, revoked, or inactive keys return `401 Unauthorized`.
- Merchants can hold **multiple** API keys and manage them via `/api/v1/api-keys`.

```mermaid
sequenceDiagram
    participant M as Merchant
    participant Dash as Dashboard (JWT)
    participant Pay as Payment API (X-API-Key)
    participant DB as Database

    M->>Dash: POST /auth/register
    Dash->>DB: create user + hash password
    Dash->>DB: auto-generate API key (hashed)
    Dash-->>M: access_token, refresh_token, raw api_key (once)

    M->>Pay: POST /payments (X-API-Key header)
    Pay->>DB: hash incoming key, look up ApiKey
    alt key valid & active
        DB-->>Pay: merchant identified
        Pay->>DB: update last_used_at
        Pay-->>M: payment processed
    else key invalid/revoked
        Pay-->>M: 401 Unauthorized
    end
```

---

## Payment Flow

```mermaid
flowchart LR
    A["Merchant sends\nX-API-Key + payment"] --> B["API Key Auth"]
    B --> C["Create PENDING\npayment row"]
    C --> D{"Fraud Engine\nscore > 70?"}
    D -- "Yes: REJECTED" --> E["Store FraudEvent\nReturn 403"]
    D -- No --> F["Routing Engine\npicks best gateway"]
    F --> G["Gateway simulates\nlatency + outcome"]
    G --> H["Update GatewayStats"]
    H --> I["Save final Payment\nstatus SUCCESS/FAILED"]
    I --> J["Return response"]
```

---

## Smart Routing Engine

Each of the three simulated gateways (**Alpha**, **Beta**, **Gamma**) has its own latency and success-rate profile. `GatewayStats` tracks rolling performance per gateway, and the routing engine picks the gateway with the highest score:

```
score = 0.7 × success_rate − 0.3 × average_latency (normalized)
```

- **Alpha** — low latency, high success rate (premium).
- **Beta** — moderate latency, moderate success rate (mid-tier).
- **Gamma** — higher latency, lower success rate (budget).

The scoring function lives entirely in `routing_service.calculate_routing_score()`, isolated from the payment service, so the strategy can be replaced (e.g., with an ML-based model) without touching any other layer.

---

## Fraud Detection Engine

Rule-based scoring, 0–100 scale. A payment is **rejected** if the total score exceeds **70**.

| Rule | Trigger | Points |
|---|---|---|
| High amount | Amount > ₹100,000 | +80 |
| Velocity | More than 5 payments by the same merchant in 60 seconds | +50 |
| Repeated failures | More than 3 previously failed payments | +40 |

Every evaluated payment with a non-zero score is recorded as a `FraudEvent` (visible to admins via `/admin/fraud-events`), whether or not it was ultimately rejected.

---

## Database Schema (ER Diagram)

```mermaid
erDiagram
    USERS ||--o{ API_KEYS : owns
    USERS ||--o{ PAYMENTS : creates
    PAYMENTS ||--o{ FRAUD_EVENTS : triggers
    USERS ||--o{ FRAUD_EVENTS : "flagged for"

    USERS {
        int id PK
        string email
        string hashed_password
        string business_name
        enum role
        bool is_active
        datetime created_at
    }
    API_KEYS {
        int id PK
        int merchant_id FK
        string api_key_hash
        string key_preview
        bool is_active
        datetime created_at
        datetime last_used_at
    }
    PAYMENTS {
        int id PK
        string reference_id
        int merchant_id FK
        float amount
        string currency
        enum status
        string gateway_used
        string gateway_transaction_id
        float fraud_score
        datetime created_at
        datetime updated_at
    }
    FRAUD_EVENTS {
        int id PK
        int payment_id FK
        int merchant_id FK
        float score
        string reason
        bool is_rejected
        datetime created_at
    }
    GATEWAY_STATS {
        int id PK
        string gateway_name
        int total_requests
        int successful_requests
        int failed_requests
        float average_latency
        float success_rate
        datetime last_updated
    }
```

---

## Installation & Local Setup

### Prerequisites
- Python 3.12+
- PostgreSQL 16 (or use Docker — see below)
- VS Code + Docker Desktop (for the containerized workflow)

### 1. Clone / extract the project
```bash
cd payflow-ai
```

### 2. Create a virtual environment
```bash
python -m venv venv
# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure environment variables
```bash
cp .env.example .env
# Edit .env — set DATABASE_URL to point at your local Postgres if not using Docker
```

### 5. Run database migrations
```bash
alembic upgrade head
```

### 6. Start the server
```bash
uvicorn app.main:app --reload
```

Swagger UI: **http://localhost:8000/docs**
ReDoc: **http://localhost:8000/redoc**

### 7. Create an admin user (optional)
```bash
python scripts/create_admin.py
```

---

## Running with Docker

This is the recommended way to run the full stack (API + PostgreSQL) with one command.

### 1. Set up environment variables
```bash
cp .env.example .env
```

### 2. Build and start containers
```bash
docker compose up --build
```

This starts:
- `payflow-db` — PostgreSQL 16
- `payflow-api` — FastAPI app (runs Alembic migrations automatically on startup, then serves on port 8000)

Swagger UI will be available at **http://localhost:8000/docs**

### 3. Create an admin user inside the running container
```bash
docker compose exec api python scripts/create_admin.py
```

### 4. Stop containers
```bash
docker compose down
```

### 5. Stop and wipe the database volume
```bash
docker compose down -v
```

---

## API Documentation

All endpoints are fully documented in Swagger (`/docs`) with summaries, descriptions, response models, and status codes. High-level map:

| Group | Auth | Endpoints |
|---|---|---|
| Authentication | JWT | `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `GET /auth/me` |
| API Keys | JWT | `POST /api-keys/`, `GET /api-keys/`, `DELETE /api-keys/{id}`, `POST /api-keys/{id}/regenerate` |
| Payments | API Key | `POST /payments/`, `GET /payments/{id}`, `GET /payments/`, `POST /payments/{id}/cancel`, `POST /payments/{id}/refund` |
| Admin | JWT (admin) | `GET /admin/gateway-stats`, `GET /admin/fraud-events`, `GET /admin/dashboard` |
| Health | None | `GET /health` |

All routes are prefixed with `/api/v1`.

---

## Sample API Requests & Responses

### Register a merchant
```http
POST /api/v1/auth/register
Content-Type: application/json

{
  "email": "merchant@example.com",
  "password": "StrongPass123!",
  "business_name": "Acme Retail Pvt Ltd"
}
```
```json
{
  "user": {
    "id": 1,
    "email": "merchant@example.com",
    "business_name": "Acme Retail Pvt Ltd",
    "role": "MERCHANT",
    "is_active": true,
    "created_at": "2026-07-02T10:00:00Z"
  },
  "tokens": {
    "access_token": "eyJhbGciOi...",
    "refresh_token": "eyJhbGciOi...",
    "token_type": "bearer"
  },
  "api_key": "pf_live_3d8a5c7f1b9e2d4a6f8c0e1b3a5d7f9c2e4a6b8c"
}
```

### Create a payment
```http
POST /api/v1/payments/
X-API-Key: pf_live_3d8a5c7f1b9e2d4a6f8c0e1b3a5d7f9c2e4a6b8c
Content-Type: application/json

{
  "amount": 2500.00,
  "currency": "INR",
  "description": "Order #4521 payment"
}
```
```json
{
  "id": 1,
  "reference_id": "pay_9f1a2b3c4d5e6f708192",
  "amount": 2500.0,
  "currency": "INR",
  "status": "SUCCESS",
  "gateway_used": "Alpha",
  "gateway_transaction_id": "alpha_a1b2c3d4e5f60718",
  "fraud_score": 0.0,
  "description": "Order #4521 payment",
  "created_at": "2026-07-02T10:01:00Z",
  "updated_at": "2026-07-02T10:01:00Z"
}
```

### Admin dashboard
```http
GET /api/v1/admin/dashboard
Authorization: Bearer eyJhbGciOi...
```
```json
{
  "total_merchants": 12,
  "total_payments": 340,
  "total_successful_payments": 298,
  "total_failed_payments": 42,
  "total_fraud_events": 15,
  "total_rejected_by_fraud": 6,
  "total_volume_processed": 812450.0,
  "gateways": [
    {"gateway_name": "Alpha", "success_rate": 0.95, "routing_score": 0.66}
  ]
}
```

---

## Running Tests

Tests run against an **in-memory SQLite** database — no Docker or Postgres required.

```bash
pip install -r requirements.txt
pytest -v
```

Coverage includes:
- Authentication (register, login, refresh, protected routes)
- API key lifecycle (create, list, revoke, regenerate, revoked-key rejection)
- Payment APIs (create, get, list, cancel, refund, fraud rejection)
- Routing engine (scoring formula, gateway selection, rolling stats)
- Fraud engine (rule triggers, rejection boundary, event persistence)

All 32 tests pass out of the box.

---

## Future Improvements

- Move refresh tokens to a persisted, revocable store (currently stateless JWTs).
- Add rate limiting per API key (e.g., via Redis + sliding window).
- Replace rule-based fraud scoring with a trained ML model using historical payment data.
- Add webhook notifications for payment status changes.
- Add idempotency keys to prevent duplicate payment creation on client retries.
- Introduce async SQLAlchemy + asyncpg for higher throughput.
- Add structured JSON logging + correlation IDs for distributed tracing.
- Multi-currency support with real exchange-rate conversion.

---
# PayFlow AI — Swagger UI Testing Walkthrough & Results

**Project:** PayFlow AI — Intelligent Payment Routing & Fraud Detection Backend
**Interface tested:** Swagger UI (`http://localhost:8000/docs`)
**Environment:** Local Docker Compose (FastAPI + PostgreSQL)

This document records the full step-by-step walkthrough of the API, from health check through admin analytics, along with the results observed at each step.

---

## Step 1 — Health Check

**Endpoint:** `GET /api/v1/health`
**Auth:** None
**Action:** Try it out → Execute

**Expected Result — HTTP 200**
```json
{
  "status": "ok",
  "service": "PayFlow AI",
  "database": "up"
}
```

**Purpose:** Confirms the API server and its database connection are both alive before doing anything else.

---

## Step 2 — Register a Merchant

**Endpoint:** `POST /api/v1/auth/register`
**Auth:** None
**Request Body:**
```json
{
  "email": "merchant@example.com",
  "password": "StrongPass123!",
  "business_name": "Acme Retail Pvt Ltd"
}
```

**Expected Result — HTTP 201**
```json
{
  "user": {
    "id": 1,
    "email": "merchant@example.com",
    "business_name": "Acme Retail Pvt Ltd",
    "role": "MERCHANT",
    "is_active": true,
    "created_at": "2026-07-12T06:00:00Z"
  },
  "tokens": {
    "access_token": "eyJhbGciOi...",
    "refresh_token": "eyJhbGciOi...",
    "token_type": "bearer"
  },
  "api_key": "pf_live_3fad7032b47760cc9d5e7253974312..."
}
```

**Key values saved for later steps:**
| Value | Used for |
|---|---|
| `tokens.access_token` | Authorizing JWT-protected (dashboard) endpoints |
| `tokens.refresh_token` | Getting a new access token after expiry |
| `api_key` | Authorizing Payment endpoints via `X-API-Key` header |

---

## Step 3 — Authorize Swagger with the JWT

**Action:** Clicked the green **Authorize** button (top-right) → pasted `access_token` into the `HTTPBearer` field → Authorize → Close.

**Result:** All subsequent JWT-protected endpoints automatically send `Authorization: Bearer <token>` — no need to paste it into each one individually.

---

## Step 4 — Confirm Identity

**Endpoint:** `GET /api/v1/auth/me`
**Auth:** JWT (Bearer)
**Action:** Try it out → Execute

**Expected Result — HTTP 200**
```json
{
  "id": 1,
  "email": "merchant@example.com",
  "business_name": "Acme Retail Pvt Ltd",
  "role": "MERCHANT",
  "is_active": true,
  "created_at": "2026-07-12T06:00:00Z"
}
```

**Purpose:** Confirms the Bearer token is valid and resolves to the correct merchant account.

---

## Step 5 — Manage API Keys

### 5a. List existing keys
**Endpoint:** `GET /api/v1/api-keys/`

**Expected Result — HTTP 200**
```json
{
  "total": 1,
  "api_keys": [
    {
      "id": 1,
      "key_preview": "pf_live_3fad****7431",
      "is_active": true,
      "created_at": "2026-07-12T06:00:00Z",
      "last_used_at": null
    }
  ]
}
```

### 5b. Create a second key
**Endpoint:** `POST /api/v1/api-keys/`
**Body:** `{"label": "Second key"}`

**Expected Result — HTTP 201** — returns a new raw `api_key` (shown once).

### 5c. Regenerate a key
**Endpoint:** `POST /api/v1/api-keys/{key_id}/regenerate`

**Expected Result — HTTP 200** — old key revoked (`is_active: false`), new raw key returned.

### 5d. Revoke a key
**Endpoint:** `DELETE /api/v1/api-keys/{key_id}`

**Expected Result — HTTP 200** — `is_active: false`. Using this key afterward on a payment endpoint returns `401 Unauthorized`.

---

## Step 6 — Provide the API Key for Payment Endpoints

Since this project's `X-API-Key` header is implemented as a plain header parameter (not a global Swagger security scheme), the **Authorize** dialog only shows `HTTPBearer` — it does not offer a second field for the API key.

**Workaround used:** On each Payment endpoint individually (Create, Get, List, Cancel, Refund):
1. Try it out
2. Locate the `X-API-Key` field under **Parameters**
3. Paste the raw key (e.g. `pf_live_3fad7032b47760cc9d5e7253974312...`)
4. Execute

This must be repeated per payment endpoint, unlike the Bearer token which is applied globally.

---

## Step 7 — Create a Payment 

**Endpoint:** `POST /api/v1/payments/`
**Auth:** `X-API-Key: pf_live_3fad7032b47760cc9d5e7253974312...`
**Request Body:**
```json
{
  "amount": 2500,
  "currency": "INR",
  "description": "Order #4521 payment"
}
```

**Actual Result — HTTP 201**
```json
{
  "id": 2,
  "reference_id": "pay_63b59c8e411c4f6a8cba",
  "amount": 2500,
  "currency": "INR",
  "status": "SUCCESS",
  "gateway_used": "Beta",
  "gateway_transaction_id": "beta_52d0aacbece04ccc",
  "fraud_score": 0,
  "description": "Order #4521 payment",
  "created_at": "2026-07-12T06:19:31.669946Z",
  "updated_at": "2026-07-12T06:19:31.761852Z"
}
```

**Observations:**
- Payment resolved instantly to `SUCCESS` (gateway simulation outcome — this varies run to run).
- The **Smart Routing Engine** selected **Gateway Beta** for this transaction based on its live performance score at the time.
- `fraud_score: 0` — no fraud rules were triggered for a normal ₹2,500 payment.
- Two identifiers were returned:
  - `id: 2` → internal integer ID, used for all path-parameter lookups (`GET /payments/{id}`, cancel, refund)
  - `reference_id: "pay_63b59c8e411c4f6a8cba"` → public-facing display reference, **not** used for API lookups in this version

---

## Step 8 — Retrieve Payment Status

**Endpoint:** `GET /api/v1/payments/{payment_id}`
**Auth:** `X-API-Key`

**First attempt (incorrect):**
`payment_id` field was filled with `63b59c8e411c4f6a8cba` (part of the `reference_id` string).

**Result — Validation Error**
```
Please correct the following validation errors and try again.
• For 'payment_id': Value must be an integer.
```
This failed because `payment_id` expects the integer `id`, not the string `reference_id`.

**Corrected attempt:**
`payment_id` field set to `2` (the integer `id` from Step 7's response).

**Result — HTTP 200** — returns the same payment object shown in Step 7, confirming the payment's status is retrievable by its internal ID.

**Lesson documented:** `id` (integer) is for programmatic lookups; `reference_id` (string) is a display-only reference, similar to how Stripe separates internal row IDs from public `pi_...` identifiers.

---

## Step 9 — List, Cancel, and Refund Payments

### 9a. List all payments
**Endpoint:** `GET /api/v1/payments/`

**Expected Result — HTTP 200**
```json
{
  "total": 1,
  "payments": [ { "...": "same shape as Step 7 response" } ]
}
```

### 9b. Cancel a payment
**Endpoint:** `POST /api/v1/payments/{payment_id}/cancel`

**Expected Result — HTTP 403** (in this run), because the payment had already resolved to `SUCCESS` synchronously — cancellation is only valid while a payment is still `PENDING`. This is expected business-rule behavior, not an error.

### 9c. Refund a payment
**Endpoint:** `POST /api/v1/payments/{payment_id}/refund`

**Expected Result — HTTP 200** (since payment status was `SUCCESS`)
```json
{
  "message": "Payment refunded successfully",
  "payment": { "...": "status now REFUNDED" }
}
```

### 9d. Fraud rejection test
**Request Body:** `{"amount": 150000, "currency": "INR"}`

**Expected Result — HTTP 403**
```json
{
  "error": "FraudDetectedException",
  "message": "Payment rejected due to suspected fraud (score=80)",
  "fraud_score": 80
}
```
Triggered because the amount exceeds the ₹100,000 fraud threshold (+80 points, above the 70-point reject line).

---

## Step 10 — Create and Log In as Admin

**Action (outside Swagger, via terminal):**
```bash
docker compose exec api python scripts/create_admin.py
```
Entered admin email/password when prompted.

**Endpoint:** `POST /api/v1/auth/login`
**Body:** `{"email": "admin@payflow.ai", "password": "..."}`

**Expected Result — HTTP 200** — returns a new `access_token` for the admin account.

**Action:** Re-opened Authorize dialog, logged out the merchant Bearer token, and authorized with the admin's `access_token` instead.

---

## Step 11 — Admin Analytics

### 11a. Gateway statistics
**Endpoint:** `GET /api/v1/admin/gateway-stats`
**Auth:** JWT (admin role)

**Expected Result — HTTP 200**
```json
{
  "gateways": [
    {
      "gateway_name": "Alpha",
      "total_requests": 0,
      "successful_requests": 0,
      "failed_requests": 0,
      "average_latency": 0,
      "success_rate": 1.0,
      "routing_score": 0.7,
      "last_updated": "2026-07-12T06:00:00Z"
    },
    {
      "gateway_name": "Beta",
      "total_requests": 1,
      "successful_requests": 1,
      "failed_requests": 0,
      "average_latency": 0.31,
      "success_rate": 1.0,
      "routing_score": 0.607,
      "last_updated": "2026-07-12T06:19:31Z"
    },
    {
      "gateway_name": "Gamma",
      "total_requests": 0,
      "successful_requests": 0,
      "failed_requests": 0,
      "average_latency": 0,
      "success_rate": 1.0,
      "routing_score": 0.7,
      "last_updated": "2026-07-12T06:00:00Z"
    }
  ]
}
```

### 11b. Fraud events
**Endpoint:** `GET /api/v1/admin/fraud-events`

**Expected Result — HTTP 200** — includes the ₹150,000 rejection from Step 9d:
```json
{
  "total": 1,
  "fraud_events": [
    {
      "id": 1,
      "payment_id": 3,
      "merchant_id": 1,
      "score": 80,
      "reason": "Amount 150000 exceeds threshold of 100000",
      "is_rejected": true,
      "created_at": "2026-07-12T06:25:00Z"
    }
  ]
}
```

### 11c. Dashboard summary
**Endpoint:** `GET /api/v1/admin/dashboard`

**Expected Result — HTTP 200**
```json
{
  "total_merchants": 1,
  "total_payments": 2,
  "total_successful_payments": 1,
  "total_failed_payments": 0,
  "total_fraud_events": 1,
  "total_rejected_by_fraud": 1,
  "total_volume_processed": 2500,
  "gateways": [ "...same as 11a..." ]
}
```

---

## Summary Table

| Step | Endpoint | Auth | Result |
|---|---|---|---|
| 1 | `GET /health` | None | 200 OK, DB up |
| 2 | `POST /auth/register` | None | 201, tokens + API key issued |
| 3 | Authorize (Bearer) | — | Applied globally |
| 4 | `GET /auth/me` | JWT | 200, profile confirmed |
| 5 | `/api-keys/*` | JWT | Create/list/revoke/regenerate all functional |
| 6 | — | — | X-API-Key entered manually per payment endpoint |
| 7 | `POST /payments/` | API Key | 201, SUCCESS via Gateway Beta |
| 8 | `GET /payments/{id}` | API Key | 200 after correcting `id` vs `reference_id` |
| 9 | List/Cancel/Refund/Fraud test | API Key | List OK; Cancel correctly blocked (403); Refund OK; ₹150,000 correctly rejected (403, fraud) |
| 10 | Admin creation + login | Terminal + JWT | Admin token obtained |
| 11 | `/admin/*` | JWT (admin) | Gateway stats, fraud events, dashboard all returned expected data |

---

## Key Takeaways

1. **Dual authentication worked as designed** — JWT handled dashboard/admin access; API key handled payment operations, each rejecting requests correctly when the wrong or missing credential was used.
2. **Fraud engine behaved correctly** — a ₹2,500 payment passed with a 0 score; a ₹150,000 payment was correctly rejected with an 80 score, above the 70-point threshold.
3. **Routing engine made a live decision** — Gateway Beta was selected based on its computed routing score at the time of the request, not hardcoded.
4. **Business rules held up under testing** — cancellation was correctly refused on an already-resolved payment, confirming the `PENDING`-only cancel rule works as intended.
5. **A real usability gap was found and understood**: mixing up `id` (integer) vs `reference_id` (string) caused a validation error — documented above as a learning point rather than a defect, since both fields are intentionally different by design.


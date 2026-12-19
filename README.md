# Healthcare Backend API

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.2-092E20?logo=django&logoColor=white)
![DRF](https://img.shields.io/badge/Django%20REST%20Framework-3.18-A30000)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Supabase-4169E1?logo=postgresql&logoColor=white)
![JWT](https://img.shields.io/badge/Auth-JWT-000000?logo=jsonwebtokens&logoColor=white)

A secure RESTful healthcare management backend built with **Django**, **Django REST Framework**, **PostgreSQL** and **JWT authentication**.

Authenticated users can register and log in, manage their own private patient records, maintain a shared doctor directory, and assign doctors to their patients, with access control enforced at both the API and the database level.

> Built for the **WhatBytes Backend Developer Internship Assignment**. Backend only; no frontend is included or required.

---

## Table of Contents

1. [Technology Stack](#technology-stack)
2. [Key Features](#key-features)
3. [System Architecture](#system-architecture)
4. [Project Structure](#project-structure)
5. [Database Design](#database-design)
6. [Installation and Local Setup](#installation-and-local-setup)
7. [Environment Variables](#environment-variables)
8. [API Endpoint Reference](#api-endpoint-reference)
9. [API Usage Examples](#api-usage-examples)
10. [Authentication and Authorization](#authentication-and-authorization)
11. [Error Handling](#error-handling)
12. [Swagger and ReDoc Documentation](#swagger-and-redoc-documentation)
13. [Automated Testing](#automated-testing)
14. [Postman Testing](#postman-testing)
15. [Security Considerations](#security-considerations)
16. [Design Decisions and Limitations](#design-decisions-and-limitations)
17. [Assignment Requirements Checklist](#assignment-requirements-checklist)
18. [Author](#author)

---

## Technology Stack

| Technology | Version | Purpose |
|---|---|---|
| Python | 3.13 | Runtime |
| Django | 5.2.20 | Web framework, ORM, migrations |
| Django REST Framework | 3.18.3 | REST API layer (views, serializers, permissions, pagination, throttling) |
| PostgreSQL | Supabase-hosted (or local `postgres:16-alpine` via Docker) | Relational database |
| Supabase | Managed PostgreSQL | Hosted database, reached through its session pooler over SSL |
| Django ORM | (part of Django) | All database access; no raw SQL in request handling |
| Simple JWT (`djangorestframework-simplejwt`) | 5.5.1 | JWT access/refresh token authentication |
| Psycopg | 3.3.10 | PostgreSQL driver |
| drf-spectacular | 0.30.0 | OpenAPI 3 schema, Swagger UI and ReDoc |
| python-dotenv | 1.2.4 | Loads configuration from `.env` |
| Postman / Newman | Collection v2.1.0 / Newman 6.2.3 | Manual and automated end-to-end API testing |

---

## Key Features

- **Custom email-based users**: a custom `User` model with email as the login field, case-insensitive unique emails, and a `name` field.
- **JWT authentication**: login returns an access token and a refresh token; a refresh endpoint issues new access tokens.
- **Secure password hashing**: passwords are validated with Django's password validators, stored with Django's hasher (PBKDF2 by default) and never returned in any response.
- **Patient CRUD**: create, list, retrieve, update (full and partial) and delete patients.
- **Doctor CRUD**: create, list, retrieve, update (full and partial) and delete doctors.
- **Patient-doctor mappings**: assign doctors to patients, list mappings, list the doctors of a patient, and remove a mapping.
- **Patient ownership isolation**: users only ever see and modify their own patients.
- **Creator-only doctor modification**: every authenticated user can view all doctors; only a doctor's creator can update or delete it.
- **Duplicate mapping prevention**: checked in the serializer and enforced by a database unique constraint (including under concurrent requests).
- **Input validation**: required fields, age (0-150), experience (0-80 years), gender choices, email format, phone format (7-15 digits) and non-blank names.
- **Standardized error responses**: every API error uses `{"success": false, "message": ..., "errors": ...}`.
- **Pagination**: page-number pagination on all list endpoints (10 per page by default, `page_size` up to 100).
- **Authentication rate limiting**: separate throttles for registration, login and token refresh.
- **PostgreSQL constraints**: check constraints for age and experience, a unique patient-doctor pair, and case-insensitive unique email.
- **Supabase database hardening**: row-level security enabled and Supabase Data API roles' privileges revoked on all application tables and sequences.
- **Swagger UI and ReDoc**: interactive OpenAPI documentation with JWT authorization.
- **Automated tests**: 122 Django tests covering authentication, CRUD, ownership, validation, throttling, concurrency, error handling and API documentation.
- **Postman collection**: 52 requests with automated assertions, runnable in Postman or with Newman.

---

## System Architecture

```mermaid
flowchart TD
    Client["API Client / Postman / Newman / Swagger UI"] --> Router["Django URL Router<br/>config/urls.py + app urls.py"]
    Router --> View["DRF View / ViewSet"]
    View --> Auth["JWT Authentication<br/>Simple JWT"]
    Auth --> Perm["Permissions<br/>IsAuthenticated, IsCreatorOrReadOnly"]
    Perm --> Throttle["Throttling<br/>auth endpoints only"]
    Throttle --> Logic["Ownership-scoped querysets<br/>+ Serializers (validation)"]
    Logic --> ORM["Django ORM"]
    ORM --> DB[("PostgreSQL<br/>Supabase or local Docker")]
    View -.->|any error| Errors["Custom exception handler<br/>common/exceptions.py"]
    Errors -.->|standard JSON error| Client
```

| Layer | Responsibility |
|---|---|
| **URL router** | `config/urls.py` mounts `/api/auth/`, `/api/patients/`, `/api/doctors/`, `/api/mappings/` and the documentation routes. Patients and doctors use DRF routers; auth and mappings use explicit paths. |
| **JWT authentication** | Simple JWT's `JWTAuthentication` reads `Authorization: Bearer <access token>` and identifies the user. It is the default for every view; register, login and refresh are explicitly public. |
| **Permissions** | `IsAuthenticated` is the global default. Doctors also use the object-level `IsCreatorOrReadOnly` permission. |
| **Throttling** | `ScopedRateThrottle` limits the register, login and token-refresh endpoints. |
| **Views and serializers** | Views scope querysets to the current user (patients by `owner`, mappings by `patient__owner`). Serializers validate input and set server-controlled fields (`owner`, `created_by`) from the authenticated user. |
| **Django ORM** | Translates model operations into SQL; migrations define tables, indexes and constraints. |
| **PostgreSQL** | Stores all data and enforces constraints (foreign keys, unique pairs, value ranges, case-insensitive unique email). |
| **Exception handler** | Converts every DRF error, and any unexpected exception raised inside an API view, into the standard error format. |

---

## Project Structure

```text
Health_Care/
├── config/                     # Django project configuration
│   ├── settings.py             # Env-based settings: DB, DRF, JWT, throttling, OpenAPI, security
│   ├── urls.py                 # Root URL routes (API + documentation)
│   ├── asgi.py
│   └── wsgi.py
├── accounts/                   # Custom user model and authentication
│   ├── models.py               # User (email login)
│   ├── managers.py             # UserManager (create_user / create_superuser)
│   ├── serializers.py          # Registration and user serializers
│   ├── views.py                # Register, Login, TokenRefresh
│   ├── urls.py
│   ├── admin.py
│   ├── migrations/
│   ├── tests.py                # Registration, login, JWT, exception-handler tests
│   └── test_throttling.py      # Rate-limit tests
├── patients/                   # Private patient records
│   ├── models.py  serializers.py  views.py  urls.py  admin.py
│   ├── migrations/
│   └── tests.py
├── doctors/                    # Shared doctor directory
│   ├── models.py  serializers.py  views.py  urls.py  admin.py
│   ├── permissions.py          # IsCreatorOrReadOnly
│   ├── migrations/
│   └── tests.py
├── mappings/                   # Patient-doctor assignments
│   ├── models.py  serializers.py  views.py  urls.py  admin.py
│   ├── migrations/             # Includes Supabase sequence-privilege hardening
│   ├── tests.py
│   └── test_concurrency.py     # Concurrent duplicate-assignment test
├── common/                     # Shared code
│   ├── models.py               # TimeStampedModel (created_at / updated_at)
│   ├── exceptions.py           # Standardized error handler
│   ├── pagination.py           # StandardResultsSetPagination
│   ├── validators.py           # Phone number validator
│   ├── openapi.py              # Documentation-only OpenAPI helpers and examples
│   └── test_openapi.py         # Schema, Swagger and ReDoc tests
├── postman/
│   ├── Healthcare_Backend.postman_collection.json
│   └── Healthcare_Local.postman_environment.json
├── manage.py
├── requirements.txt
├── .env.example                # Template for .env (never commit .env)
├── .gitignore
├── docker-compose.yml          # Optional local PostgreSQL 16
├── schema.yaml                 # Generated OpenAPI 3 schema
└── README.md
```

| App | Purpose |
|---|---|
| `accounts` | Custom `User` model, registration, login and token refresh. |
| `patients` | Patient records owned by the user who created them. |
| `doctors` | Doctor records readable by all authenticated users, editable only by their creator. |
| `mappings` | The many-to-many link between patients and doctors, scoped by patient ownership. |
| `common` | Shared base model, error handler, pagination, validators and OpenAPI helpers. |

---

## Database Design

```mermaid
erDiagram
    USER ||--o{ PATIENT : "owns (owner_id)"
    USER ||--o{ DOCTOR : "creates (created_by_id)"
    PATIENT ||--o{ PATIENT_DOCTOR_MAPPING : "patient_id"
    DOCTOR ||--o{ PATIENT_DOCTOR_MAPPING : "doctor_id"

    USER {
        bigint id PK
        varchar name
        varchar email UK "case-insensitive unique"
        varchar password "hashed"
        boolean is_active
        boolean is_staff
        boolean is_superuser
        timestamp date_joined
        timestamp last_login
    }
    PATIENT {
        bigint id PK
        bigint owner_id FK
        varchar name
        smallint age "CHECK 0-150"
        varchar gender "M, F or O"
        varchar phone
        varchar email "optional"
        text address "optional"
        text medical_history "optional"
        timestamp created_at
        timestamp updated_at
    }
    DOCTOR {
        bigint id PK
        bigint created_by_id FK
        varchar name
        varchar specialization
        varchar qualification
        smallint experience_years "CHECK 0-80"
        varchar phone
        varchar email "optional"
        varchar hospital_name "optional"
        text address "optional"
        timestamp created_at
        timestamp updated_at
    }
    PATIENT_DOCTOR_MAPPING {
        bigint id PK
        bigint patient_id FK
        bigint doctor_id FK
        timestamp created_at
        timestamp updated_at
    }
```

**Relationships**

- One **user** can own many **patients** (`Patient.owner`).
- One **user** can create many **doctors** (`Doctor.created_by`).
- One **patient** can be assigned many doctors, and one **doctor** can be assigned to many patients. The `PatientDoctorMapping` table implements this many-to-many relationship.
- The `(patient, doctor)` pair has a **database-level unique constraint** (`unique_patient_doctor_mapping`), so the same doctor cannot be assigned to the same patient twice.
- A mapping has no owner column; its ownership is always derived from `patient.owner`.

**Cascade deletion**

All foreign keys are declared with `on_delete=models.CASCADE`. This cascade is **performed by Django's ORM** when a record is deleted through Django (the API, the admin or the shell). The PostgreSQL foreign key constraints themselves are created with the default `NO ACTION` rule. They protect referential integrity, but they do not cascade deletes issued directly in SQL.

| When this is deleted | These are deleted too | These are kept |
|---|---|---|
| Patient | Its mappings | The doctors |
| Doctor | Its mappings | The patients |
| Mapping | Nothing else | The patient and the doctor |
| User | The patients they own, the doctors they created, and every mapping that references those patients or doctors. This includes mappings on **other users' patients** that used one of the deleted doctors. | Other users' patients, doctors and unrelated mappings |

There is no API endpoint for deleting users; user deletion is only possible through the Django admin or shell.

---

## Installation and Local Setup

### 1. Prerequisites

- Python 3.13 (the version this project was developed and tested with)
- Git
- A PostgreSQL database: either a **Supabase** project, or **Docker Desktop** to run the included local PostgreSQL
- Optional: Postman and/or Node.js (for Newman)

### 2. Clone the repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>   # placeholder until the public repository URL is available
cd Health_Care
```

### 3. Create a virtual environment

```bash
python -m venv venv
```

### 4. Activate it on Windows

```powershell
# PowerShell
venv\Scripts\Activate.ps1
# Command Prompt
venv\Scripts\activate.bat
```

### 5. Activate it on Linux/macOS

```bash
source venv/bin/activate
```

### 6. Install dependencies

```bash
pip install -r requirements.txt
```

### 7. Create your `.env` file

```bash
# Windows
copy .env.example .env
# Linux/macOS
cp .env.example .env
```

### 8. Generate a Django secret key

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Paste the output into `DJANGO_SECRET_KEY` in `.env`.

### 9. Configure PostgreSQL

Choose **one** option.

#### Option A: Supabase PostgreSQL (the configuration used during development)

1. In your Supabase project, open **Connect** and copy the **Session pooler** connection details.
2. Set them in `.env`:

```dotenv
DB_NAME=postgres
DB_USER=postgres.<your-project-ref>
DB_PASSWORD=<your-database-password>
DB_HOST=<your-pooler-host>.pooler.supabase.com
DB_PORT=5432
DB_SSLMODE=require
```

- Use the **session pooler** (port `5432`). It supports the persistent connections and transactions Django uses, and it is reachable over IPv4.
- `DB_SSLMODE=require` is needed because the Supabase pooler only accepts encrypted connections.

#### Option B: Local PostgreSQL with Docker Compose

`docker-compose.yml` starts PostgreSQL 16 and creates the database and user from the same `DB_*` values in `.env`:

```dotenv
DB_NAME=healthcare_db
DB_USER=healthcare_user
DB_PASSWORD=<choose-a-local-password>
DB_HOST=localhost
DB_PORT=5432
DB_SSLMODE=
```

```bash
docker compose up -d
docker compose ps        # wait until the db service is "healthy"
```

Leave `DB_SSLMODE` empty for local PostgreSQL. The Supabase hardening migrations are written to skip the Supabase-only `anon` and `authenticated` roles when they do not exist, so they are designed to run on plain PostgreSQL as well.

> **Note:** only the Supabase configuration (Option A) has been used and tested. The Docker Compose option is provided for convenience but **has not been tested** in this project's verification runs.

### 10. Run migrations

```bash
python manage.py migrate
```

### 11. (Optional) Create a superuser for the Django admin

```bash
python manage.py createsuperuser
```

You will be asked for an email, a name and a password. The admin site is at `http://127.0.0.1:8000/admin/`.

### 12. Start the development server

```bash
python manage.py runserver
```

The API is now available at `http://127.0.0.1:8000/api/`, and Swagger UI at `http://127.0.0.1:8000/api/docs/`.

---

## Environment Variables

All configuration is read from `.env` (loaded by `python-dotenv` from the project root). A missing required variable stops startup with a clear `ImproperlyConfigured` error instead of falling back to an insecure default.

| Variable | Purpose | Required | Safe example |
|---|---|---|---|
| `DJANGO_SECRET_KEY` | Django cryptographic signing key (also signs JWTs) | **Yes** | `<generated-secret-key>` |
| `DJANGO_DEBUG` | Debug mode (defaults to `False`) | No | `True` for local development |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated allowed hostnames | No (defaults to `localhost,127.0.0.1`) | `localhost,127.0.0.1` |
| `DB_NAME` | PostgreSQL database name | **Yes** | `healthcare_db` |
| `DB_USER` | PostgreSQL user | **Yes** | `healthcare_user` / `postgres.<project-ref>` |
| `DB_PASSWORD` | PostgreSQL password | **Yes** | `<your-database-password>` |
| `DB_HOST` | PostgreSQL host | **Yes** | `localhost` / `<your-pooler-host>.pooler.supabase.com` |
| `DB_PORT` | PostgreSQL port | **Yes** | `5432` |
| `DB_SSLMODE` | libpq SSL mode; leave empty to not force one | No | `require` for Supabase, empty for local |
| `JWT_ACCESS_TOKEN_LIFETIME_MIN` | Access token lifetime in minutes | No (default `60`) | `60` |
| `JWT_REFRESH_TOKEN_LIFETIME_DAYS` | Refresh token lifetime in days | No (default `7`) | `7` |
| `DJANGO_ENABLE_PRODUCTION_SECURITY` | Turns on secure cookies, HTTPS redirect and HSTS | No (default `False`) | `False` locally; `True` only behind real HTTPS |
| `DJANGO_HSTS_SECONDS` | HSTS max-age; used only when production security is on | No (default `3600`) | `3600` |
| `DJANGO_TRUST_PROXY_SSL_HEADER` | Trust `X-Forwarded-Proto` from a reverse proxy | No (default `False`) | `False` unless behind a proxy that sets it |

> Never commit `.env`. It is listed in `.gitignore`; only `.env.example`, with placeholder values, belongs in the repository.

---

## API Endpoint Reference

Base URL: `http://127.0.0.1:8000`. All request and response bodies are JSON. Every endpoint except register, login and token refresh requires `Authorization: Bearer <access_token>`.

The 16 operations required by the assignment are marked **M**; the 3 additional operations are marked **+**.

### Authentication

| | Method | Endpoint | Purpose | Auth | Success |
|---|---|---|---|---|---|
| M | POST | `/api/auth/register/` | Create a user account | Public | 201 |
| M | POST | `/api/auth/login/` | Get access and refresh tokens | Public | 200 |
| + | POST | `/api/auth/token/refresh/` | Get a new access token | Public (needs refresh token) | 200 |

### Patients (private to their owner)

| | Method | Endpoint | Purpose | Auth | Success | Restriction |
|---|---|---|---|---|---|---|
| M | POST | `/api/patients/` | Create a patient | JWT | 201 | Owner is set to the caller |
| M | GET | `/api/patients/` | List your patients (paginated) | JWT | 200 | Only your own patients |
| M | GET | `/api/patients/{id}/` | Retrieve a patient | JWT | 200 | Another user's patient returns 404 |
| M | PUT | `/api/patients/{id}/` | Replace a patient | JWT | 200 | Owner only, otherwise 404 |
| + | PATCH | `/api/patients/{id}/` | Partially update a patient | JWT | 200 | Owner only, otherwise 404 |
| M | DELETE | `/api/patients/{id}/` | Delete a patient (and its mappings) | JWT | 204 | Owner only, otherwise 404 |

### Doctors (shared directory)

| | Method | Endpoint | Purpose | Auth | Success | Restriction |
|---|---|---|---|---|---|---|
| M | POST | `/api/doctors/` | Create a doctor | JWT | 201 | Creator is set to the caller |
| M | GET | `/api/doctors/` | List all doctors (paginated) | JWT | 200 | Any authenticated user |
| M | GET | `/api/doctors/{id}/` | Retrieve a doctor | JWT | 200 | Any authenticated user |
| M | PUT | `/api/doctors/{id}/` | Replace a doctor | JWT | 200 | Creator only, otherwise 403 |
| + | PATCH | `/api/doctors/{id}/` | Partially update a doctor | JWT | 200 | Creator only, otherwise 403 |
| M | DELETE | `/api/doctors/{id}/` | Delete a doctor (and its mappings) | JWT | 204 | Creator only, otherwise 403 |

### Patient-Doctor Mappings

| | Method | Endpoint | Purpose | Auth | Success | Restriction |
|---|---|---|---|---|---|---|
| M | POST | `/api/mappings/` | Assign a doctor to a patient | JWT | 201 | Patient must be yours; doctor can be any doctor |
| M | GET | `/api/mappings/` | List mappings (paginated) | JWT | 200 | Only mappings of your patients |
| M | GET | `/api/mappings/{patient_id}/` | List the doctors assigned to a patient (paginated) | JWT | 200 | Patient must be yours, otherwise 404 |
| M | DELETE | `/api/mappings/{mapping_id}/` | Remove one doctor from a patient | JWT | 204 | Mapping's patient must be yours, otherwise 404 |

> **Important: `/api/mappings/{id}/` means different things per method.**
> - **GET**: `{id}` is a **patient ID**. It returns that patient's mappings (doctors).
> - **DELETE**: `{id}` is a **mapping ID** (the `id` field of a mapping). It deletes only that mapping; the patient and doctor are kept.
>
> PUT and PATCH are not supported on mapping URLs and return 405.

---

## API Usage Examples

All values below are fictional. Replace `<access_token>` and `<refresh_token>` with the tokens returned by login.

### Sending the token

```http
GET /api/patients/ HTTP/1.1
Host: 127.0.0.1:8000
Authorization: Bearer <access_token>
```

```bash
curl http://127.0.0.1:8000/api/patients/ -H "Authorization: Bearer <access_token>"
```

### Register: `POST /api/auth/register/` (201)

```json
{
  "name": "Jane Example",
  "email": "jane.example@example.com",
  "password": "Str0ng-Example-Pass!"
}
```

```json
{
  "id": 1,
  "name": "Jane Example",
  "email": "jane.example@example.com",
  "is_active": true,
  "is_staff": false,
  "date_joined": "2026-01-15T09:30:00Z"
}
```

### Login: `POST /api/auth/login/` (200)

```json
{
  "email": "jane.example@example.com",
  "password": "Str0ng-Example-Pass!"
}
```

```json
{
  "access": "<access_token>",
  "refresh": "<refresh_token>",
  "user": {
    "id": 1,
    "name": "Jane Example",
    "email": "jane.example@example.com",
    "is_active": true,
    "is_staff": false,
    "date_joined": "2026-01-15T09:30:00Z"
  }
}
```

### Refresh the access token: `POST /api/auth/token/refresh/` (200)

```json
{ "refresh": "<refresh_token>" }
```

```json
{ "access": "<new_access_token>" }
```

Refresh tokens are not rotated, so only a new `access` token is returned.

### Create a patient: `POST /api/patients/` (201)

Required: `name`, `age`, `gender` (`M`, `F` or `O`), `phone`. Optional: `email`, `address`, `medical_history`. `owner` is set by the server.

```json
{
  "name": "Alex Sample",
  "age": 34,
  "gender": "F",
  "phone": "+1-555-010-2030",
  "email": "alex.sample@example.com",
  "address": "42 Example Street, Sample City",
  "medical_history": "Seasonal allergies."
}
```

```json
{
  "id": 12,
  "owner": {
    "id": 1,
    "name": "Jane Example",
    "email": "jane.example@example.com",
    "is_active": true,
    "is_staff": false,
    "date_joined": "2026-01-15T09:30:00Z"
  },
  "name": "Alex Sample",
  "age": 34,
  "gender": "F",
  "phone": "+1-555-010-2030",
  "email": "alex.sample@example.com",
  "address": "42 Example Street, Sample City",
  "medical_history": "Seasonal allergies.",
  "created_at": "2026-02-01T10:00:00Z",
  "updated_at": "2026-02-01T10:00:00Z"
}
```

### Create a doctor: `POST /api/doctors/` (201)

Required: `name`, `specialization`, `qualification`, `experience_years`, `phone`. Optional: `email`, `hospital_name`, `address`. `created_by` (the creator's user ID) is set by the server.

```json
{
  "name": "Dr. Sam Placeholder",
  "specialization": "Cardiology",
  "qualification": "MBBS, MD",
  "experience_years": 12,
  "phone": "+1-555-020-3040",
  "email": "sam.placeholder@example.com",
  "hospital_name": "Example General Hospital",
  "address": "7 Sample Avenue, Example City"
}
```

```json
{
  "id": 5,
  "created_by": 1,
  "name": "Dr. Sam Placeholder",
  "specialization": "Cardiology",
  "qualification": "MBBS, MD",
  "experience_years": 12,
  "phone": "+1-555-020-3040",
  "email": "sam.placeholder@example.com",
  "hospital_name": "Example General Hospital",
  "address": "7 Sample Avenue, Example City",
  "created_at": "2026-02-01T10:05:00Z",
  "updated_at": "2026-02-01T10:05:00Z"
}
```

### Assign a doctor to a patient: `POST /api/mappings/` (201)

```json
{ "patient": 12, "doctor": 5 }
```

```json
{
  "id": 3,
  "patient": 12,
  "patient_name": "Alex Sample",
  "doctor": 5,
  "doctor_name": "Dr. Sam Placeholder",
  "doctor_specialization": "Cardiology",
  "created_at": "2026-02-02T08:15:00Z",
  "updated_at": "2026-02-02T08:15:00Z"
}
```

### Paginated list: `GET /api/mappings/12/` (200)

All list endpoints use this structure. Query parameters: `?page=2`, `?page_size=25` (maximum 100).

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 3,
      "patient": 12,
      "patient_name": "Alex Sample",
      "doctor": 5,
      "doctor_name": "Dr. Sam Placeholder",
      "doctor_specialization": "Cardiology",
      "created_at": "2026-02-02T08:15:00Z",
      "updated_at": "2026-02-02T08:15:00Z"
    }
  ]
}
```

### Validation error (400)

```json
{
  "success": false,
  "message": "Age must be between 0 and 150.",
  "errors": {
    "age": ["Age must be between 0 and 150."]
  }
}
```

### Unauthorized request (401)

```json
{
  "success": false,
  "message": "Authentication credentials were not provided.",
  "errors": null
}
```

---

## Authentication and Authorization

- **Authentication** answers *who are you?* The API verifies the JWT access token in the `Authorization` header.
- **Authorization** answers *what may you do?* The API checks ownership and permissions for the specific record.

| Actor | Patients | Doctors | Mappings |
|---|---|---|---|
| Unauthenticated user | 401 | 401 | 401 |
| Patient owner | Create, list, retrieve, update, delete their own patients | n/a | Assign doctors to, list and delete mappings of their own patients |
| Other authenticated user (patients) | Cannot see the patient: 404 on retrieve, update and delete; never listed | n/a | Cannot assign to the patient (400), view its doctors (404) or delete its mappings (404) |
| Doctor creator | n/a | List, retrieve, update and delete their own doctors | Their doctor can be assigned to any user's own patients |
| Other authenticated user (doctors) | n/a | List and retrieve all doctors; update or delete: **403** | Can assign any doctor to their own patients |

**Why 404 for patients and mappings, but 403 for doctors?**
Patient records are private. Patient and mapping querysets are filtered to the caller, so another user's record simply does not exist from the caller's point of view. Returning 404 avoids revealing that a given ID belongs to someone else. Doctors are intentionally visible to every authenticated user, so their existence is not secret. Refusing a modification is a genuine permission failure, reported as 403.

**JWT settings**

| Setting | Value |
|---|---|
| Header | `Authorization: Bearer <access_token>` |
| Access token lifetime | 60 minutes by default; set with `JWT_ACCESS_TOKEN_LIFETIME_MIN` (the development `.env` used 30) |
| Refresh token lifetime | 7 days by default; set with `JWT_REFRESH_TOKEN_LIFETIME_DAYS` |
| Refresh token rotation | Off (refresh returns only a new access token) |

**Authentication rate limits** (per client; exceeding them returns 429 with a `Retry-After` header)

| Endpoint | Limit |
|---|---|
| `POST /api/auth/register/` | 5 requests/minute |
| `POST /api/auth/login/` | 10 requests/minute |
| `POST /api/auth/token/refresh/` | 30 requests/minute |

Other endpoints are not rate limited.

---

## Error Handling

All errors raised by the API views use one format, produced by `common/exceptions.py`:

```json
{
  "success": false,
  "message": "Human-readable summary of the error.",
  "errors": null
}
```

- `message` is always a single readable string.
- `errors` is `null`, or for validation errors an object mapping each field name (or `non_field_errors`) to a list of messages. For a rejected JWT it contains Simple JWT's error detail (for example `"code": "token_not_valid"`).

| Status | Meaning in this API |
|---|---|
| 200 OK | Successful retrieve, list, update or login/refresh |
| 201 Created | Registration, patient, doctor or mapping created |
| 204 No Content | Successful delete (empty body) |
| 400 Bad Request | Validation error, malformed JSON, duplicate email, duplicate mapping, unknown or not-owned patient in a mapping request |
| 401 Unauthorized | Missing, invalid or expired token; wrong login credentials |
| 403 Forbidden | Updating or deleting a doctor you did not create |
| 404 Not Found | Record does not exist, or is another user's patient or mapping |
| 405 Method Not Allowed | Unsupported method, e.g. PUT/PATCH on `/api/mappings/...` |
| 415 Unsupported Media Type | Request body in an unsupported format (e.g. `text/plain`) |
| 429 Too Many Requests | Authentication rate limit exceeded |
| 500 Internal Server Error | An unexpected exception inside an API view returns `{"success": false, "message": "An unexpected error occurred. Please try again later.", "errors": null}` and logs the details server-side. No traceback, SQL or secret is returned. |

The standard format covers errors raised inside DRF API views. Errors that occur outside them, such as a request to a URL that matches no route, use Django's default responses.

---

## Swagger and ReDoc Documentation

With the server running:

| Documentation | URL |
|---|---|
| Swagger UI (interactive) | http://127.0.0.1:8000/api/docs/ |
| ReDoc | http://127.0.0.1:8000/api/redoc/ |
| OpenAPI 3 schema (YAML; add `?format=json` for JSON) | http://127.0.0.1:8000/api/schema/ |

The endpoints are grouped under **Authentication**, **Patients**, **Doctors** and **Patient-Doctor Mappings**. Each operation documents its request and response schemas, examples, status codes and access rules. A static copy of the schema is committed as `schema.yaml`.

**Calling protected endpoints from Swagger UI**

1. Open `/api/docs/`, expand **Authentication → `POST /api/auth/register/`**, click **Try it out** and register.
2. Run **`POST /api/auth/login/`** with the same email and password.
3. Copy the `access` value from the response.
4. Click **Authorize** (top right), paste **only the token** (Swagger adds `Bearer ` itself) and confirm.
5. Call any Patients, Doctors or Mappings endpoint. The token is remembered across page reloads.
6. When the token expires (401), call **`POST /api/auth/token/refresh/`** with the refresh token and authorize again with the new access token.

> Swagger UI and ReDoc load their JavaScript and CSS from the jsDelivr CDN, so the documentation pages need internet access. The schema itself (`/api/schema/`) is served locally.

---

## Automated Testing

Tests use Django's test runner (`APITestCase`, `TransactionTestCase` and `SimpleTestCase`).

```bash
# Django system checks
python manage.py check

# Confirm there are no model changes without migrations
python manage.py makemigrations --check --dry-run

# Complete test suite (reuses the test database)
python manage.py test --keepdb

# One application or one module
python manage.py test accounts --keepdb
python manage.py test patients --keepdb
python manage.py test doctors --keepdb
python manage.py test mappings --keepdb
python manage.py test common.test_openapi       # documentation tests; no database needed

# Generate and validate the OpenAPI schema
python manage.py spectacular --file schema.yaml --validate
```

**Isolated test database.** Django never runs tests against the application database. It creates a separate database named `test_<DB_NAME>` (for example `test_postgres` on Supabase) on the same server, and runs every test there.

**`--keepdb`.** This reuses the existing test database instead of creating it at the start of a run and dropping it at the end. It is recommended here: it is much faster against a remote database, and it avoids the Supabase pooler cleanup problem below.

**Supabase pooler limitation and safe workaround.** Through the Supabase connection pooler, Django may be unable to **drop** the test database at the end of a run, because pooled server connections can still be attached to it. It may also report on the next run that `test_<DB_NAME>` already exists. To handle this safely:

- Always run tests with `--keepdb`, so the test database is reused rather than dropped and recreated.
- If Django asks whether to delete an existing database, check that the name it shows starts with `test_` before you answer. Never delete or point tests at the application database (`DB_NAME`).
- Alternatively, run the test suite against the local Docker PostgreSQL (Option B), where creating and dropping test databases works normally.

**Verified results**

| Run | Result |
|---|---|
| Final complete regression run (`python manage.py test --noinput --keepdb -v 2`, isolated `test_<DB_NAME>` database on Supabase) | **122 / 122 passed**: 0 failures, 0 errors, exit code 0, 655 s |

A single run of the full suite against the remote Supabase database takes about 11-14 minutes.

**What the tests cover:** registration, duplicate and invalid input, password hashing, login, invalid credentials, token refresh, expired, invalid and wrong-type tokens, patient and doctor CRUD, ownership isolation, owner/creator manipulation attempts, creator-only doctor permissions, mapping rules, duplicate and concurrent duplicate mappings, cascade deletion, GET vs DELETE ID semantics, validation (age, experience, phone, email, blank names), malformed JSON, throttling, the error handler (including the generic 500), and the OpenAPI schema and documentation pages.

---

## Postman Testing

Files in `postman/`:

- `Healthcare_Backend.postman_collection.json`: Collection v2.1.0, 52 requests
- `Healthcare_Local.postman_environment.json`: environment "Healthcare Local"

### Run in Postman

1. **Import** `postman/Healthcare_Backend.postman_collection.json`.
2. **Import** `postman/Healthcare_Local.postman_environment.json`.
3. Select the **Healthcare Local** environment (`base_url` = `http://127.0.0.1:8000`).
4. Start the server: `python manage.py runserver`.
5. Open the collection's **Run** view and run the **whole collection in order**.

### Run with Newman

```bash
npx newman run postman/Healthcare_Backend.postman_collection.json -e postman/Healthcare_Local.postman_environment.json
```

### Collection layout

| Folder | Contents |
|---|---|
| Authentication | Register two fictional users, log both in, refresh user one's access token |
| Patients | Create (both users), list, retrieve, update, partially update |
| Doctors | Create (both users), list (as both users), retrieve, update, partially update |
| Patient-Doctor Mappings | Assign (both users), list, get mappings by **patient ID** |
| Negative & Security Tests | Authentication & tokens, validation & missing records, ownership & permissions |
| Cleanup | Delete mappings by **mapping ID**, then the patients and doctors |

- **Automatic JWT handling:** the collection uses Bearer `{{access_token}}`. Register, login and refresh use No Auth. Login stores the tokens, refresh replaces the access token, and second-user requests use `{{second_user_access_token}}`.
- **Automatic IDs:** every create request stores the new ID (`patient_id`, `doctor_id`, `mapping_id` and the `second_*` equivalents). No IDs or tokens are hardcoded, and tokens are never logged.
- **Fictional users:** each run generates unique emails such as `postman.user1.<timestamp>@example.com`.
- **Collection-wide checks:** every error response must use the standard format, and no successful response may contain a `password` field.
- **Cleanup folder:** runs last, so no test loses its data early. It deletes every patient, doctor and mapping the run created.
- Each run leaves **two fictional user accounts** behind, because the API has no account-deletion endpoint.
- **Wait about one minute between full runs.** A run makes 4 registration requests and the limit is 5 per minute.

### Verified Newman result (Newman 6.2.3, against the running server and Supabase)

| Requests | Test scripts | Assertions | Failures | API operations covered |
|---|---|---|---|---|
| 52 | 104 | 158 | **0** | **19 / 19** |

---

## Security Considerations

| Protection | Implementation |
|---|---|
| Password hashing | Django password hashers; Django password validators on registration; passwords are write-only and never serialized |
| JWT authentication | Simple JWT access/refresh tokens; JWT authentication and `IsAuthenticated` are the global defaults |
| Ownership-based querysets | Patients are filtered by `owner = request.user` and mappings by `patient__owner = request.user`, so other users' records are unreachable |
| Object-level permissions | `IsCreatorOrReadOnly` restricts doctor updates and deletes to the creator |
| Server-controlled fields | `owner` and `created_by` are read-only and always set from the authenticated user |
| Input validation | Serializer validation for required fields, ranges, choices, email and phone formats, and blank strings |
| Database constraints | Check constraints (age, experience), unique patient-doctor pair, case-insensitive unique email, foreign keys (cascade deletes are handled by the Django ORM) |
| Duplicate mapping prevention | Serializer check plus the unique constraint; a concurrent duplicate becomes a 400, not a 500 |
| Authentication throttling | Scoped rate limits on register, login and token refresh |
| Environment-based secrets | Secret key and database credentials come only from `.env`; required values must be present |
| PostgreSQL SSL | `DB_SSLMODE=require` enforces encrypted connections to Supabase |
| Supabase RLS and Data API privileges | Migrations enable row-level security on all application and Django tables (no policies, so access is denied by default) and revoke privileges for Supabase's `anon` and `authenticated` roles on tables and sequences |
| Safe error handling | Unexpected exceptions in API views return a generic 500 message; details are only logged server-side |
| Optional deployment hardening | Secure cookies, HTTPS redirect and HSTS via `DJANGO_ENABLE_PRODUCTION_SECURITY` |

**Django permissions vs Supabase RLS.** These are two separate layers:

- The **Django application** connects to PostgreSQL as the database owner role, and enforces all business rules itself: authentication, ownership and creator permissions.
- **Supabase RLS and the privilege revocations** do not implement those rules. They close a different door: Supabase's auto-generated Data API (PostgREST), which would otherwise let the `anon` and `authenticated` roles reach the tables directly, bypassing Django. With RLS enabled, no policies defined and privileges revoked, those Data API roles cannot read or change the data. Privileged database roles, such as the owner role the application connects with, or Supabase administrative access, can still access the database directly, so database credentials must be kept secret.

> This project applies sensible security practices for an assignment-scale backend. It has not been independently audited. It is **not** claimed to be production-ready or compliant with healthcare regulations such as HIPAA.

---

## Design Decisions and Limitations

### Design decisions

- **Django REST Framework**: mature, well documented, and provides serializers, viewsets, permissions, pagination, throttling and exception handling out of the box. That keeps the code small and conventional.
- **PostgreSQL**: required by the assignment. It also provides the relational integrity this domain needs: foreign keys, unique and check constraints, and transactions.
- **JWT**: token-based authentication suited to API clients. No server-side session storage is needed, and short-lived access tokens are paired with refresh tokens. The implementation is not fully stateless, though: on each request Simple JWT loads the user from the database and rejects inactive accounts.
- **Private patient records**: patient data is personal health information, so each user sees only the patients they created.
- **Shared doctors, creator-only editing**: a doctor directory is useful to everyone, so all authenticated users can read it and assign any doctor. Only the creator may change or remove a record, so other users cannot tamper with it.
- **Mapping ownership follows patient ownership**: a mapping is information about a patient's care, so it is visible to and removable by the patient's owner only. Ownership is derived through `patient.owner`, not duplicated.
- **Database constraints as well as serializer validation**: serializer checks give clear error messages, but they cannot prevent race conditions (two simultaneous identical requests) or writes that bypass the API. The database constraints are the final guarantee, and a concurrency test verifies this.

### Limitations

- **Backend only.** No frontend is included; none is required by the assignment.
- **No account-deletion endpoint.** Users can only be removed through the Django admin or shell, so test runs leave fictional accounts behind.
- **Remote database latency.** With Supabase, each request takes roughly 1-5 seconds locally, and the full test suite takes about 14 minutes. The local Docker PostgreSQL is much faster.
- **Rate limiting uses local-memory cache.** Throttle counters live in each process's memory (`LocMemCache`). They are not shared between multiple workers or servers and reset on restart. A multi-worker production deployment would need a shared cache such as Redis.
- **Duplicate registration message inconsistency.** Registering an email that exactly matches an existing one returns `user with this email already exists.` (Django's model-level message). An email that differs only in letter case returns `A user with this email already exists.` Both are 400 errors under `errors.email`.
- **Documentation assets need internet access.** Swagger UI and ReDoc load from a CDN.

---

## Assignment Requirements Checklist

| Requirement | Status |
|---|---|
| Django + Django REST Framework backend | ✅ |
| PostgreSQL database (Supabase; local Docker option) | ✅ |
| Django ORM for all database models | ✅ |
| JWT authentication (Simple JWT) | ✅ |
| `POST /api/auth/register/`: register with name, email, password | ✅ |
| `POST /api/auth/login/`: login returning JWT tokens | ✅ |
| `POST /api/patients/`: add a patient (authenticated) | ✅ |
| `GET /api/patients/`: list the user's patients | ✅ |
| `GET /api/patients/<id>/`: patient details | ✅ |
| `PUT /api/patients/<id>/`: update a patient | ✅ |
| `DELETE /api/patients/<id>/`: delete a patient | ✅ |
| `POST /api/doctors/`: add a doctor (authenticated) | ✅ |
| `GET /api/doctors/`: list all doctors | ✅ |
| `GET /api/doctors/<id>/`: doctor details | ✅ |
| `PUT /api/doctors/<id>/`: update a doctor | ✅ |
| `DELETE /api/doctors/<id>/`: delete a doctor | ✅ |
| `POST /api/mappings/`: assign a doctor to a patient | ✅ |
| `GET /api/mappings/`: list all mappings | ✅ |
| `GET /api/mappings/<patient_id>/`: doctors assigned to a patient | ✅ |
| `DELETE /api/mappings/<id>/`: remove a doctor from a patient | ✅ |
| Validation and error handling | ✅ Serializer validation, database constraints, standardized error responses |
| Environment variables for sensitive configuration | ✅ `.env` with `.env.example` template |
| API testing | ✅ 122 Django tests; Postman collection (52 requests, 158 assertions, 0 failures) |
| API documentation | ✅ Swagger UI, ReDoc, OpenAPI schema |

---

## Author

**Beesetti Suryakala**

Project: WhatBytes Backend Developer Internship Assignment

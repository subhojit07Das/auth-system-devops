# Auth System

A user authentication system built with **FastAPI** and **PostgreSQL**. It has signup, email verification, login, password reset, a protected dashboard, and automated tests. It has both a JSON API and HTML pages.

## Features

- Signup with email verification (the account cannot log in until the email is verified)
- Login with JWT tokens (API) and an HttpOnly cookie (web pages)
- Forgot password and reset password by email
- Protected routes: `/auth/me` (API) and `/dashboard` (page)
- Automated tests with pytest, using a throwaway in-memory database

## Security

- Passwords are hashed with **Argon2**. Plain passwords are never stored.
- Three kinds of tokens (`access`, `verify`, `reset`). Each has a `type` label, so one kind cannot be used as another.
- Login gives the same error for a wrong email and a wrong password. The forgot-password page gives the same answer for every email. This stops attackers from finding out which emails are registered.
- Reset links expire after 30 minutes and work only once. A fingerprint of the current password hash is stored inside the token, so changing the password kills the old link.
- The login cookie is `HttpOnly` and `SameSite=Lax`.
- Secrets live in `.env`, which is never committed.

## Tech stack

Python, FastAPI, SQLAlchemy 2, PostgreSQL, Pydantic, PyJWT, argon2-cffi, Jinja2, pytest, Mailpit (for local email testing)

## Project structure

```
auth-system/
├── app/
│   ├── api/          JSON routes (auth.py) and the token guard (deps.py)
│   ├── core/         settings (config.py) and security (security.py)
│   ├── db/           database engine and session
│   ├── models/       database tables
│   ├── schemas/      shapes of data going in and out
│   ├── services/     business logic and email sending
│   ├── static/       CSS
│   ├── templates/    HTML pages
│   ├── web/          routes that show the pages
│   └── main.py       app entry point
├── tests/            pytest tests
├── create_tables.py  creates the database tables
├── requirements.txt
└── .env.example
```

## Getting started

### 1. Clone and create a virtual environment

```bash
git clone <your-repo-url>
cd auth-system
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Create the PostgreSQL database

```sql
CREATE USER auth_user WITH PASSWORD 'choose_a_password';
CREATE DATABASE auth_db OWNER auth_user;
```

### 3. Create your `.env` file

Copy `.env.example` to `.env` and fill in the values:

```bash
cp .env.example .env
```

Make a secret key with:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

### 4. Create the tables

```bash
python create_tables.py
```

### 5. Start Mailpit (a fake mail server for local testing)

```bash
docker run -d --name mailpit -p 8025:8025 -p 1025:1025 axllent/mailpit
```

Open http://localhost:8025 to read the emails the app sends.

### 6. Run the app

```bash
uvicorn app.main:app --reload
```

- Pages: http://127.0.0.1:8000/
- API docs: http://127.0.0.1:8000/docs

## Routes

**Pages**

| Route | What it does |
|---|---|
| `/` | Login page |
| `/signup` | Signup page |
| `/verify?token=...` | Email verification link |
| `/dashboard` | Account details (needs login) |
| `/forgot-password` | Ask for a reset link |
| `/reset-password?token=...` | Choose a new password |

**API**

| Route | What it does |
|---|---|
| `POST /auth/signup` | Create an account |
| `GET /auth/verify?token=...` | Verify an email |
| `POST /auth/login` | Get an access token |
| `GET /auth/me` | Current user (needs a Bearer token) |
| `GET /health` | Health check |

## Running the tests

```bash
python -m pytest -v
```

The tests use an in-memory SQLite database and fake email functions. They never touch your real data and never send real email.

## Roadmap

- Docker and docker-compose (app, PostgreSQL, Mailpit)
- CI/CD pipeline that runs the tests on every push
- Resend verification email
- Refresh tokens
# AURA — Adaptive Unified Resume-Driven Assessment

AURA is an interview-practice platform built for students and academic teams. It combines resume-informed preparation, AI-assisted interview practice, coding exercises, and institution-scoped mentoring in a Windows desktop application backed by a FastAPI service.

> **Desktop application:** Tauri 2 + React + TypeScript
> **Backend:** FastAPI/Express + PostgreSQL or compatible MongoDB

## What AURA does

### Candidate practice

- Create an account, sign in, and complete email verification or password recovery when those services are configured.
- Upload a PDF or DOCX resume for text extraction and resume-grounded role, strength, and improvement insights. Resume files are processed for the request; the application’s interview history stores practice records rather than a resume-file library.
- Start standard or adaptive interview practice, answer one question at a time, and review feedback on relevance, evidence, and completeness.
- Pause and resume interview sessions and revisit saved practice history.
- Practice coding questions. The desktop client includes an in-browser Web Worker runner for Python (Pyodide) and JavaScript; configured coding-interview submissions can use the Judge0 API.
- Use optional speech playback and browser speech recognition for voice practice. Speech support depends on the browser and operating system; AURA does not upload or save voice recordings through this feature.
- Ask the resume companion for guidance grounded in the resume analysis currently in the screen.

### Academic workspaces

- College administrators manage college-scoped users, sections, faculty invitations, assignments, and reports.
- Faculty access is limited to assigned students, sections, and interviews.
- Platform-owner functions manage college workspaces and license information.

Access to these areas is authorized by the backend using roles, ownership checks, and college boundaries. AI output is practice guidance, not a hiring decision or a validated assessment.

## Architecture

```text
Tauri desktop client (React / TypeScript)
        │ HTTPS, JSON API, bearer token
        ▼
FastAPI service (/api/v1)
   ├── PostgreSQL — users, colleges, interviews, answers, coding submissions
   ├── Gemini API — resume insights, questions, answer coaching
   ├── Email provider — verification and password-reset messages (when enabled)
   ├── Redis-compatible TLS store — shared production rate limits (when configured)
   ├── Judge0 — optional remote coding execution
   └── Sentry — optional error telemetry
```

The desktop client’s local Python/JavaScript runner and the optional Judge0 path have different execution environments. Do not treat the local runner as a secure server-side sandbox.

## Repository layout

```text
backend/                 FastAPI application, migrations, and backend tests
frontend/                React + TypeScript + Vite desktop UI
frontend/src-tauri/       Tauri 2 desktop shell and updater configuration
.github/workflows/        Backend, frontend, Azure, and desktop release workflows
.env.example              Backend environment-variable template
```

## Run locally

### Prerequisites

- Python 3.12
- Node.js 24 and npm
- PostgreSQL 16 or compatible PostgreSQL or compatible MongoDB
- Rust stable and the Windows build tools required by Tauri, if building the desktop shell
- A Gemini API key for AI features; email, Redis, Sentry, and Judge0 credentials are optional for development

### 1. Configure the backend

From the repository root in PowerShell:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and set `DATABASE_URL` to a local PostgreSQL database and `JWT_SECRET_KEY` to a strong, randomly generated development secret. Add a Gemini key if you want to exercise AI features. Keep `.env` private; it is ignored by Git.

Then start the API:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

The API listens at `http://127.0.0.1:8000`. Check `http://127.0.0.1:8000/health`; a healthy response requires a working database connection. Interactive API documentation is available at `http://127.0.0.1:8000/docs` in development. API documentation routes are disabled in production mode.

### 2. Start the desktop client

Open a second PowerShell window:

```powershell
cd frontend
Copy-Item .env.example .env
npm ci
npx tauri dev
```

The frontend defaults to the local API at `http://127.0.0.1:8000`. To use another backend, set `VITE_API_BASE_URL` in `frontend/.env` to its origin and add the matching desktop origin to the backend’s `CORS_ORIGINS`. Frontend environment values are bundled into the application and are **not secrets**.

To check the frontend without launching the desktop shell:

```powershell
npm run lint
npm run build
```

To create a desktop build after the required Rust and Windows build tools are installed:

```powershell
npx tauri build
```

## Configuration reference

Backend settings are documented by `.env.example`. Common settings include:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL connection used by the API and Alembic migrations |
| `JWT_SECRET_KEY` | Secret used to sign authentication tokens; use a unique secret per environment |
| `AURA_ENVIRONMENT` | Set to `production` for production security and provider checks |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Gemini access for resume and interview features |
| `EMAIL_OTP_REQUIRED` and `BREVO_API_KEY` or `SMTP_*` | Configure email verification and password-reset delivery |
| `RATE_LIMIT_STORAGE_URI` | Rate-limit storage; production setup requires a TLS Redis-compatible URL |
| `CORS_ORIGINS` | Comma-separated exact origins permitted to call the API |
| `JUDGE0_BASE_URL`, `JUDGE0_AUTH_TOKEN` | Optional Judge0 coding execution service |
| `SENTRY_DSN` | Optional backend error telemetry |

Never commit `.env` files, database URLs, passwords, API keys, publish profiles, or production tokens. Configure production secrets in the hosting platform or GitHub Actions secrets. The desktop client may contain a public API origin, but must never contain provider credentials.

## Database and migrations

Database schema changes are managed with Alembic. Apply migrations from the `backend` directory:

```powershell
alembic upgrade head
```

Review migration scripts before applying them to an existing production database. Back up production data and verify the resulting schema before directing users to a deployment.

## Tests and CI

Run the backend suite from `backend` with a PostgreSQL test database configured through `TEST_DATABASE_URL` (or the documented test environment):

```powershell
cd backend
py -3.12 -m pip install -r requirements.txt
alembic upgrade head
pytest -q
```

The GitHub Actions workflows define the repository’s automated checks:

- `backend-tests.yml` provisions PostgreSQL, applies migrations, and runs pytest.
- `frontend-ci.yml` installs locked npm dependencies, runs ESLint, and builds the frontend.
- `azure-backend.yml` deploys the backend to Azure App Service using GitHub OIDC when its Azure identity, repository secrets, and app-name variable are configured.
- `desktop-release.yml` builds and publishes a Windows desktop release for a version tag or manual workflow run; signing/updater settings must be configured for the workflow.

A workflow file describes automation; it does not, by itself, confirm that a current run passed or that a live service is healthy. Check the latest GitHub Actions run and the deployed `/health` endpoint for the release you intend to use.

## Deployment notes

The repository contains a Render demo blueprint and an Azure App Service workflow. The Render blueprint explicitly warns that its free PostgreSQL database expires after 30 days; it is for demos, not persistent production data. Azure deployment needs a PostgreSQL database, production secrets, correct CORS origins, and the GitHub OIDC configuration. Optional integrations are only available when their provider settings are configured.

Do not remove an existing service or database during a migration until data has been copied and the target deployment has been verified. Keep a tested rollback path and avoid writing to two independent databases during cutover.

## Security and privacy notes

- Enforce permissions on the API; hiding a desktop screen is not an access control.
- Use HTTPS and TLS-enabled database and Redis connections in production.
- Restrict database firewall rules and service identities to the minimum required access.
- Keep secrets out of source control, issue reports, logs, and screenshots.
- Resume content sent for analysis and answers sent for AI feedback may be processed by configured external AI services. Follow the applicable provider terms and publish a clear privacy notice before collecting real student data.
- Review telemetry configuration and data retention before enabling Sentry or other monitoring in a student environment.
- Code execution is a security-sensitive feature. Use only a properly configured isolated execution service for untrusted submissions; the browser worker runs on the user’s own machine.

## License and academic use

This repository is an academic project. No open-source license is declared in the repository at the time this README was prepared. Obtain the project owner’s permission before redistributing or reusing the source outside the intended academic context.

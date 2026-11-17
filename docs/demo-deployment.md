# AURA demo deployment

The repository includes a Render Blueprint at `render.yaml` for a low-cost
demonstration deployment in Singapore. It creates the FastAPI service and its
PostgreSQL database, applies Alembic migrations at startup, and exposes the
database-backed `/health` endpoint.

## Create the demo services

1. Push this repository to GitHub.
2. In Render, create a new Blueprint and select the AURA repository.
3. Review the services before confirming creation. The Blueprint selects Free
   plans and generates a JWT secret; it does not contain API keys.
4. Provide `GEMINI_API_KEY` when Render prompts for the secret.
5. Set `RATE_LIMIT_STORAGE_URI` to a managed Redis TLS connection URL beginning
   with `rediss://`. Production startup intentionally fails without shared TLS
   storage so rate limits work across service instances and restarts.
6. Configure email verification with Brevo's HTTPS API: set `BREVO_API_KEY`
   to a Brevo API key and `SMTP_FROM_EMAIL` to a verified sender address.
   The API key is separate from the Brevo SMTP key. This uses HTTPS and works
   on Render Free, which blocks outbound SMTP ports. Enter credentials only in
   Render's environment settings; never commit them. SMTP settings remain
   available as a fallback for hosts that allow outbound SMTP. With
   `EMAIL_OTP_REQUIRED=true`, candidate registration cannot complete until mail
   delivery is configured.
7. Provide `JUDGE0_BASE_URL` only after Judge0 has a public HTTPS endpoint.
   Provide `JUDGE0_AUTH_TOKEN` if that Judge0 deployment requires one.
8. Wait for the deploy and automatic Alembic migration to finish, then open
   `https://<service>.onrender.com/health`.
   A healthy response includes `"database":"connected"`.

Production PostgreSQL connections are forced to use TLS by the backend. Local
development URLs remain unchanged.

## Point the desktop app at the hosted API

In `frontend`, copy `.env.example` to `.env` and set
`VITE_API_BASE_URL=https://<service>.onrender.com`. Rebuild the MSI after setting
this value. Vite embeds the API origin into the desktop bundle at build time.

## Demo-only limits

Render Free web services can spin down after inactivity, so the first request
may be slow. Free Render Postgres expires 30 days after creation. Export the
database or upgrade it before that date if the demo needs to retain candidate
records. These free plans are for demos and previews, not production use.

The coding interview stage needs a separately hosted Judge0 service reachable
from Render. The WSL `judge0.internal` address only works locally and must not
be used as the hosted `JUDGE0_BASE_URL`.

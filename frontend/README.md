# AURA Desktop Frontend

The desktop app connects to the AURA FastAPI backend. During local development,
the frontend defaults to `http://127.0.0.1:8000`.

To use a different backend, copy `.env.example` to `.env` and set
`VITE_API_BASE_URL` to the backend origin. For a release build, set this to the
deployed HTTPS API origin before running the Tauri build command. This value is
public app configuration, so do not put API keys, passwords, or other secrets in
it.

The backend must also allow the desktop app origin in `CORS_ORIGINS`.

# AURA Azure Migration

This migration keeps the current Render API and database intact until Azure has been deployed, populated, and verified. Do not delete or downgrade Render during the migration.

## Azure resources to create

Create these in the same nearby region where possible:

1. **Azure App Service (Linux)** using Python 3.12 and a plan with Always On (Basic B1 or higher). The Free/Shared tiers are not suitable for an always-available API.
2. **Azure Database for PostgreSQL Flexible Server** with TLS required and a database/user dedicated to AURA.
3. **A TLS Redis endpoint** for production rate limiting. AURA fails startup in production unless `RATE_LIMIT_STORAGE_URI` is a `rediss://` URL. Do not use `memory://` or an unencrypted public Redis URL.

Check the student subscription balance and the current regional prices before creating paid resources. Keep the database and App Service in the same region when possible to reduce latency and data-transfer cost.

## App Service setup

Set the App Service runtime to Python 3.12 on Linux. Configure these application settings in the Azure portal (Configuration → Application settings):

| Setting | Value |
| --- | --- |
| `AURA_ENVIRONMENT` | `production` |
| `SCM_DO_BUILD_DURING_DEPLOYMENT` | `true` |
| `DATABASE_URL` | Azure PostgreSQL connection URL using `postgresql://...`; URL-encode special characters in the password. |
| `JWT_SECRET_KEY` | A newly generated, long random secret. This is separate from the Render key. |
| `JWT_ALGORITHM` | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` |
| `RATE_LIMIT_STORAGE_URI` | The TLS Redis `rediss://` URL. Keep its password private. |
| `CORS_ORIGINS` | `http://tauri.localhost` (include any other exact origins needed by your client, comma-separated). |
| `GEMINI_API_KEY` | Existing Gemini key, entered as an Azure secret setting. |
| `GEMINI_MODEL` | Use the same model currently configured on Render. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL` | Copy the current verified mail-provider configuration if password reset/OTP email is enabled. `SMTP_USE_SSL` is optional (defaults to `false`). |
| `SENTRY_DSN` | Existing backend Sentry DSN, if configured. |
| `JUDGE0_BASE_URL`, `JUDGE0_AUTH_TOKEN` | Existing Judge0 settings if code-execution questions are enabled. |

Use the App Service startup command `bash /home/site/wwwroot/start.sh`. It applies the existing Alembic migrations before starting FastAPI. The `/health` endpoint checks both the API and database connection.

Do not paste any connection string, key, client secret, or publish profile into chat, source files, or screenshots. Use Azure's secret app settings and GitHub Actions repository secrets.

## GitHub deployment setup

The workflow uses GitHub OpenID Connect (OIDC), so it does not need App Service basic publishing authentication or a publish-profile password.

1. In Microsoft Entra ID → App registrations, create a single-tenant app registration for GitHub deployment.
2. On that app registration, add a federated credential for the GitHub Actions **branch** identity. Use repository `shailove01/AURA---Adaptive-Unified-Resume-Driven-Assessment` and branch `master`; don't use an environment subject unless the workflow is changed to use that environment.
3. In the Azure portal, open the `aura-api` Web App → Access control (IAM) and grant the app registration's service principal the **Website Contributor** role scoped to this Web App only.
4. In GitHub → AURA repository → Settings → Secrets and variables → Actions, add secrets `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, and `AZURE_SUBSCRIPTION_ID` from the app registration and Azure subscription.
5. Add the repository variable `AZURE_WEBAPP_NAME` with value `aura-api`.

Then run **Deploy AURA backend to Azure** from GitHub → Actions → the workflow → Run workflow. This workflow is manual by design; it will not deploy until the federated credential, app-scoped role assignment, and GitHub secrets are ready.

## Database move and cutover

1. Deploy the backend to Azure and verify `https://<app-name>.azurewebsites.net/health` reports `healthy` and `connected`.
2. Create a fresh Render PostgreSQL dump with `pg_dump` and restore it to Azure PostgreSQL. Keep both endpoints private; do not put credentials in command history or chat. Confirm table and row counts, including the platform owner, before testing sign-in.
3. Verify owner and candidate sign-in, password reset/OTP email, resume insights, interview generation, answer evaluation, rate limits, and `/health` against Azure.
4. At cutover, briefly stop writes to the Render database, take and restore a final dump, and verify the latest records in Azure. This avoids users writing to two independent databases.
5. Only after Azure is confirmed, change the frontend production API URL, the `App.tsx` fallback, and the desktop release workflow URL; increase the Tauri version and publish a new desktop release. Keep Render available as rollback until the Azure build has been installed and verified.

Current release remains on Render until steps 1–4 are complete. The frontend URL and release workflow are intentionally unchanged in this preparation commit.

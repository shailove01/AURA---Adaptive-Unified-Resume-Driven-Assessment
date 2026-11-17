# Create the first platform owner on Render

Render uses its own PostgreSQL database. A local AURA account does not
automatically exist in the Render database, so the first platform owner must
be provisioned there once.

## Before you start

1. Confirm `aura-api-demo` is deployed successfully and its health endpoint
   reports that the database is connected.
2. Confirm the Render database migrations are at the latest revision. The
   production migrations must be applied before the owner bootstrap command.
3. In Render, open `aura-db-demo` and copy its **External Database URL**. Keep
   it private. Do not paste it into chat, source code, or a committed `.env`.
4. In a PowerShell window opened in `AURA\backend`, enter the URL through a
   hidden prompt. It is kept only in that PowerShell process:

   ```powershell
   $secureUrl = Read-Host "Render External Database URL" -AsSecureString
   $urlPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureUrl)
   try {
       $env:DATABASE_URL = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($urlPointer)
   } finally {
       [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($urlPointer)
   }
   $env:AURA_ENVIRONMENT = "production"
   ```

5. Run the one-time bootstrap command, replacing the email and name:

   ```powershell
   python -m app.admin.bootstrap_owner owner@example.edu --name "AURA Platform Owner"
   ```

6. The command prints the database address with its password hidden and asks
   for the exact confirmation `CREATE OWNER`. Check that it is the Render
   production database before confirming. Enter and confirm the new password
   when prompted; it is not included in the command or shell history.
7. Sign in to the deployed AURA app using this owner email and password. Set the
   owner recovery code when prompted, and store it securely.
8. Close the PowerShell window when finished so its temporary database URL is
   removed from the session.

The command refuses to proceed if any platform owner already exists. If the
email already belongs to a regular candidate or faculty account, it refuses to
promote that account. A pre-existing administrator account can be promoted, but
its password is reset to the new password entered at the prompt.

This is an initial provisioning action and should only be run by the AURA
operator against the intended production database. Do not expose the external
database URL or owner password.

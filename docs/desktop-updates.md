# AURA desktop updates

AURA checks for updates from a separate public GitHub releases repository. The
application source stays in the existing AURA repository; the public repository
contains only installers, signatures, and `latest.json`.

The workflow expects the public repository to be named
`shailove01/AURA-Desktop-Releases`. Create it as a public repository with a
README on its `main` branch before publishing the first update. Release tags
point to that harmless README commit; the app source remains in the private
AURA repository.

## One-time signing setup

Run this in PowerShell from the `frontend` folder and choose a strong key
password when prompted:

```powershell
npx tauri signer generate -w "$env:USERPROFILE\.tauri\aura-updater.key"
```

Keep the generated private key file and its password in a secure password
manager or encrypted backup. Never commit the private key or send it in chat.
The command also prints a public key; it is safe to store that public key in
GitHub.

In the private AURA source repository, configure:

- **Repository variable** `TAURI_UPDATER_PUBLIC_KEY`: the complete public key
  printed by the signer command.
- **Repository secret** `TAURI_SIGNING_PRIVATE_KEY`: the private key file's
  full contents.
- **Repository secret** `TAURI_SIGNING_PRIVATE_KEY_PASSWORD`: the key password.
- **Repository secret** `AURA_RELEASES_TOKEN`: a fine-grained GitHub token with
  `Contents: Read and write` access to `shailove01/AURA-Desktop-Releases`.

Do not place these values in `.env`, source code, or workflow YAML. The release
token is used only by the publishing step; the source checkout uses GitHub's
normal workflow token.

## First release and later updates

The first updater-capable release is version `0.2.0`. After creating the public
releases repository and configuring the variable and secrets, commit and push
the updater changes. Then create and push the matching tag:

```powershell
git tag v0.2.0
git push origin v0.2.0
```

GitHub Actions builds the Windows MSI and NSIS installers, signs update
artifacts, and publishes those files plus `latest.json` to the public releases
repository. Existing `0.1.0` installations cannot use in-app updates because
they were built before the updater was included; install `0.2.0` once manually.

For each later release, increase the version in `frontend/src-tauri/tauri.conf.json`,
`frontend/src-tauri/Cargo.toml`, and `frontend/package.json`, commit the change,
then push a matching tag such as `v0.2.1`. Do not reuse an existing version or
tag. The updater verifies downloaded artifacts with the embedded public key.

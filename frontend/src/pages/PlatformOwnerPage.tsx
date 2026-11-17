import { useEffect, useState, type FormEvent } from 'react'

type College = {
  id: string
  name: string
  slug: string
  admin_email: string | null
  is_legacy: boolean
  is_suspended: boolean
  license_status: string
  starts_at: string | null
  expires_at: string | null
  activation_claimed: boolean | null
  activation_key?: string
  user_count: number
  interview_count: number
  can_delete: boolean
}

type PlatformOwnerPageProps = {
  accessToken: string
  fullName: string
  email: string
  apiBaseUrl: string
  onLogout: () => void
  onEmailChanged: (email: string) => void
}

async function fetchColleges(apiBaseUrl: string, accessToken: string, signal?: AbortSignal) {
  const response = await fetch(`${apiBaseUrl}/api/v1/owner/colleges`, {
    headers: { Authorization: `Bearer ${accessToken}` },
    signal,
  })
  if (!response.ok) throw new Error(await readError(response, 'Could not load colleges.'))
  return await response.json() as College[]
}

function dateLabel(value: string | null) {
  if (!value) return 'No license date'
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value))
}

async function readError(response: Response, fallback: string) {
  try {
    const result: { detail?: string } = await response.json()
    return result.detail ?? fallback
  } catch {
    return fallback
  }
}

export function PlatformOwnerPage({
  accessToken,
  fullName,
  email,
  apiBaseUrl,
  onLogout,
  onEmailChanged,
}: PlatformOwnerPageProps) {
  const [colleges, setColleges] = useState<College[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [credentialError, setCredentialError] = useState('')
  const [credentialNotice, setCredentialNotice] = useState('')
  const [activationKey, setActivationKey] = useState('')
  const [confirmRevokeId, setConfirmRevokeId] = useState('')
  const [confirmDeleteId, setConfirmDeleteId] = useState('')
  const [deleteConfirmation, setDeleteConfirmation] = useState('')
  const [deleteCurrentPassword, setDeleteCurrentPassword] = useState('')
  const [name, setName] = useState('')
  const [slug, setSlug] = useState('')
  const [adminEmail, setAdminEmail] = useState('')
  const [durationDays, setDurationDays] = useState('365')
  const [extendDays, setExtendDays] = useState<Record<string, string>>({})
  const [currentPassword, setCurrentPassword] = useState('')
  const [newEmail, setNewEmail] = useState('')
  const [confirmEmail, setConfirmEmail] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [recoveryConfigured, setRecoveryConfigured] = useState<boolean | null>(null)
  const [recoveryStatusError, setRecoveryStatusError] = useState('')
  const [recoveryCode, setRecoveryCode] = useState('')
  const [confirmRecoveryCode, setConfirmRecoveryCode] = useState('')
  const [recoverySaving, setRecoverySaving] = useState(false)
  const [recoverySetupError, setRecoverySetupError] = useState('')

  async function loadColleges(signal?: AbortSignal) {
    setIsLoading(true)
    setError('')
    try {
      setColleges(await fetchColleges(apiBaseUrl, accessToken, signal))
    } catch (loadError) {
      if (signal?.aborted) return
      setError(loadError instanceof Error ? loadError.message : 'Could not load colleges.')
    } finally {
      if (!signal?.aborted) setIsLoading(false)
    }
  }

  useEffect(() => {
    const controller = new AbortController()
    async function loadInitialColleges() {
      try {
        setColleges(await fetchColleges(apiBaseUrl, accessToken, controller.signal))
      } catch (loadError) {
        if (!controller.signal.aborted) {
          setError(loadError instanceof Error ? loadError.message : 'Could not load colleges.')
        }
      } finally {
        if (!controller.signal.aborted) setIsLoading(false)
      }
    }
    void loadInitialColleges()
    return () => controller.abort()
  }, [accessToken, apiBaseUrl])

  useEffect(() => {
    const controller = new AbortController()
    async function loadRecoveryStatus() {
      setRecoveryStatusError('')
      try {
        const response = await fetch(`${apiBaseUrl}/api/v1/owner/recovery-status`, {
          headers: { Authorization: `Bearer ${accessToken}` },
          signal: controller.signal,
        })
        if (!response.ok) throw new Error(await readError(response, 'Could not check owner recovery setup.'))
        const result: { is_configured?: boolean } = await response.json()
        if (typeof result.is_configured !== 'boolean') throw new Error('Owner recovery status was incomplete.')
        setRecoveryConfigured(result.is_configured)
      } catch (statusError) {
        if (!controller.signal.aborted) {
          setRecoveryStatusError(statusError instanceof Error ? statusError.message : 'Could not check owner recovery setup.')
        }
      }
    }
    void loadRecoveryStatus()
    return () => controller.abort()
  }, [accessToken, apiBaseUrl])

  function updateSlug(value: string) {
    setSlug(value.toLowerCase().trim().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''))
  }

  async function handleCreateCollege(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (isSaving) return
    setIsSaving(true)
    setError('')
    setNotice('')
    setActivationKey('')
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/owner/colleges`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${accessToken}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          name: name.trim(),
          slug,
          admin_email: adminEmail.trim(),
          duration_days: Number(durationDays),
        }),
      })
      if (!response.ok) throw new Error(await readError(response, 'Could not create the college.'))
      const created: College = await response.json()
      setActivationKey(created.activation_key ?? '')
      setName('')
      setSlug('')
      setAdminEmail('')
      setDurationDays('365')
      setNotice(`${created.name} is ready. Copy its activation key now.`)
      await loadColleges()
    } catch (createError) {
      setError(createError instanceof Error ? createError.message : 'Could not create the college.')
    } finally {
      setIsSaving(false)
    }
  }

  async function handleDeleteCollege(college: College) {
    if (
      college.is_legacy
      || deleteConfirmation.trim() !== college.name
      || !deleteCurrentPassword
      || isSaving
    ) return
    setIsSaving(true)
    setError('')
    setNotice('')
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/owner/colleges/${college.id}`, {
        method: 'DELETE',
        headers: {
          Authorization: `Bearer ${accessToken}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          confirm_name: deleteConfirmation.trim(),
          current_password: deleteCurrentPassword,
        }),
      })
      if (!response.ok) throw new Error(await readError(response, 'Could not delete this college.'))
      setColleges((current) => current.filter((item) => item.id !== college.id))
      setNotice(`${college.name}, its accounts, interview data, sections, and activation keys were permanently deleted.`)
      setConfirmDeleteId('')
      setDeleteConfirmation('')
      setDeleteCurrentPassword('')
    } catch (deleteError) {
      setError(deleteError instanceof Error ? deleteError.message : 'Could not delete this college.')
    } finally {
      setIsSaving(false)
    }
  }

  async function handleSetRecoveryCode(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (recoverySaving) return
    setRecoverySetupError('')
    if (recoveryCode.trim().length < 7 || recoveryCode.trim().length > 16) {
      setRecoverySetupError('Choose a recovery code with 7 to 16 characters.')
      return
    }
    if (recoveryCode !== confirmRecoveryCode) {
      setRecoverySetupError('The recovery phrases do not match.')
      return
    }

    setRecoverySaving(true)
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/owner/recovery-code`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${accessToken}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ recovery_code: recoveryCode.trim() }),
      })
      if (!response.ok) throw new Error(await readError(response, 'Could not save the owner recovery code.'))
      setRecoveryConfigured(true)
      setRecoveryCode('')
      setConfirmRecoveryCode('')
      setCredentialNotice('Recovery code saved. Store it somewhere private; AURA will never show it again.')
    } catch (saveError) {
      setRecoverySetupError(saveError instanceof Error ? saveError.message : 'Could not save the owner recovery code.')
    } finally {
      setRecoverySaving(false)
    }
  }

  async function updateCollege(id: string, path: string, method: 'PATCH' | 'POST', body?: object) {
    if (isSaving) return
    setIsSaving(true)
    setError('')
    setNotice('')
    setActivationKey('')
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/owner/colleges/${id}/${path}`, {
        method,
        headers: {
          Authorization: `Bearer ${accessToken}`,
          ...(body ? { 'Content-Type': 'application/json' } : {}),
        },
        ...(body ? { body: JSON.stringify(body) } : {}),
      })
      if (!response.ok) throw new Error(await readError(response, 'Could not update college access.'))
      const updated: College = await response.json()
      if (updated.activation_key) {
        setActivationKey(updated.activation_key)
        setNotice('A new activation key was created. Copy it now; it will not be shown again.')
      } else {
        setNotice(`${updated.name} access updated.`)
      }
      setConfirmRevokeId('')
      await loadColleges()
    } catch (updateError) {
      setError(updateError instanceof Error ? updateError.message : 'Could not update college access.')
    } finally {
      setIsSaving(false)
    }
  }

  async function copyActivationKey() {
    try {
      await navigator.clipboard.writeText(activationKey)
      setNotice('Activation key copied. Share it only with the assigned college admin.')
    } catch {
      setNotice('Select and copy the activation key, then share it only with the assigned college admin.')
    }
  }

  async function handleUpdateCredentials(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (isSaving) return
    setCredentialError('')
    setCredentialNotice('')

    const requestedEmail = newEmail.trim()
    if (!requestedEmail && !newPassword) {
      setCredentialError('Enter a new email or a new password to continue.')
      return
    }
    if (requestedEmail.toLowerCase() !== confirmEmail.trim().toLowerCase()) {
      setCredentialError('The email addresses do not match.')
      return
    }
    if (newPassword !== confirmPassword) {
      setCredentialError('The new passwords do not match.')
      return
    }

    setIsSaving(true)
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/auth/me/credentials`, {
        method: 'PATCH',
        headers: {
          Authorization: `Bearer ${accessToken}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          current_password: currentPassword,
          ...(requestedEmail ? { new_email: requestedEmail } : {}),
          ...(newPassword ? { new_password: newPassword } : {}),
        }),
      })
      if (!response.ok) throw new Error(await readError(response, 'Could not update sign-in details.'))
      const updated: { email?: string } = await response.json()
      if (!updated.email) throw new Error('The account update response was incomplete. Please sign in again to verify it.')
      onEmailChanged(updated.email)
      setCurrentPassword('')
      setNewEmail('')
      setConfirmEmail('')
      setNewPassword('')
      setConfirmPassword('')
      setCredentialNotice('Sign-in details updated. Use the new details next time you log in.')
    } catch (updateError) {
      setCredentialError(updateError instanceof Error ? updateError.message : 'Could not update sign-in details.')
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <section className="owner-workspace" aria-labelledby="owner-heading">
      <div className="owner-heading-row">
        <div>
          <p className="eyebrow">AURA PLATFORM</p>
          <h1 id="owner-heading">College access</h1>
          <p className="owner-subtitle">Welcome, {fullName}. Create workspaces and manage their access.</p>
        </div>
        <button type="button" className="secondary-button" onClick={onLogout}>Log out</button>
      </div>

      <form className="owner-credentials-form" onSubmit={(event) => void handleUpdateCredentials(event)}>
        <div className="owner-section-heading">
          <div>
            <h2>Owner sign-in details</h2>
            <p>Current email: <strong>{email}</strong>. Verify your current password before changing either sign-in detail.</p>
          </div>
        </div>
        <div className="owner-form-grid">
          <label>
            New email
            <input type="email" autoComplete="email" maxLength={255} value={newEmail} onChange={(event) => setNewEmail(event.currentTarget.value)} />
          </label>
          <label>
            Confirm new email
            <input type="email" autoComplete="off" maxLength={255} value={confirmEmail} onChange={(event) => setConfirmEmail(event.currentTarget.value)} />
          </label>
          <label>
            New password
            <input type="password" autoComplete="new-password" minLength={8} maxLength={128} value={newPassword} onChange={(event) => setNewPassword(event.currentTarget.value)} />
            <span>Use at least 8 characters. Leave blank to keep the current password.</span>
          </label>
          <label>
            Confirm new password
            <input type="password" autoComplete="new-password" minLength={8} maxLength={128} value={confirmPassword} onChange={(event) => setConfirmPassword(event.currentTarget.value)} />
          </label>
          <label className="owner-current-password">
            Current password
            <input required type="password" autoComplete="current-password" maxLength={128} value={currentPassword} onChange={(event) => setCurrentPassword(event.currentTarget.value)} />
          </label>
        </div>
        <button className="secondary-button" type="submit" disabled={isSaving}>
          {isSaving ? 'Saving…' : 'Update sign-in details'}
        </button>
        {(credentialError || credentialNotice) && (
          <p className={`owner-feedback${credentialError ? ' is-error' : ''}`} role={credentialError ? 'alert' : 'status'}>
            {credentialError || credentialNotice}
          </p>
        )}
      </form>

      <form className="owner-create-form" onSubmit={handleCreateCollege}>
        <div className="owner-section-heading">
          <div>
            <h2>Add a college</h2>
            <p>The admin email is tied to the activation key and cannot be changed during activation.</p>
          </div>
        </div>
        <div className="owner-form-grid">
          <label>
            College name
            <input required minLength={2} maxLength={160} value={name} onChange={(event) => setName(event.currentTarget.value)} autoComplete="organization" />
          </label>
          <label>
            Workspace ID
            <input required minLength={2} maxLength={100} pattern="[a-z0-9]+(-[a-z0-9]+)*" value={slug} onChange={(event) => updateSlug(event.currentTarget.value)} />
            <span>Lowercase letters, numbers, and hyphens.</span>
          </label>
          <label>
            College admin email
            <input required type="email" maxLength={255} value={adminEmail} onChange={(event) => setAdminEmail(event.currentTarget.value)} autoComplete="email" />
          </label>
          <label>
            Access duration
            <span className="owner-duration-input">
              <input required type="number" min={1} max={3650} value={durationDays} onChange={(event) => setDurationDays(event.currentTarget.value)} />
              <span>days</span>
            </span>
          </label>
        </div>
        <button className="primary-button" type="submit" disabled={isSaving}>
          {isSaving ? 'Creating…' : 'Create college and key'}
        </button>
      </form>

      {activationKey && (
        <section className="owner-key-panel" aria-labelledby="activation-key-heading">
          <div>
            <h2 id="activation-key-heading">One-time activation key</h2>
            <p>Copy and deliver this key securely to the designated admin. AURA stores only a hash, so this key cannot be recovered later.</p>
          </div>
          <code>{activationKey}</code>
          <button type="button" className="secondary-button" onClick={() => void copyActivationKey()}>Copy key</button>
        </section>
      )}

      {(error || notice) && (
        <p className={`owner-feedback${error ? ' is-error' : ''}`} role={error ? 'alert' : 'status'}>
          {error || notice}
        </p>
      )}

      <section className="owner-colleges" aria-labelledby="college-list-heading">
        <div className="owner-section-heading">
          <div>
            <h2 id="college-list-heading">Workspaces</h2>
            <p>{colleges.length} {colleges.length === 1 ? 'workspace' : 'workspaces'} on this AURA installation.</p>
          </div>
          <button type="button" className="secondary-button" onClick={() => void loadColleges()} disabled={isLoading || isSaving}>
            {isLoading ? 'Refreshing…' : 'Refresh'}
          </button>
        </div>

        {isLoading && colleges.length === 0 ? (
          <p className="owner-empty-state" role="status">Loading workspace access…</p>
        ) : colleges.length === 0 ? (
          <p className="owner-empty-state">No college workspaces yet. Create one above to begin.</p>
        ) : (
          <div className="owner-college-list">
            {colleges.map((college) => (
              <article className="owner-college-row" key={college.id}>
                <div className="owner-college-main">
                  <div className="owner-college-title">
                    <h3>{college.name}</h3>
                    <span className={`owner-status owner-status-${college.license_status.toLowerCase()}`}>
                      {college.license_status === 'ACTIVE' ? 'Active' : college.license_status.replaceAll('_', ' ').toLowerCase()}
                    </span>
                  </div>
                  <p>{college.admin_email ?? 'No admin email'} <span aria-hidden="true">·</span> {college.slug}</p>
                  <p className={`owner-access-summary${college.is_suspended || college.license_status === 'REVOKED' ? ' is-held' : ''}`}>
                    {college.is_legacy
                      ? 'Existing AURA workspace'
                      : college.is_suspended
                        ? 'All college accounts are on hold immediately'
                        : college.license_status === 'REVOKED'
                          ? 'All college accounts are blocked — license revoked'
                          : college.license_status === 'EXPIRED'
                            ? `Access expired ${dateLabel(college.expires_at)}`
                            : `Access until ${dateLabel(college.expires_at)}`}
                  </p>
                  <p>{college.user_count} accounts · {college.interview_count} interviews</p>
                  {!college.is_legacy && (
                    <p>{college.activation_claimed ? 'Admin key activated' : 'Admin key not yet activated'}</p>
                  )}
                </div>
                {!college.is_legacy && (
                  <div className="owner-college-actions">
                    <label>
                      Extend by
                      <span className="owner-duration-input owner-extend-input">
                        <input
                          aria-label={`Days to extend ${college.name}`}
                          type="number"
                          min={1}
                          max={3650}
                          value={extendDays[college.id] ?? '30'}
                          onChange={(event) => setExtendDays((current) => ({ ...current, [college.id]: event.currentTarget.value }))}
                        />
                        <span>days</span>
                      </span>
                    </label>
                    <button type="button" className="secondary-button" disabled={isSaving} onClick={() => void updateCollege(college.id, 'extend', 'POST', { duration_days: Number(extendDays[college.id] ?? 30) })}>Extend</button>
                    <button
                      type="button"
                      className="secondary-button"
                      disabled={isSaving}
                      onClick={() => void updateCollege(college.id, 'access', 'PATCH', { is_suspended: !college.is_suspended })}
                    >
                      {college.is_suspended ? 'Restore all accounts' : 'Hold all accounts'}
                    </button>
                    {college.license_status === 'REVOKED' ? (
                      <span className="owner-revoke-status" role="status">License already revoked</span>
                    ) : confirmRevokeId === college.id ? (
                      <div className="owner-revoke-confirm" role="group" aria-label={`Confirm license revocation for ${college.name}`}>
                        <span>Revoke this license?</span>
                        <button type="button" className="danger-button" disabled={isSaving} onClick={() => void updateCollege(college.id, 'revoke', 'POST')}>Revoke</button>
                        <button type="button" className="text-button" onClick={() => setConfirmRevokeId('')}>Keep</button>
                      </div>
                    ) : (
                      <button type="button" className="text-button owner-revoke-link" disabled={isSaving} onClick={() => setConfirmRevokeId(college.id)}>Revoke license</button>
                    )}
                    {confirmDeleteId === college.id ? (
                      <div className="owner-delete-confirm" role="group" aria-label={`Confirm deletion of ${college.name}`}>
                        <p>This permanently removes the workspace, every account, section, interview, answer, coding submission, invitation, and activation key. This cannot be undone.</p>
                        <label htmlFor={`delete-workspace-${college.id}`}>Type <strong>{college.name}</strong> to confirm</label>
                        <input
                          id={`delete-workspace-${college.id}`}
                          value={deleteConfirmation}
                          onChange={(event) => setDeleteConfirmation(event.currentTarget.value)}
                          autoComplete="off"
                        />
                        <label htmlFor={`delete-password-${college.id}`}>Re-enter your current password</label>
                        <input
                          id={`delete-password-${college.id}`}
                          type="password"
                          autoComplete="current-password"
                          maxLength={128}
                          value={deleteCurrentPassword}
                          onChange={(event) => setDeleteCurrentPassword(event.currentTarget.value)}
                        />
                        <div className="owner-delete-actions">
                          <button type="button" className="danger-button" disabled={isSaving || deleteConfirmation.trim() !== college.name || !deleteCurrentPassword} onClick={() => void handleDeleteCollege(college)}>
                            {isSaving ? 'Deleting…' : 'Delete workspace and all data'}
                          </button>
                          <button type="button" className="text-button" onClick={() => { setConfirmDeleteId(''); setDeleteConfirmation(''); setDeleteCurrentPassword('') }} disabled={isSaving}>Cancel</button>
                        </div>
                      </div>
                    ) : (
                      <button type="button" className="text-button owner-delete-link" disabled={isSaving} onClick={() => { setConfirmDeleteId(college.id); setConfirmRevokeId('') }}>
                        Delete workspace and all data
                      </button>
                    )}
                  </div>
                )}
              </article>
            ))}
          </div>
        )}
      </section>
      {recoveryConfigured === false && (
        <div className="owner-recovery-overlay">
          <section className="owner-recovery-dialog" role="dialog" aria-modal="true" aria-labelledby="owner-recovery-heading">
            <p className="eyebrow">ONE-TIME SECURITY SETUP</p>
            <h2 id="owner-recovery-heading">Set your permanent recovery code</h2>
            <p>Choose a private code with 7 to 16 characters. It will be saved as a secure hash and can only be set once. You’ll need this code to reset the owner password if you forget it.</p>
            <form onSubmit={(event) => void handleSetRecoveryCode(event)}>
              <label htmlFor="owner-recovery-code-setup">Recovery phrase</label>
              <input id="owner-recovery-code-setup" type="password" autoComplete="new-password" minLength={7} maxLength={16} value={recoveryCode} onChange={(event) => setRecoveryCode(event.currentTarget.value)} required />
              <label htmlFor="owner-recovery-code-confirm">Confirm recovery phrase</label>
              <input id="owner-recovery-code-confirm" type="password" autoComplete="new-password" minLength={7} maxLength={16} value={confirmRecoveryCode} onChange={(event) => setConfirmRecoveryCode(event.currentTarget.value)} required />
              <p className="owner-recovery-warning">Save it in a secure password manager or offline location. AURA cannot display or replace it later.</p>
              {recoverySetupError && <p className="owner-feedback is-error" role="alert">{recoverySetupError}</p>}
              <button className="primary-button" type="submit" disabled={recoverySaving}>
                {recoverySaving ? 'Saving securely…' : 'Save permanent recovery code'}
              </button>
            </form>
          </section>
        </div>
      )}
      {recoveryStatusError && recoveryConfigured === null && (
        <div className="owner-recovery-overlay">
          <section className="owner-recovery-dialog" role="alertdialog" aria-labelledby="owner-recovery-check-heading">
            <h2 id="owner-recovery-check-heading">Could not check recovery setup</h2>
            <p>{recoveryStatusError}</p>
            <button className="secondary-button" type="button" onClick={() => window.location.reload()}>Try again</button>
          </section>
        </div>
      )}
    </section>
  )
}

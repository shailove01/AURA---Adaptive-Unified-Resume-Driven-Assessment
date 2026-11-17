import { useCallback, useEffect, useState, type FormEvent } from 'react'

type Invitation = {
  id: string
  full_name: string
  email: string
  status: 'PENDING' | 'ACCEPTED' | 'REVOKED' | 'EXPIRED' | string
  expires_at: string
  created_at: string
}

type Props = {
  apiBaseUrl: string
  accessToken: string
}

async function responseDetail(response: Response, fallback: string): Promise<string> {
  try {
    const body: { detail?: string } = await response.json()
    return body.detail ?? fallback
  } catch {
    return fallback
  }
}

export function FacultyInvitationManagement({ apiBaseUrl, accessToken }: Props) {
  const [invitations, setInvitations] = useState<Invitation[]>([])
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [invitationCode, setInvitationCode] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [revokingId, setRevokingId] = useState('')
  const [copied, setCopied] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const fetchInvitations = useCallback(async (signal?: AbortSignal) => {
    const response = await fetch(`${apiBaseUrl}/api/v1/admin/faculty-invitations`, {
        headers: { Authorization: `Bearer ${accessToken}` },
        signal,
      })
    if (!response.ok) throw new Error(await responseDetail(response, 'Could not load invitations.'))
    return await response.json() as Invitation[]
  }, [accessToken, apiBaseUrl])

  const loadInvitations = useCallback(async (signal?: AbortSignal) => {
    setLoading(true)
    setError('')
    try {
      setInvitations(await fetchInvitations(signal))
    } catch (loadError) {
      if (signal?.aborted || (loadError instanceof DOMException && loadError.name === 'AbortError')) return
      setError(loadError instanceof Error ? loadError.message : 'Could not load invitations.')
    } finally {
      if (!signal?.aborted) setLoading(false)
    }
  }, [fetchInvitations])

  useEffect(() => {
    const controller = new AbortController()
    fetchInvitations(controller.signal)
      .then((nextInvitations) => {
        if (!controller.signal.aborted) setInvitations(nextInvitations)
      })
      .catch((loadError: unknown) => {
        if (!controller.signal.aborted) {
          setError(loadError instanceof Error ? loadError.message : 'Could not load invitations.')
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })
    return () => controller.abort()
  }, [fetchInvitations])

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (saving) return
    setSaving(true)
    setError('')
    setNotice('')
    setInvitationCode('')
    setCopied(false)
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/admin/faculty-invitations`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${accessToken}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ full_name: fullName.trim(), email: email.trim() }),
      })
      const body: { invitation_code?: string; detail?: string } = await response.json()
      if (!response.ok || !body.invitation_code) {
        throw new Error(body.detail ?? 'Could not create the faculty invitation.')
      }
      setInvitationCode(body.invitation_code)
      setFullName('')
      setEmail('')
      setNotice('Invitation created. Copy and share this code; it is shown only once and expires in 7 days.')
      await loadInvitations()
    } catch (createError) {
      setError(createError instanceof Error ? createError.message : 'Could not create the faculty invitation.')
    } finally {
      setSaving(false)
    }
  }

  async function handleCopyCode() {
    if (!invitationCode) return
    try {
      await navigator.clipboard.writeText(invitationCode)
      setCopied(true)
      setNotice('Invitation code copied. Share it with the invited faculty member.')
    } catch {
      setError('Clipboard access is unavailable. Select and copy the code manually.')
    }
  }

  async function handleRevoke(invitationId: string) {
    if (revokingId) return
    setRevokingId(invitationId)
    setError('')
    try {
      const response = await fetch(
        `${apiBaseUrl}/api/v1/admin/faculty-invitations/${invitationId}/revoke`,
        { method: 'POST', headers: { Authorization: `Bearer ${accessToken}` } },
      )
      if (!response.ok) throw new Error(await responseDetail(response, 'Could not revoke this invitation.'))
      setNotice('Invitation revoked. Its code can no longer be used.')
      await loadInvitations()
    } catch (revokeError) {
      setError(revokeError instanceof Error ? revokeError.message : 'Could not revoke this invitation.')
    } finally {
      setRevokingId('')
    }
  }

  return (
    <section className="faculty-invitations" aria-labelledby="faculty-invitations-heading">
      <div className="faculty-invitations-heading">
        <div>
          <h2 id="faculty-invitations-heading">Invite faculty</h2>
          <p>Create a one-time join code for a new faculty account in this college.</p>
        </div>
        <button className="secondary-button" type="button" onClick={() => void loadInvitations()} disabled={loading}>
          {loading ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>

      <form className="faculty-invitation-form" onSubmit={(event) => void handleCreate(event)}>
        <div>
          <label htmlFor="faculty-invite-name">Faculty name</label>
          <input id="faculty-invite-name" value={fullName} onChange={(event) => setFullName(event.currentTarget.value)} minLength={3} maxLength={120} autoComplete="name" required />
        </div>
        <div>
          <label htmlFor="faculty-invite-email">Faculty email</label>
          <input id="faculty-invite-email" type="email" value={email} onChange={(event) => setEmail(event.currentTarget.value)} maxLength={255} autoComplete="email" required />
        </div>
        <button className="primary-button" type="submit" disabled={saving}>
          {saving ? 'Creating…' : 'Create invitation'}
        </button>
      </form>

      {invitationCode && (
        <div className="faculty-invitation-code" role="status" aria-live="polite">
          <div><strong>One-time invitation code</strong><p>{notice}</p></div>
          <code>{invitationCode}</code>
          <button className="secondary-button" type="button" onClick={() => void handleCopyCode()}>
            {copied ? 'Copied' : 'Copy code'}
          </button>
        </div>
      )}
      {error && <p className="feedback feedback-error" role="alert">{error}</p>}
      {notice && !invitationCode && <p className="faculty-invitation-notice" role="status">{notice}</p>}

      <div className="faculty-invitation-list" aria-label="Faculty invitations">
        <h3>Recent invitations</h3>
        {loading && invitations.length === 0 ? (
          <p role="status">Loading invitations…</p>
        ) : invitations.length === 0 ? (
          <p>No faculty invitations yet.</p>
        ) : invitations.map((invitation) => (
          <article className="faculty-invitation-row" key={invitation.id}>
            <div><strong>{invitation.full_name}</strong><span>{invitation.email}</span></div>
            <span className={`invitation-status invitation-status--${invitation.status.toLowerCase()}`}>{invitation.status}</span>
            <span className="faculty-invitation-expiry">
              {invitation.status === 'PENDING'
                ? `Expires ${new Date(invitation.expires_at).toLocaleDateString()}`
                : `Created ${new Date(invitation.created_at).toLocaleDateString()}`}
            </span>
            {invitation.status === 'PENDING' && (
              <button className="text-button" type="button" onClick={() => void handleRevoke(invitation.id)} disabled={revokingId !== ''}>
                {revokingId === invitation.id ? 'Revoking…' : 'Revoke'}
              </button>
            )}
          </article>
        ))}
      </div>
    </section>
  )
}

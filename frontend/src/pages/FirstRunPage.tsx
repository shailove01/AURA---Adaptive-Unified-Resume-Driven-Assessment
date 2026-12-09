import { useState, type FormEvent } from 'react'
import { AuraMark } from '../components/AuraAssistantWidget'

type FirstRunPageProps = {
  apiBaseUrl: string
  onChooseCandidate: () => void
  onSignIn: () => void
  onActivationComplete: (collegeName: string, email: string) => void
  onToggleTheme: () => void
}

type Screen = 'choice' | 'institution'
type Direction = 'forward' | 'back'
type InstitutionMode = 'college-admin' | 'faculty'

async function readError(response: Response, fallback: string): Promise<string> {
  try {
    const result: { detail?: string } = await response.json()
    return result.detail ?? fallback
  } catch {
    return fallback
  }
}

export function FirstRunPage({
  apiBaseUrl,
  onChooseCandidate,
  onSignIn,
  onActivationComplete,
  onToggleTheme,
}: FirstRunPageProps) {
  const [screen, setScreen] = useState<Screen>('choice')
  const [direction, setDirection] = useState<Direction>('forward')
  const [licenseKey, setLicenseKey] = useState('')
  const [collegeName, setCollegeName] = useState('')
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [invitationCode, setInvitationCode] = useState('')
  const [institutionMode, setInstitutionMode] = useState<InstitutionMode>('college-admin')
  const [isLookingUp, setIsLookingUp] = useState(false)
  const [isCreatingAccount, setIsCreatingAccount] = useState(false)
  const [isAcceptingInvitation, setIsAcceptingInvitation] = useState(false)
  const [error, setError] = useState('')

  async function handleLookup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (isLookingUp || !licenseKey.trim()) return

    setIsLookingUp(true)
    setError('')
    setCollegeName('')
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/auth/college-activation/preview`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ license_key: licenseKey.trim() }),
      })
      if (!response.ok) {
        throw new Error(await readError(response, 'Could not find an active college for this key.'))
      }
      const result: { college_name?: string } = await response.json()
      if (!result.college_name) throw new Error('The key did not return a college name.')
      setCollegeName(result.college_name)
    } catch (lookupError) {
      setError(lookupError instanceof Error
        ? lookupError.message
        : 'Could not verify this college key. Please try again.')
    } finally {
      setIsLookingUp(false)
    }
  }

  async function handleCreateAccount(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (isCreatingAccount || !collegeName) return

    setIsCreatingAccount(true)
    setError('')
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/auth/activate-college-account`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          license_key: licenseKey.trim(),
          full_name: fullName.trim(),
          email: email.trim(),
          password,
        }),
      })
      if (!response.ok) {
        throw new Error(await readError(response, 'Could not create the college administrator account.'))
      }
      const result: { college_name?: string; email?: string } = await response.json()
      if (!result.college_name || !result.email) {
        throw new Error('The college account was created, but its details could not be confirmed.')
      }
      onActivationComplete(result.college_name, result.email)
    } catch (activationError) {
      setError(activationError instanceof Error
        ? activationError.message
        : 'Could not create the college administrator account. Please try again.')
    } finally {
      setIsCreatingAccount(false)
    }
  }

  async function handleAcceptFacultyInvitation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (isAcceptingInvitation || !invitationCode.trim()) return

    setIsAcceptingInvitation(true)
    setError('')
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/auth/accept-faculty-invitation`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ invitation_code: invitationCode.trim(), password }),
      })
      if (!response.ok) {
        throw new Error(await readError(response, 'Could not accept this faculty invitation.'))
      }
      const result: { college_name?: string; email?: string } = await response.json()
      if (!result.college_name || !result.email) {
        throw new Error('The account was created, but its details could not be confirmed.')
      }
      onActivationComplete(result.college_name, result.email)
    } catch (acceptError) {
      setError(acceptError instanceof Error
        ? acceptError.message
        : 'Could not accept this faculty invitation. Please try again.')
    } finally {
      setIsAcceptingInvitation(false)
    }
  }

  return (
    <section
      key={screen}
      className={`first-run-panel first-run-panel--${screen}`}
      aria-labelledby="first-run-heading"
    >
      <button type="button" className="first-run-brand" onClick={onToggleTheme} aria-label="Toggle color theme">
        <AuraMark /><span>AURA</span>
      </button>
      {screen === 'choice' ? (
        <div className={`first-run-screen first-run-screen--choice first-run-screen--${direction}`}>
          <div className="welcome-copy">
            <h1 id="first-run-heading">Welcome to AURA.</h1>
            <p className="intro-copy">Choose a workspace to get started.</p>
            <button type="button" className="text-button first-run-signin" onClick={onSignIn}>
              <span>Already have an account?</span>
              <strong>Sign in <span aria-hidden="true">→</span></strong>
            </button>
          </div>
          <div className="first-run-choices" role="group" aria-label="Choose your workspace type">
            <button type="button" className="first-run-choice" onClick={onChooseCandidate}>
              <span className="first-run-choice-title">Candidate</span>
              <span className="first-run-choice-copy">Prepare with a resume-based interview.</span>
              <span className="first-run-choice-action">Continue as a candidate <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M3.5 10h12m-5-5 5 5-5 5" /></svg></span>
            </button>
            <button type="button" className="first-run-choice" onClick={() => {
              setError('')
              setDirection('forward')
              setScreen('institution')
            }}>
              <span className="first-run-choice-title">Institution</span>
              <span className="first-run-choice-copy">Set up a college admin account or join as invited faculty.</span>
              <span className="first-run-choice-action">Continue to institution setup <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M3.5 10h12m-5-5 5 5-5 5" /></svg></span>
            </button>
          </div>
        </div>
      ) : (
        <div className={`first-run-screen first-run-screen--institution first-run-screen--${institutionMode} first-run-screen--${direction}`}>
          <button type="button" className="text-button first-run-back" onClick={() => {
            setError('')
            setDirection('back')
            setScreen('choice')
          }}>
            <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M16.5 10h-12m5 5-5-5 5-5" /></svg> Back to account type
          </button>
          <div className="welcome-copy">
            <h1 id="first-run-heading">Join your institution.</h1>
            <p className="intro-copy">Choose the account you’re setting up. Faculty members need a one-time join code from their college administrator.</p>
            <button type="button" className="text-button first-run-signin" onClick={onSignIn}>
              <span>Already have an account?</span>
              <strong>Sign in <span aria-hidden="true">→</span></strong>
            </button>
          </div>

          <div className={`first-run-institution-content first-run-institution-content--${institutionMode}`}>
          <div className="institution-mode-switch" role="tablist" aria-label="Institution account type">
            <button type="button" role="tab" aria-selected={institutionMode === 'college-admin'} className={institutionMode === 'college-admin' ? 'is-selected' : ''} onClick={() => { setInstitutionMode('college-admin'); setError('') }}>
              College admin
            </button>
            <button type="button" role="tab" aria-selected={institutionMode === 'faculty'} className={institutionMode === 'faculty' ? 'is-selected' : ''} onClick={() => { setInstitutionMode('faculty'); setError('') }}>
              Faculty member
            </button>
          </div>

          {institutionMode === 'college-admin' ? <>
          <form className="resume-field first-run-key-form" onSubmit={(event) => void handleLookup(event)}>
            <label htmlFor="institution-key">College activation key</label>
            <input
              id="institution-key"
              type="password"
              autoComplete="off"
              value={licenseKey}
              onChange={(event) => {
                setLicenseKey(event.currentTarget.value)
                setCollegeName('')
              }}
              minLength={32}
              maxLength={128}
              required
              placeholder="Paste the key provided by your AURA owner"
            />
            <button className="secondary-button" type="submit" disabled={isLookingUp || !licenseKey.trim()}>
              {isLookingUp ? 'Checking key…' : 'Find my institution'}
            </button>
          </form>

          {institutionMode === 'college-admin' && collegeName && (
            <div className="first-run-college-match" role="status" aria-live="polite">
              <span className="first-run-college-check" aria-hidden="true"><svg viewBox="0 0 20 20"><path d="m4 10 4 4 8-8" /></svg></span>
              <div>
                <span className="first-run-college-label">Institution found</span>
                <strong>{collegeName}</strong>
              </div>
            </div>
          )}
          </> : (
            <form className="resume-field first-run-account-form faculty-join-form" onSubmit={(event) => void handleAcceptFacultyInvitation(event)}>
              <h2>Join as faculty</h2>
              <p className="field-help">Ask your college administrator to create and share a faculty invitation code with you.</p>
              <label htmlFor="faculty-invitation-code">Faculty invitation code</label>
              <input
                id="faculty-invitation-code"
                type="password"
                autoComplete="off"
                value={invitationCode}
                onChange={(event) => setInvitationCode(event.currentTarget.value)}
                minLength={32}
                maxLength={128}
                required
                placeholder="Paste your one-time code"
              />
              <label htmlFor="faculty-invitation-password">Create a password</label>
              <input
                id="faculty-invitation-password"
                type="password"
                autoComplete="new-password"
                value={password}
                onChange={(event) => setPassword(event.currentTarget.value)}
                minLength={8}
                maxLength={128}
                required
              />
              <button className="primary-button" type="submit" disabled={isAcceptingInvitation}>
                {isAcceptingInvitation ? 'Creating faculty account…' : 'Accept invitation'}
              </button>
            </form>
          )}

          {institutionMode === 'college-admin' && collegeName && (
            <form className="resume-field first-run-account-form" onSubmit={(event) => void handleCreateAccount(event)}>
              <h2>Create the college admin account</h2>
              <label htmlFor="institution-admin-name">Administrator name</label>
              <input
                id="institution-admin-name"
                type="text"
                autoComplete="name"
                value={fullName}
                onChange={(event) => setFullName(event.currentTarget.value)}
                minLength={3}
                maxLength={120}
                required
              />
              <label htmlFor="institution-admin-email">Assigned admin email</label>
              <input
                id="institution-admin-email"
                type="email"
                autoComplete="username"
                value={email}
                onChange={(event) => setEmail(event.currentTarget.value)}
                required
              />
              <p className="field-help">Use the same email address the platform owner assigned to this college.</p>
              <label htmlFor="institution-admin-password">Create a password</label>
              <input
                id="institution-admin-password"
                type="password"
                autoComplete="new-password"
                value={password}
                onChange={(event) => setPassword(event.currentTarget.value)}
                minLength={8}
                maxLength={128}
                required
              />
              <button className="primary-button" type="submit" disabled={isCreatingAccount}>
                {isCreatingAccount ? 'Creating account…' : `Create ${collegeName} workspace`}
              </button>
            </form>
          )}

          {error && <p className="feedback feedback-error" role="alert">{error}</p>}
          </div>
        </div>
      )}
    </section>
  )
}

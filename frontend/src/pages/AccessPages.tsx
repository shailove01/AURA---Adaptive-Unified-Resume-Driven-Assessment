import { useState, type FormEvent } from 'react'

type AuthenticationPageProps = {
  apiBaseUrl: string
  mode: 'login' | 'register'
  isSubmitting: boolean
  registrationPending: boolean
  registrationOtp: string
  fullName: string
  email: string
  password: string
  onFullNameChange: (value: string) => void
  onEmailChange: (value: string) => void
  onPasswordChange: (value: string) => void
  onRegistrationOtpChange: (value: string) => void
  onVerifyRegistrationOtp: (event: FormEvent<HTMLFormElement>) => void
  onResendRegistrationOtp: () => void
  onSubmit: (
    event: FormEvent<HTMLFormElement>,
    placement?: { workspace_id: string; section_id: string },
  ) => void
  onSwitchMode: () => void
  onBackToStart: () => void
}

type InstitutionSections = {
  workspace_id: string
  college_name: string
  sections: Array<{
    id: string
    name: string
    mentor_name: string | null
  }>
}

export function AuthenticationPage({
  apiBaseUrl,
  mode,
  isSubmitting,
  registrationPending,
  registrationOtp,
  fullName,
  email,
  password,
  onFullNameChange,
  onEmailChange,
  onPasswordChange,
  onRegistrationOtpChange,
  onVerifyRegistrationOtp,
  onResendRegistrationOtp,
  onSubmit,
  onSwitchMode,
  onBackToStart,
}: AuthenticationPageProps) {
  const isRegistering = mode === 'register'
  const [showOwnerRecovery, setShowOwnerRecovery] = useState(false)
  const [recoveryCode, setRecoveryCode] = useState('')
  const [recoveryPassword, setRecoveryPassword] = useState('')
  const [recoveryPasswordConfirmation, setRecoveryPasswordConfirmation] = useState('')
  const [isRecovering, setIsRecovering] = useState(false)
  const [recoveryFeedback, setRecoveryFeedback] = useState('')
  const [recoveryHasError, setRecoveryHasError] = useState(false)
  const [recoveryComplete, setRecoveryComplete] = useState(false)
  const [workspaceId, setWorkspaceId] = useState('')
  const [institution, setInstitution] = useState<InstitutionSections | null>(null)
  const [sectionId, setSectionId] = useState('')
  const [institutionError, setInstitutionError] = useState('')
  const [isLookingUpInstitution, setIsLookingUpInstitution] = useState(false)
  const [showCandidateRecovery, setShowCandidateRecovery] = useState(false)
  const [candidateRecoveryEmail, setCandidateRecoveryEmail] = useState(email)
  const [candidateRecoveryCode, setCandidateRecoveryCode] = useState('')
  const [candidateNewPassword, setCandidateNewPassword] = useState('')
  const [candidatePasswordConfirmation, setCandidatePasswordConfirmation] = useState('')
  const [candidateRecoveryFeedback, setCandidateRecoveryFeedback] = useState('')
  const [candidateRecoveryError, setCandidateRecoveryError] = useState(false)
  const [candidateCodeSent, setCandidateCodeSent] = useState(false)
  const [candidateRecoveryComplete, setCandidateRecoveryComplete] = useState(false)
  const [candidateRecoveryLoading, setCandidateRecoveryLoading] = useState(false)

  async function handleCandidateRecovery(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (candidateRecoveryLoading) return
    setCandidateRecoveryFeedback('')
    setCandidateRecoveryError(false)
    if (candidateCodeSent && candidateNewPassword !== candidatePasswordConfirmation) {
      setCandidateRecoveryFeedback('The new passwords do not match.')
      setCandidateRecoveryError(true)
      return
    }
    setCandidateRecoveryLoading(true)
    try {
      const response = await fetch(
        `${apiBaseUrl}/api/v1/auth/password-reset/${candidateCodeSent ? 'confirm' : 'request'}`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(candidateCodeSent
            ? { email: candidateRecoveryEmail.trim(), code: candidateRecoveryCode, new_password: candidateNewPassword }
            : { email: candidateRecoveryEmail.trim() }),
        },
      )
      const result: { detail?: string; message?: string } = await response.json()
      if (!response.ok) throw new Error(result.detail ?? 'Could not complete password recovery.')
      if (!candidateCodeSent) {
        setCandidateCodeSent(true)
        setCandidateRecoveryFeedback(result.message ?? 'If an active candidate account exists for this email, a reset code has been sent.')
      } else {
        setCandidateRecoveryComplete(true)
        setCandidateRecoveryFeedback(result.message ?? 'Password reset. Sign in with your new password.')
        setCandidateRecoveryCode('')
        setCandidateNewPassword('')
        setCandidatePasswordConfirmation('')
      }
    } catch (error) {
      setCandidateRecoveryFeedback(error instanceof Error ? error.message : 'Could not reach the AURA server.')
      setCandidateRecoveryError(true)
    } finally {
      setCandidateRecoveryLoading(false)
    }
  }

  if (showCandidateRecovery && !isRegistering) {
    if (candidateRecoveryComplete) {
      return (
        <section className="resume-field auth-recovery-form" aria-labelledby="candidate-recovery-complete-heading">
          <h2 id="candidate-recovery-complete-heading">Password reset complete</h2>
          <p className="auth-recovery-feedback" role="status">{candidateRecoveryFeedback}</p>
          <button type="button" className="primary-button" onClick={() => { setShowCandidateRecovery(false); setCandidateRecoveryComplete(false); setCandidateCodeSent(false); setCandidateRecoveryFeedback(''); setCandidateRecoveryError(false) }}>Back to sign in</button>
        </section>
      )
    }
    return (
      <form className="resume-field auth-recovery-form" onSubmit={(event) => void handleCandidateRecovery(event)}>
        <h2>Reset candidate password</h2>
        <p>We’ll email a short-lived code to your candidate account. Platform owner and college staff accounts use their separate recovery options.</p>
        <label htmlFor="candidate-reset-email">Candidate email</label>
        <input id="candidate-reset-email" type="email" autoComplete="username" value={candidateRecoveryEmail} onChange={(event) => setCandidateRecoveryEmail(event.currentTarget.value)} required />
        {candidateCodeSent && <>
          <label htmlFor="candidate-reset-code">Six-digit reset code</label>
          <input id="candidate-reset-code" type="text" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" minLength={6} maxLength={6} value={candidateRecoveryCode} onChange={(event) => setCandidateRecoveryCode(event.currentTarget.value.replace(/\D/g, '').slice(0, 6))} placeholder="000000" required />
          <label htmlFor="candidate-reset-password">New password</label>
          <input id="candidate-reset-password" type="password" autoComplete="new-password" minLength={8} maxLength={128} value={candidateNewPassword} onChange={(event) => setCandidateNewPassword(event.currentTarget.value)} required />
          <label htmlFor="candidate-reset-confirm">Confirm new password</label>
          <input id="candidate-reset-confirm" type="password" autoComplete="new-password" minLength={8} maxLength={128} value={candidatePasswordConfirmation} onChange={(event) => setCandidatePasswordConfirmation(event.currentTarget.value)} required />
        </>}
        {candidateRecoveryFeedback && <p className={`auth-recovery-feedback${candidateRecoveryError ? ' is-error' : ''}`} role={candidateRecoveryError ? 'alert' : 'status'}>{candidateRecoveryFeedback}</p>}
        <button type="submit" className="primary-button" disabled={candidateRecoveryLoading}>{candidateRecoveryLoading ? candidateCodeSent ? 'Resetting…' : 'Sending code…' : candidateCodeSent ? 'Reset password' : 'Send reset code'}</button>
        <button type="button" className="text-button" onClick={() => { setShowCandidateRecovery(false); setCandidateRecoveryFeedback(''); setCandidateRecoveryError(false) }} disabled={candidateRecoveryLoading}>Back to sign in</button>
      </form>
    )
  }

  if (isRegistering && registrationPending) {
    return (
      <form className="resume-field auth-recovery-form" onSubmit={onVerifyRegistrationOtp}>
        <h2>Verify your email</h2>
        <p>Enter the six-digit code sent to your email. It expires in 10 minutes.</p>
        <label htmlFor="registration-email">Email</label>
        <input id="registration-email" type="email" value={email} readOnly />
        <label htmlFor="registration-otp">Verification code</label>
        <input
          id="registration-otp"
          name="registration-otp"
          type="text"
          inputMode="numeric"
          autoComplete="one-time-code"
          pattern="[0-9]{6}"
          minLength={6}
          maxLength={6}
          value={registrationOtp}
          onChange={(event) => onRegistrationOtpChange(event.currentTarget.value.replace(/\D/g, '').slice(0, 6))}
          placeholder="000000"
          required
        />
        <button type="submit" className="primary-button" disabled={isSubmitting}>
          {isSubmitting ? 'Verifying…' : 'Verify email and create account'}
        </button>
        <button type="button" className="text-button" onClick={onResendRegistrationOtp} disabled={isSubmitting}>
          Send a new code
        </button>
        <button type="button" className="text-button" onClick={onSwitchMode} disabled={isSubmitting}>
          Back to sign in
        </button>
      </form>
    )
  }

  async function findInstitutionSections() {
    const normalizedWorkspaceId = workspaceId.trim().toLowerCase()
    if (!normalizedWorkspaceId || isLookingUpInstitution) return

    setIsLookingUpInstitution(true)
    setInstitutionError('')
    setInstitution(null)
    setSectionId('')
    try {
      const response = await fetch(
        `${apiBaseUrl}/api/v1/auth/institutions/${encodeURIComponent(normalizedWorkspaceId)}/sections`,
      )
      const result: InstitutionSections & { detail?: string } = await response.json()
      if (!response.ok || !Array.isArray(result.sections)) {
        throw new Error(result.detail ?? 'Could not find this institution.')
      }
      setInstitution(result)
    } catch (error) {
      setInstitutionError(error instanceof Error ? error.message : 'Could not reach the AURA server.')
    } finally {
      setIsLookingUpInstitution(false)
    }
  }

  function handleFormSubmit(event: FormEvent<HTMLFormElement>) {
    if (!isRegistering) {
      onSubmit(event)
      return
    }
    if (!workspaceId.trim()) {
      onSubmit(event)
      return
    }
    if (!institution || !sectionId) {
      event.preventDefault()
      setInstitutionError(
        !institution
          ? 'Find your institution and choose a section before creating your account.'
          : 'Choose a section before creating your account.',
      )
      return
    }
    onSubmit(event, { workspace_id: institution.workspace_id, section_id: sectionId })
  }

  async function handleOwnerRecovery(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (isRecovering) return
    setRecoveryFeedback('')
    setRecoveryHasError(false)
    if (recoveryPassword !== recoveryPasswordConfirmation) {
      setRecoveryFeedback('The new passwords do not match.')
      setRecoveryHasError(true)
      return
    }
    setIsRecovering(true)
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/auth/owner/recovery/reset`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: email.trim(),
          recovery_code: recoveryCode,
          new_password: recoveryPassword,
        }),
      })
      const result: { detail?: string; message?: string } = await response.json()
      if (!response.ok) throw new Error(result.detail ?? 'Could not reset the owner password.')
      setRecoveryFeedback(result.message ?? 'Password reset. Sign in with the new password.')
      setRecoveryComplete(true)
      setRecoveryCode('')
      setRecoveryPassword('')
      setRecoveryPasswordConfirmation('')
      onPasswordChange('')
    } catch (error) {
      setRecoveryFeedback(error instanceof Error ? error.message : 'Could not reach the AURA server.')
      setRecoveryHasError(true)
    } finally {
      setIsRecovering(false)
    }
  }

  if (showOwnerRecovery && !isRegistering) {
    if (recoveryComplete) {
      return (
        <section className="resume-field auth-recovery-form" aria-labelledby="owner-recovery-complete-heading">
          <h2 id="owner-recovery-complete-heading">Password reset complete</h2>
          <p className="auth-recovery-feedback" role="status">{recoveryFeedback}</p>
          <button type="button" className="primary-button" onClick={() => { setShowOwnerRecovery(false); setRecoveryComplete(false); setRecoveryFeedback(''); setRecoveryHasError(false) }}>Back to sign in</button>
        </section>
      )
    }
    return (
      <form className="resume-field auth-recovery-form" onSubmit={(event) => void handleOwnerRecovery(event)}>
        <h2>Reset platform owner password</h2>
        <p>Use the permanent recovery code you saved during owner setup. This recovery is for the platform owner account only.</p>
        <label htmlFor="owner-recovery-email">Owner email</label>
        <input id="owner-recovery-email" type="email" autoComplete="username" value={email} onChange={(event) => onEmailChange(event.currentTarget.value)} required />
        <label htmlFor="owner-recovery-code">Permanent recovery code</label>
        <input id="owner-recovery-code" type="password" autoComplete="off" minLength={7} maxLength={128} value={recoveryCode} onChange={(event) => setRecoveryCode(event.currentTarget.value)} required />
        <label htmlFor="owner-recovery-password">New password</label>
        <input id="owner-recovery-password" type="password" autoComplete="new-password" minLength={8} maxLength={128} value={recoveryPassword} onChange={(event) => setRecoveryPassword(event.currentTarget.value)} required />
        <label htmlFor="owner-recovery-confirm">Confirm new password</label>
        <input id="owner-recovery-confirm" type="password" autoComplete="new-password" minLength={8} maxLength={128} value={recoveryPasswordConfirmation} onChange={(event) => setRecoveryPasswordConfirmation(event.currentTarget.value)} required />
        {recoveryFeedback && <p className={`auth-recovery-feedback${recoveryHasError ? ' is-error' : ''}`} role={recoveryHasError ? 'alert' : 'status'}>{recoveryFeedback}</p>}
        <button type="submit" className="primary-button" disabled={isRecovering}>{isRecovering ? 'Resetting…' : 'Reset password'}</button>
        <button type="button" className="text-button" onClick={() => { setShowOwnerRecovery(false); setRecoveryFeedback(''); setRecoveryHasError(false); setRecoveryComplete(false) }} disabled={isRecovering}>Back to sign in</button>
      </form>
    )
  }

  return (
    <form className={`resume-field auth-form${isRegistering ? ' is-registering' : ' is-login'}`} onSubmit={handleFormSubmit}>
      {!isRegistering && (
        <div className="auth-form-heading">
          <span>Candidate workspace</span>
          <h2>Welcome back</h2>
          <p>Sign in to pick up your interview practice.</p>
        </div>
      )}
      {isRegistering && (
        <>
          <label htmlFor="full-name">Full name</label>
          <input
            id="full-name"
            name="full-name"
            type="text"
            autoComplete="name"
            value={fullName}
            onChange={(event) => onFullNameChange(event.currentTarget.value)}
            minLength={3}
            maxLength={120}
            required
          />
        </>
      )}

      <label htmlFor="email">Email</label>
      <input
        id="email"
        name="email"
        type="email"
        autoComplete="username"
        value={email}
        onChange={(event) => onEmailChange(event.currentTarget.value)}
        required
      />

      <label htmlFor="password">Password</label>
      <input
        id="password"
        name="password"
        type="password"
        autoComplete={isRegistering ? 'new-password' : 'current-password'}
        value={password}
        onChange={(event) => onPasswordChange(event.currentTarget.value)}
        minLength={isRegistering ? 8 : undefined}
        maxLength={128}
        required
      />

      {isRegistering && (
        <div className="candidate-institution-picker">
          <label htmlFor="candidate-workspace-id">College workspace ID <span>(optional)</span></label>
          <p className="field-help">Joining through a college? Enter the Workspace ID shared by your college to choose your section and mentor. Leave blank for independent practice.</p>
          <div className="candidate-institution-lookup">
            <input
              id="candidate-workspace-id"
              name="workspace-id"
              type="text"
              autoComplete="off"
              value={workspaceId}
              onChange={(event) => {
                setWorkspaceId(event.currentTarget.value)
                setInstitution(null)
                setSectionId('')
                setInstitutionError('')
              }}
              maxLength={100}
              placeholder="For example, campus-north"
            />
            <button type="button" className="secondary-button" onClick={() => void findInstitutionSections()} disabled={isLookingUpInstitution || !workspaceId.trim()}>
              {isLookingUpInstitution ? 'Finding…' : 'Find institution'}
            </button>
          </div>
          {institution && (
            <>
              <p className="candidate-institution-name" role="status">Joining {institution.college_name}</p>
              {institution.sections.length > 0 ? (
                <>
                  <label htmlFor="candidate-section">Choose your section and mentor</label>
                  <select
                    id="candidate-section"
                    name="section-id"
                    value={sectionId}
                    onChange={(event) => setSectionId(event.currentTarget.value)}
                    required
                  >
                    <option value="">Select a section</option>
                    {institution.sections.map((section) => (
                      <option key={section.id} value={section.id}>
                        {section.name} · Mentor: {section.mentor_name ?? 'To be assigned'}
                      </option>
                    ))}
                  </select>
                </>
              ) : (
                <p className="field-help">This institution has not opened any sections for candidates yet. Contact its administrator.</p>
              )}
            </>
          )}
          {institutionError && <p className="feedback feedback-error" role="alert">{institutionError}</p>}
        </div>
      )}

      <button type="submit" className="primary-button" disabled={isSubmitting}>
        {isSubmitting
          ? isRegistering ? 'Creating account…' : 'Signing in…'
          : isRegistering ? 'Create account' : 'Log in'}
      </button>
      {!isRegistering ? (
        <>
          <div className="auth-recovery-links" aria-label="Password recovery options">
            <button type="button" className="text-button" onClick={() => { setCandidateRecoveryEmail(email); setShowCandidateRecovery(true); setCandidateCodeSent(false); setCandidateRecoveryComplete(false); setCandidateRecoveryFeedback(''); setCandidateRecoveryError(false) }} disabled={isSubmitting}>
              <strong>Candidate account</strong><span>Forgot password?</span>
            </button>
            <button type="button" className="text-button" onClick={() => { setShowOwnerRecovery(true); setRecoveryFeedback(''); setRecoveryHasError(false); setRecoveryComplete(false) }} disabled={isSubmitting}>
              <strong>Platform owner</strong><span>Forgot password?</span>
            </button>
          </div>
          <div className="auth-account-footer">
            <p>New to AURA?</p>
            <button type="button" className="secondary-button auth-create-account" onClick={onSwitchMode} disabled={isSubmitting}>Create a candidate account</button>
            <button type="button" className="text-button auth-back-button" onClick={onBackToStart} disabled={isSubmitting}>Choose a different account type</button>
          </div>
        </>
      ) : (
        <button type="button" className="text-button" onClick={onSwitchMode} disabled={isSubmitting}>
          Already have an account? Log in
        </button>
      )}
    </form>
  )
}

export function InterviewCompletePage({ onReturnHome }: { onReturnHome: () => void }) {
  return (
    <section className="welcome-panel completion-panel" role="status">
      <div className="completion-mark" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="30" height="30">
          <path d="m5 12 4.5 4.5L19 7" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" />
        </svg>
      </div>
      <h1>Thank you for completing your interview.</h1>
      <p className="intro-copy">Your responses have been submitted.</p>
      <button type="button" className="primary-button" onClick={onReturnHome}>
        Return to home
      </button>
    </section>
  )
}

import { useState, type FormEvent } from 'react'

type CollegeActivationPageProps = {
  apiBaseUrl: string
  accessToken: string
  onBack: () => void
  onContinueToLogin: () => void
}

export function CollegeActivationPage({
  apiBaseUrl,
  accessToken,
  onBack,
  onContinueToLogin,
}: CollegeActivationPageProps) {
  const [licenseKey, setLicenseKey] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [activated, setActivated] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (isSubmitting) return

    setIsSubmitting(true)
    setError('')
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/auth/activate-college`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${accessToken}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ license_key: licenseKey.trim() }),
      })
      if (!response.ok) {
        let detail = 'Could not activate this college workspace.'
        try {
          const result: { detail?: string } = await response.json()
          detail = result.detail ?? detail
        } catch {
          // Preserve the fallback if the server response is not JSON.
        }
        throw new Error(detail)
      }
      setActivated(true)
      setLicenseKey('')
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : 'Could not activate this college workspace.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <section className="welcome-panel college-activation-panel" aria-labelledby="activation-heading">
      {activated ? (
        <>
          <p className="eyebrow">WORKSPACE ACTIVATED</p>
          <h1 id="activation-heading">Your college is ready.</h1>
          <p className="intro-copy">Sign in again to open your college administrator workspace.</p>
          <button type="button" className="primary-button" onClick={onContinueToLogin}>Continue to sign in</button>
        </>
      ) : (
        <>
          <button type="button" className="text-button activation-back-button" onClick={onBack}>← Back to practice home</button>
          <div className="welcome-copy">
            <p className="eyebrow">COLLEGE ADMIN SETUP</p>
            <h1 id="activation-heading">Activate your college workspace.</h1>
            <p className="intro-copy">Use the one-time key provided by your AURA platform owner. It works only for the admin email assigned to that college.</p>
          </div>
          <form className="resume-field" onSubmit={(event) => void handleSubmit(event)}>
            <label htmlFor="college-activation-key">One-time activation key</label>
            <input
              id="college-activation-key"
              type="password"
              autoComplete="off"
              required
              minLength={32}
              maxLength={128}
              value={licenseKey}
              onChange={(event) => setLicenseKey(event.currentTarget.value)}
              placeholder="Paste the key shared by your platform owner"
            />
            <p className="field-help">This key can be used once and must match your signed-in email.</p>
            {error && <p className="feedback feedback-error" role="alert">{error}</p>}
            <button className="primary-button" type="submit" disabled={isSubmitting}>
              {isSubmitting ? 'Activating…' : 'Activate workspace'}
            </button>
          </form>
        </>
      )}
    </section>
  )
}

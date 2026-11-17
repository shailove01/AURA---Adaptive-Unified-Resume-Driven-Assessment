type CandidateDashboardSummary = {
  total_interviews: number
  active_interviews: number
  total_answered_turns: number
}

type SavedInterview = {
  id: string
  role: string
  difficulty: string
  status: 'CREATED' | 'IN_PROGRESS' | 'PAUSED' | 'COMPLETED' | 'CANCELLED'
  created_at: string
}

function formatCreatedAt(value: string) {
  return new Date(value).toLocaleString(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  })
}

type CandidateDashboardPageProps = {
  fullName: string
  dashboard: CandidateDashboardSummary | null
  interviews: SavedInterview[]
  isLoading: boolean
  error: string
  activeActionId: string
  onLogout: () => void
  onNewPractice: () => void
  onRetry: () => void
  onRequestCancel: (interviewId: string) => void
  onResume: (interviewId: string) => void
}

export function CandidateDashboardPage({
  fullName,
  dashboard,
  interviews,
  isLoading,
  error,
  activeActionId,
  onLogout,
  onNewPractice,
  onRetry,
  onRequestCancel,
  onResume,
}: CandidateDashboardPageProps) {
  const savedInterviews = interviews.filter((interview) =>
    interview.status === 'IN_PROGRESS' || interview.status === 'PAUSED',
  )
  const firstName = fullName.trim().split(/\s+/)[0] || 'there'

  return (
    <section className="candidate-dashboard" aria-labelledby="candidate-dashboard-heading">
      <div className="candidate-account-row">
        <span>Signed in as <strong>{fullName}</strong></span>
        <div className="candidate-account-actions">
          <button
            type="button"
            className="secondary-button"
            onClick={onLogout}
          >
            Log out
          </button>
        </div>
      </div>

      <div className="dashboard-hero">
        <div className="dashboard-intro">
          <p className="eyebrow">YOUR PRACTICE SPACE</p>
          <h1 id="candidate-dashboard-heading">Ready for your next interview?</h1>
          <p>
            Good to see you, {firstName}. Continue a saved session or start a
            fresh practice tailored to your experience.
          </p>
        </div>
        <button
          type="button"
          className="primary-button dashboard-new-practice"
          onClick={onNewPractice}
        >
          <span>Start a new practice</span>
          <svg viewBox="0 0 20 20" aria-hidden="true">
            <path d="M4 10h11m-4-4 4 4-4 4" />
          </svg>
        </button>
      </div>

      {isLoading ? (
        <p className="dashboard-loading" role="status" aria-busy="true">
          <span className="dashboard-loading-mark" aria-hidden="true" />
          Gathering your practice history…
        </p>
      ) : error ? (
        <div className="dashboard-load-error" role="alert">
          <p>{error}</p>
          <button type="button" className="secondary-button" onClick={onRetry}>
            Try again
          </button>
        </div>
      ) : (
        <>
          {dashboard && (
            <dl className="practice-summary" aria-label="Practice at a glance">
              <div>
                <dt>Total interviews</dt>
                <dd>{dashboard.total_interviews}</dd>
              </div>
              <div>
                <dt>Ready to continue</dt>
                <dd>{dashboard.active_interviews}</dd>
              </div>
              <div>
                <dt>Answers submitted</dt>
                <dd>{dashboard.total_answered_turns}</dd>
              </div>
            </dl>
          )}

          {savedInterviews.length > 0 ? (
            <div className="saved-practice-list">
              <div className="saved-practice-heading">
                <div>
                  <p className="eyebrow">PICK UP WHERE YOU LEFT OFF</p>
                  <h2>Saved practice</h2>
                </div>
                <span>{savedInterviews.length} available</span>
              </div>
              <div className="saved-practice-items">
                {savedInterviews.map((interview) => (
                  <article className="saved-practice" key={interview.id}>
                    <div className="saved-practice-details">
                      <span className={`saved-practice-status${interview.status === 'PAUSED' ? ' is-paused' : ''}`}>
                        <span aria-hidden="true" />
                        {interview.status === 'PAUSED' ? 'Paused' : 'In progress'}
                      </span>
                      <h3>{interview.role}</h3>
                      <p>{interview.difficulty.toLowerCase()} practice</p>
                      <p className="saved-practice-created-at">Created {formatCreatedAt(interview.created_at)}</p>
                    </div>
                    <div className="saved-practice-actions">
                      <button
                        type="button"
                        className="text-button saved-practice-cancel"
                        onClick={() => onRequestCancel(interview.id)}
                        disabled={activeActionId !== ''}
                      >
                        Cancel
                      </button>
                      <button
                        type="button"
                        className="secondary-button saved-practice-continue"
                        onClick={() => onResume(interview.id)}
                        disabled={activeActionId !== ''}
                      >
                        {activeActionId === interview.id ? 'Opening…' : 'Continue'}
                        <svg viewBox="0 0 20 20" aria-hidden="true">
                          <path d="M4 10h11m-4-4 4 4-4 4" />
                        </svg>
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            </div>
          ) : dashboard ? (
            <div className="saved-practice-empty">
              <span className="empty-practice-mark" aria-hidden="true">
                <svg viewBox="0 0 32 32">
                  <path d="M10 7.5h8l5 5V24a2 2 0 0 1-2 2h-11a2 2 0 0 1-2-2V9.5a2 2 0 0 1 2-2Z" />
                  <path d="M18 8v5h5m-10 4 2 2 4-4" />
                </svg>
              </span>
              <div>
                <strong>You’re all caught up.</strong>
                <p>Your next practice can start whenever you’re ready.</p>
              </div>
            </div>
          ) : null}
        </>
      )}
    </section>
  )
}

type CandidateDashboardSummary = {
  total_interviews: number
  active_interviews: number
  total_answered_turns: number
  rubric_averages: {
    evaluated_answers: number
    relevance_score: number | null
    evidence_score: number | null
    completeness_score: number | null
  }
  recent_progress: Array<{
    interview_id: string
    role: string
    created_at: string
    evaluated_answers: number
    overall_score: number
    relevance_score: number
    evidence_score: number
    completeness_score: number
  }>
}

type SavedInterview = {
  id: string
  role: string
  difficulty: string
  section_type?: 'APTITUDE' | 'REASONING' | 'DSA' | 'TECHNICAL' | 'HR' | 'COMBINED'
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
  onResumeInsights: () => void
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
  onResumeInsights,
  onRetry,
  onRequestCancel,
  onResume,
}: CandidateDashboardPageProps) {
  const savedInterviews = interviews.filter((interview) =>
    interview.status === 'IN_PROGRESS' || interview.status === 'PAUSED',
  )
  const firstName = fullName.trim().split(/\s+/)[0] || 'there'
  const rubricDimensions = dashboard ? [
    { label: 'Relevance', value: dashboard.rubric_averages.relevance_score },
    { label: 'Evidence & reasoning', value: dashboard.rubric_averages.evidence_score },
    { label: 'Completeness', value: dashboard.rubric_averages.completeness_score },
  ] : []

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
        <div className="dashboard-hero-actions">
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
          <button
            type="button"
            className="secondary-button dashboard-resume-insights"
            onClick={onResumeInsights}
          >
            Review my resume
            <svg viewBox="0 0 20 20" aria-hidden="true">
              <path d="M4 10h11m-4-4 4 4-4 4" />
            </svg>
          </button>
        </div>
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

          {dashboard && (
            <section className="candidate-progress" aria-labelledby="candidate-progress-heading">
              <div className="candidate-progress-heading">
                <div>
                  <p className="eyebrow">YOUR ANSWER SKILLS</p>
                  <h2 id="candidate-progress-heading">Practice progress</h2>
                  <p>See how your answer content scores across recent practices.</p>
                </div>
                <span>{dashboard.rubric_averages.evaluated_answers} evaluated {dashboard.rubric_averages.evaluated_answers === 1 ? 'answer' : 'answers'}</span>
              </div>

              {dashboard.rubric_averages.evaluated_answers > 0 ? (
                <>
                  <div className="candidate-progress-averages" aria-label="Average answer rubric scores">
                    {rubricDimensions.map(({ label, value }) => (
                      <article className="candidate-progress-average" key={label}>
                        <span>{label}</span>
                        <strong>{value?.toFixed(1)}<small>/10</small></strong>
                      </article>
                    ))}
                  </div>

                  <div className="candidate-progress-history">
                    <h3>Recent practice snapshots</h3>
                    <div className="candidate-progress-list">
                      {dashboard.recent_progress.map((practice) => (
                        <article className="candidate-progress-session" key={practice.interview_id}>
                          <header>
                            <div>
                              <strong>{practice.role}</strong>
                              <span>{formatCreatedAt(practice.created_at)} · {practice.evaluated_answers} {practice.evaluated_answers === 1 ? 'answer' : 'answers'}</span>
                            </div>
                            <strong className="candidate-progress-overall">{practice.overall_score.toFixed(1)}<small>/10</small></strong>
                          </header>
                          {[
                            ['Relevance', practice.relevance_score],
                            ['Evidence & reasoning', practice.evidence_score],
                            ['Completeness', practice.completeness_score],
                          ].map(([label, score]) => (
                            <div className="candidate-progress-bar-row" key={label as string}>
                              <span>{label}</span>
                              <div
                                className="candidate-progress-track"
                                role="img"
                                aria-label={`${label}: ${Number(score).toFixed(1)} out of 10`}
                              >
                                <span style={{ width: `${Math.max(0, Math.min(100, Number(score) * 10))}%` }} />
                              </div>
                              <strong>{Number(score).toFixed(1)}</strong>
                            </div>
                          ))}
                        </article>
                      ))}
                    </div>
                  </div>
                  <small className="candidate-progress-note">Practice guidance based on answer content only. It does not assess accent or fluency and is not a hiring decision.</small>
                </>
              ) : (
                <p className="candidate-progress-empty">Complete and evaluate a practice answer to start seeing your skill breakdown here.</p>
              )}
            </section>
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
                      <p>
                        {interview.section_type === 'DSA'
                          ? 'DSA'
                          : interview.section_type === 'APTITUDE'
                            ? 'Aptitude'
                            : interview.section_type === 'REASONING'
                              ? 'Reasoning'
                              : interview.section_type === 'HR'
                                ? 'HR'
                                : interview.section_type === 'COMBINED'
                                  ? 'Combined assessment'
                                : 'Technical / resume'}
                        {' · '}{interview.difficulty.toLowerCase()} difficulty
                      </p>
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

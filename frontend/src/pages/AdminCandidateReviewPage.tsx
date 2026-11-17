export type AdminCandidate = {
  id: string
  full_name: string
  email: string
  total_interviews: number
  completed_interviews: number
  average_score: number | null
}

export type CandidateInterviewPerformance = {
  id: string
  candidate_name: string
  role: string
  status: string
  current_stage: string
  faculty_user_id: string | null
  total_turns: number
  evaluated_turns: number
  average_score: number | null
  last_evaluated_at: string | null
}

export type CandidateStagePerformance = {
  stage: string
  average_score: number
  evaluated_turns: number
}

export type AdminCandidatePerformance = {
  candidate: Pick<AdminCandidate, 'id' | 'full_name' | 'email'>
  total_interviews: number
  completed_interviews: number
  evaluated_answers: number
  average_score: number | null
  growth_points: number | null
  interviews: CandidateInterviewPerformance[]
  stage_performance: CandidateStagePerformance[]
}

type Props = {
  candidateId: string | null
  candidates: AdminCandidate[]
  candidateTotal: number
  search: string
  performance: AdminCandidatePerformance | null
  isLoadingCandidates: boolean
  isLoadingMoreCandidates: boolean
  isLoadingPerformance: boolean
  error: string
  onSearchChange: (value: string) => void
  onOpenCandidate: (candidateId: string) => void
  onLoadMore: () => void
  onRetry: () => void
  onBack: () => void
  onBackHome: () => void
  onOpenInterview: (interview: CandidateInterviewPerformance) => void
}

function formatScore(score: number | null): string {
  return score === null ? '—' : `${score.toFixed(1)}`
}

function formatGrowth(growth: number | null): string {
  if (growth === null) return '—'
  if (growth > 0) return `+${growth.toFixed(1)}`
  return growth.toFixed(1)
}

function formatStage(stage: string): string {
  return stage.toLowerCase().replaceAll('_', ' ')
}

function ScoreTrend({ interviews }: { interviews: CandidateInterviewPerformance[] }) {
  const scoredInterviews = interviews.filter(
    (interview) => interview.average_score !== null,
  )

  if (scoredInterviews.length < 2) {
    return (
      <div className="candidate-chart-empty">
        <p>{scoredInterviews.length === 0
          ? 'Score trends will appear after answers are evaluated.'
          : 'Complete another scored interview to see a growth trend.'}</p>
      </div>
    )
  }

  const points = scoredInterviews.map((interview, index) => {
    const x = 48 + (index / (scoredInterviews.length - 1)) * 544
    const y = 190 - ((interview.average_score ?? 0) / 10) * 150
    return { x, y, interview }
  })
  const linePoints = points.map(({ x, y }) => `${x},${y}`).join(' ')

  return (
    <figure className="candidate-score-chart">
      <svg
        viewBox="0 0 640 230"
        role="img"
        aria-label="Average answer score for each interview, ordered from earliest to latest evaluation"
      >
        {[0, 5, 10].map((score) => {
          const y = 190 - (score / 10) * 150
          return (
            <g className="candidate-chart-gridline" key={score}>
              <line x1="48" x2="592" y1={y} y2={y} />
              <text x="28" y={y + 4}>{score}</text>
            </g>
          )
        })}
        <polyline className="candidate-chart-line" points={linePoints} />
        {points.map(({ x, y, interview }, index) => (
          <g key={interview.id}>
            <circle
              className="candidate-chart-point"
              cx={x}
              cy={y}
              r="5"
              style={{ animationDelay: `${index * 70}ms` }}
            />
            <text className="candidate-chart-label" x={x} y="218">
              {index + 1}
            </text>
          </g>
        ))}
      </svg>
      <figcaption>Average score per interview · earliest to latest scored answer</figcaption>
    </figure>
  )
}

export function AdminCandidateReviewPage({
  candidateId,
  candidates,
  candidateTotal,
  search,
  performance,
  isLoadingCandidates,
  isLoadingMoreCandidates,
  isLoadingPerformance,
  error,
  onSearchChange,
  onOpenCandidate,
  onLoadMore,
  onRetry,
  onBack,
  onBackHome,
  onOpenInterview,
}: Props) {
  if (candidateId) {
    if ((isLoadingPerformance || !error) && !performance) {
      return (
        <section className="admin-candidate-review" aria-labelledby="candidate-review-heading">
          <button type="button" className="text-button" onClick={onBack}>
            ← Back to candidates
          </button>
          <h2 id="candidate-review-heading">Loading candidate profile…</h2>
          <div className="candidate-review-skeleton" aria-hidden="true" />
        </section>
      )
    }

    if (error && !performance) {
      return (
        <section className="admin-candidate-review" aria-labelledby="candidate-review-heading">
          <button type="button" className="text-button" onClick={onBack}>
            ← Back to candidates
          </button>
          <h2 id="candidate-review-heading">Could not load this profile</h2>
          <p className="candidate-review-message" role="alert">{error}</p>
          <button type="button" className="secondary-button" onClick={onRetry}>
            Try again
          </button>
        </section>
      )
    }

    if (!performance) {
      return (
        <section className="admin-candidate-review" aria-labelledby="candidate-review-heading">
          <button type="button" className="text-button" onClick={onBack}>
            ← Back to candidates
          </button>
          <h2 id="candidate-review-heading">Candidate profile unavailable</h2>
        </section>
      )
    }

    const stages = performance.stage_performance
    const strongestStage = stages[0] ?? null
    const focusStage = stages.length > 1 ? stages[stages.length - 1] : null

    return (
      <section className="admin-candidate-review" aria-labelledby="candidate-review-heading">
        <button type="button" className="text-button" onClick={onBack}>
          ← Back to candidates
        </button>

        <div className="candidate-review-heading">
          <div>
            <h2 id="candidate-review-heading">{performance.candidate.full_name}</h2>
            <p>{performance.candidate.email}</p>
          </div>
          <span className="candidate-review-count">
            {performance.total_interviews} {performance.total_interviews === 1 ? 'interview' : 'interviews'}
          </span>
        </div>

        <section className="candidate-summary" aria-label="Candidate performance summary">
          <div className="candidate-summary-score">
            <span>Average answer score</span>
            <strong>{formatScore(performance.average_score)}<small>/10</small></strong>
          </div>
          <div className="candidate-summary-growth">
            <span>Change across scored interviews</span>
            <strong className={performance.growth_points === null
              ? ''
              : performance.growth_points >= 0 ? 'is-positive' : 'is-negative'}>
              {formatGrowth(performance.growth_points)}
              {performance.growth_points !== null && <small> points</small>}
            </strong>
          </div>
          <p>{performance.total_interviews} interviews · {performance.evaluated_answers} evaluated answers · {performance.completed_interviews} completed</p>
        </section>
        <p className="candidate-performance-note">Practice feedback only; scores are not a hiring decision.</p>

        <div className="candidate-insight-grid">
          <section className="candidate-insight-section" aria-labelledby="score-trend-heading">
            <div className="candidate-section-heading">
              <h3 id="score-trend-heading">Score trend</h3>
              <span>0–10 scale</span>
            </div>
            <ScoreTrend interviews={performance.interviews} />
          </section>

          <section className="candidate-insight-section" aria-labelledby="stage-review-heading">
            <div className="candidate-section-heading">
              <h3 id="stage-review-heading">Strengths &amp; focus areas</h3>
            </div>
            {stages.length === 0 ? (
              <p className="candidate-chart-empty">Evaluated answers are needed to identify stage patterns.</p>
            ) : (
              <>
                <div className="candidate-stage-insights">
                  {strongestStage && (
                    <p>
                        <span>Highest-scoring stage</span>
                      <strong>{formatStage(strongestStage.stage)} · {strongestStage.average_score.toFixed(1)}/10</strong>
                    </p>
                  )}
                  {focusStage && (
                    <p>
                      <span>Focus area</span>
                      <strong>{formatStage(focusStage.stage)} · {focusStage.average_score.toFixed(1)}/10</strong>
                    </p>
                  )}
                  {!focusStage && stages.length === 1 && (
                    <p className="candidate-stage-comparison-note">
                      More evaluated stages are needed to compare strengths and focus areas.
                    </p>
                  )}
                </div>
              </>
            )}
          </section>
        </div>

        <section className="candidate-interview-history" aria-labelledby="candidate-interviews-heading">
          <div className="candidate-section-heading">
            <div>
              <p className="eyebrow">INTERVIEW HISTORY</p>
              <h3 id="candidate-interviews-heading">This candidate’s interviews</h3>
            </div>
          </div>
          {performance.interviews.length === 0 ? (
            <p className="candidate-chart-empty">This candidate has not started an interview yet.</p>
          ) : (
            <div className="candidate-interview-list">
              {performance.interviews.map((interview) => (
                <button
                  type="button"
                  className="candidate-interview-row"
                  key={interview.id}
                  onClick={() => onOpenInterview(interview)}
                >
                  <span className="candidate-interview-main">
                    <strong>{interview.role}</strong>
                    <span>{interview.status.replaceAll('_', ' ')} · {interview.evaluated_turns} evaluated {interview.evaluated_turns === 1 ? 'answer' : 'answers'}</span>
                  </span>
                  <span className="candidate-interview-score">
                    {formatScore(interview.average_score)}<small>/10</small>
                  </span>
                  <span className="candidate-interview-open" aria-hidden="true">
                    <svg viewBox="0 0 20 20"><path d="M4 10h11m-4-4 4 4-4 4" /></svg>
                  </span>
                </button>
              ))}
            </div>
          )}
        </section>
      </section>
    )
  }

  return (
    <section className="admin-candidate-review" aria-labelledby="candidate-directory-heading">
      <button type="button" className="text-button candidate-home-back" onClick={onBackHome}>
        ← Workspace home
      </button>
      <div className="candidate-directory-heading">
        <div>
          <h2 id="candidate-directory-heading">Candidate directory</h2>
          <p>Choose a candidate to review their interview history and answer performance.</p>
        </div>
        <span>{candidateTotal} active {candidateTotal === 1 ? 'candidate' : 'candidates'}</span>
      </div>

      <label className="candidate-search-label" htmlFor="candidate-directory-search">
        Search candidates
      </label>
      <input
        id="candidate-directory-search"
        className="candidate-directory-search"
        type="search"
        value={search}
        onChange={(event) => onSearchChange(event.currentTarget.value)}
        placeholder="Name or email"
      />

      {error ? (
        <div className="candidate-directory-error" role="alert">
          <p>{error}</p>
          <button type="button" className="secondary-button" onClick={onRetry}>Try again</button>
        </div>
      ) : isLoadingCandidates && candidates.length === 0 ? (
        <p className="candidate-directory-loading" role="status" aria-busy="true">Loading candidates…</p>
      ) : candidates.length === 0 ? (
        <p className="candidate-directory-empty">
          {search.trim() ? 'No candidates match that search.' : 'No active candidate accounts are available yet.'}
        </p>
      ) : (
        <>
          <div className="candidate-directory-list">
            {candidates.map((candidate) => (
              <button
                type="button"
                className="admin-candidate-row"
                key={candidate.id}
                onClick={() => onOpenCandidate(candidate.id)}
              >
                <span className="admin-candidate-identity">
                  <strong>{candidate.full_name}</strong>
                  <span>{candidate.email}</span>
                </span>
                <span className="admin-candidate-stat">
                  <strong>{candidate.total_interviews}</strong>
                  <span>{candidate.total_interviews === 1 ? 'interview' : 'interviews'}</span>
                </span>
                <span className="admin-candidate-stat">
                  <strong>{formatScore(candidate.average_score)}<small>{candidate.average_score === null ? '' : '/10'}</small></strong>
                  <span>answer average</span>
                </span>
                <span className="admin-candidate-arrow" aria-hidden="true">
                  <svg viewBox="0 0 20 20"><path d="M4 10h11m-4-4 4 4-4 4" /></svg>
                </span>
              </button>
            ))}
          </div>
          {candidates.length < candidateTotal && (
            <button
              type="button"
              className="secondary-button candidate-load-more"
              onClick={onLoadMore}
              disabled={isLoadingMoreCandidates}
            >
              {isLoadingMoreCandidates ? 'Loading…' : 'Load more candidates'}
            </button>
          )}
        </>
      )}
    </section>
  )
}

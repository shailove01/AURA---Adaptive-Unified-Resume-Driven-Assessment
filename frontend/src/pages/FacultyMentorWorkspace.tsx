import { useEffect, useState } from 'react'

type MentorSection = {
  id: string
  name: string
  mentor_user_id: string | null
  mentor_name: string | null
  student_count: number
}

type MentorStudent = {
  id: string
  full_name: string
  email: string
  is_active: boolean
  total_interviews: number
  completed_interviews: number
  average_score: number | null
  growth_points: number | null
}

type InterviewPerformance = {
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

type StagePerformance = {
  stage: string
  average_score: number
  evaluated_turns: number
}

type StudentPerformance = {
  candidate: { id: string; full_name: string; email: string }
  total_interviews: number
  completed_interviews: number
  evaluated_answers: number
  average_score: number | null
  growth_points: number | null
  interviews: InterviewPerformance[]
  stage_performance: StagePerformance[]
}

type InterviewTurn = {
  id: string
  interview_id: string
  stage: string
  sequence_number: number
  question_text: string
  candidate_answer: string | null
  score: number | null
  feedback: string | null
  evaluated_at: string | null
}

type Props = {
  apiBaseUrl: string
  accessToken: string
}

async function readError(response: Response, fallback: string) {
  try {
    const result: { detail?: string } = await response.json()
    return result.detail ?? fallback
  } catch {
    return fallback
  }
}

function scoreLabel(score: number | null) {
  return score === null ? '—' : `${score.toFixed(1)}/10`
}

function stageLabel(stage: string) {
  return stage.toLowerCase().replaceAll('_', ' ')
}

function ScoreTrend({ interviews }: { interviews: InterviewPerformance[] }) {
  const scored = interviews.filter((item) => item.average_score !== null)
  if (scored.length < 2) {
    return <p className="mentor-report-chart-empty">A trend will appear after two interviews have evaluated answers.</p>
  }

  const points = scored.map((item, index) => ({
    x: 34 + (index / (scored.length - 1)) * 432,
    y: 112 - ((item.average_score ?? 0) / 10) * 86,
    item,
  }))

  return (
    <figure className="mentor-score-chart">
      <svg viewBox="0 0 500 145" role="img" aria-label="Interview average score trend from oldest to newest">
        {[0, 5, 10].map((score) => {
          const y = 112 - (score / 10) * 86
          return (
            <g className="mentor-chart-gridline" key={score}>
              <line x1="34" x2="466" y1={y} y2={y} />
              <text x="4" y={y + 4}>{score}</text>
            </g>
          )
        })}
        <polyline className="mentor-chart-line" points={points.map(({ x, y }) => `${x},${y}`).join(' ')} />
        {points.map(({ x, y, item }, index) => (
          <g key={item.id}>
            <circle className="mentor-chart-point" cx={x} cy={y} r="5" />
            <text className="mentor-chart-value" x={x} y={y - 10} textAnchor="middle">{item.average_score?.toFixed(1)}</text>
            <text className="mentor-chart-index" x={x} y="137" textAnchor="middle">{index + 1}</text>
          </g>
        ))}
      </svg>
      <figcaption>Average score by interview · oldest to newest</figcaption>
    </figure>
  )
}

export function FacultyMentorWorkspace({ apiBaseUrl, accessToken }: Props) {
  const [sections, setSections] = useState<MentorSection[]>([])
  const [studentsBySection, setStudentsBySection] = useState<Record<string, MentorStudent[]>>({})
  const [expandedSection, setExpandedSection] = useState('')
  const [loadingSection, setLoadingSection] = useState('')
  const [studentReport, setStudentReport] = useState<StudentPerformance | null>(null)
  const [loadingReport, setLoadingReport] = useState(false)
  const [selectedInterviewId, setSelectedInterviewId] = useState('')
  const [turns, setTurns] = useState<InterviewTurn[]>([])
  const [loadingTurns, setLoadingTurns] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [refreshVersion, setRefreshVersion] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    void (async () => {
      try {
        const response = await fetch(`${apiBaseUrl}/api/v1/faculty/sections`, {
          headers: { Authorization: `Bearer ${accessToken}` },
          signal: controller.signal,
        })
        if (!response.ok) throw new Error(await readError(response, 'Could not load your mentoring sections.'))
        setSections(await response.json() as MentorSection[])
      } catch (loadError) {
        if (!controller.signal.aborted) setError(loadError instanceof Error ? loadError.message : 'Could not load your mentoring sections.')
      } finally {
        if (!controller.signal.aborted) setLoading(false)
      }
    })()
    return () => controller.abort()
  }, [accessToken, apiBaseUrl, refreshVersion])

  function refreshSections() {
    setLoading(true)
    setError('')
    setStudentsBySection({})
    setExpandedSection('')
    setRefreshVersion((current) => current + 1)
  }

  async function toggleSection(section: MentorSection) {
    if (expandedSection === section.id) {
      setExpandedSection('')
      return
    }
    setExpandedSection(section.id)
    if (studentsBySection[section.id]) return
    setLoadingSection(section.id)
    setError('')
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/faculty/sections/${section.id}/students`, {
        headers: { Authorization: `Bearer ${accessToken}` },
      })
      if (!response.ok) throw new Error(await readError(response, 'Could not load this section’s students.'))
      const students = await response.json() as MentorStudent[]
      setStudentsBySection((current) => ({ ...current, [section.id]: students }))
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : 'Could not load this section’s students.')
    } finally {
      setLoadingSection('')
    }
  }

  async function openStudentReport(sectionId: string, studentId: string) {
    setStudentReport(null)
    setSelectedInterviewId('')
    setTurns([])
    setLoadingReport(true)
    setError('')
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/faculty/sections/${sectionId}/students/${studentId}/performance`, {
        headers: { Authorization: `Bearer ${accessToken}` },
      })
      if (!response.ok) throw new Error(await readError(response, 'Could not load this student’s report.'))
      setStudentReport(await response.json() as StudentPerformance)
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : 'Could not load this student’s report.')
    } finally {
      setLoadingReport(false)
    }
  }

  async function openInterviewTurns(interviewId: string) {
    if (selectedInterviewId === interviewId) {
      setSelectedInterviewId('')
      setTurns([])
      return
    }
    setSelectedInterviewId(interviewId)
    setTurns([])
    setLoadingTurns(true)
    setError('')
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/reports/interviews/${interviewId}/turns`, {
        headers: { Authorization: `Bearer ${accessToken}` },
      })
      if (!response.ok) throw new Error(await readError(response, 'Could not load interview answers.'))
      setTurns(await response.json() as InterviewTurn[])
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : 'Could not load interview answers.')
    } finally {
      setLoadingTurns(false)
    }
  }

  const stagePerformance = studentReport?.stage_performance ?? []
  const strongestStage = stagePerformance.reduce<StagePerformance | null>(
    (best, current) => !best || current.average_score > best.average_score ? current : best,
    null,
  )
  const focusStage = stagePerformance.reduce<StagePerformance | null>(
    (lowest, current) => !lowest || current.average_score < lowest.average_score ? current : lowest,
    null,
  )
  const focusStageLabel = stagePerformance.length >= 2 && focusStage
    ? `${stageLabel(focusStage.stage)} · ${scoreLabel(focusStage.average_score)}`
    : 'More evaluated answers needed'

  return (
    <section className="mentor-sections" aria-labelledby="mentor-sections-heading">
      {studentReport ? (
        <div className="mentor-student-report">
          <button type="button" className="text-button mentor-report-back" onClick={() => { setStudentReport(null); setSelectedInterviewId(''); setTurns([]); setError('') }}>
            ← Back to section progress
          </button>
          <div className="mentor-report-heading">
            <div>
              <p className="eyebrow">STUDENT PERFORMANCE</p>
              <h2 id="mentor-sections-heading">{studentReport.candidate.full_name}</h2>
              <p>{studentReport.candidate.email}</p>
            </div>
            <span className="mentor-report-activity">{studentReport.total_interviews} interviews</span>
          </div>
          {error && <p className="mentor-sections-error" role="alert">{error}</p>}
          <div className="mentor-report-metrics">
            <article><span>Overall average</span><strong>{scoreLabel(studentReport.average_score)}</strong></article>
            <article><span>Completed</span><strong>{studentReport.completed_interviews}/{studentReport.total_interviews}</strong></article>
            <article><span>Evaluated answers</span><strong>{studentReport.evaluated_answers}</strong></article>
            <article><span>Score change</span><strong>{studentReport.growth_points === null ? '—' : `${studentReport.growth_points > 0 ? '+' : ''}${studentReport.growth_points.toFixed(1)}`}</strong></article>
          </div>

          <div className="mentor-report-insights">
            <article><span>Strongest stage</span><strong>{strongestStage ? `${stageLabel(strongestStage.stage)} · ${scoreLabel(strongestStage.average_score)}` : 'More evaluated answers needed'}</strong></article>
            <article><span>Focus area</span><strong>{focusStageLabel}</strong></article>
          </div>

          <section className="mentor-report-panel" aria-labelledby="mentor-stage-heading">
            <h3 id="mentor-stage-heading">Performance by interview stage</h3>
            {stagePerformance.length === 0 ? <p>Stage insights will appear once answers have been evaluated.</p> : (
              <div className="mentor-stage-list">
                {stagePerformance.map((stage) => (
                  <div className="mentor-stage-item" key={stage.stage}>
                    <div><span>{stageLabel(stage.stage)}</span><strong>{scoreLabel(stage.average_score)} <small>· {stage.evaluated_turns} answers</small></strong></div>
                    <div className="mentor-stage-track" role="img" aria-label={`${stageLabel(stage.stage)} average ${scoreLabel(stage.average_score)}`}><span style={{ width: `${Math.max(0, Math.min(100, stage.average_score * 10))}%` }} /></div>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="mentor-report-panel" aria-labelledby="mentor-trend-heading">
            <h3 id="mentor-trend-heading">Growth over time</h3>
            <ScoreTrend interviews={studentReport.interviews} />
          </section>

          <section className="mentor-report-panel" aria-labelledby="mentor-interviews-heading">
            <h3 id="mentor-interviews-heading">Interview history</h3>
            {studentReport.interviews.length === 0 ? <p>This student has not started an interview yet.</p> : (
              <div className="mentor-report-interviews">
                {studentReport.interviews.map((interview, index) => (
                  <article className="mentor-report-interview" key={interview.id}>
                    <div className="mentor-report-interview-summary">
                      <div><strong>Interview {index + 1} · {interview.role}</strong><span>{interview.status.replaceAll('_', ' ')} · {interview.evaluated_turns} evaluated answers</span></div>
                      <div><strong>{scoreLabel(interview.average_score)}</strong><button type="button" className="secondary-button" onClick={() => void openInterviewTurns(interview.id)} aria-expanded={selectedInterviewId === interview.id}>{selectedInterviewId === interview.id ? 'Hide answers' : 'Review answers'}</button></div>
                    </div>
                    {selectedInterviewId === interview.id && (
                      <div className="mentor-answer-list" aria-live="polite">
                        {loadingTurns ? <p role="status">Loading interview answers…</p> : turns.length === 0 ? <p>No answers were recorded for this interview.</p> : turns.map((turn) => (
                          <article className="mentor-answer-card" key={turn.id}>
                            <p className="mentor-answer-stage">Question {turn.sequence_number} · {stageLabel(turn.stage)}</p>
                            <h4>{turn.question_text}</h4>
                            <p className="mentor-answer-label">Student answer</p>
                            <p className="mentor-answer-text">{turn.candidate_answer || 'No answer was submitted.'}</p>
                            {turn.score !== null && <p className="mentor-answer-score"><strong>Score:</strong> {turn.score}/10</p>}
                            {turn.feedback && <p className="mentor-answer-feedback"><strong>Feedback:</strong> {turn.feedback}</p>}
                          </article>
                        ))}
                      </div>
                    )}
                  </article>
                ))}
              </div>
            )}
          </section>
        </div>
      ) : (
        <>
          <div>
            <p className="eyebrow">MENTORING</p>
            <h2 id="mentor-sections-heading">Your sections</h2>
            <p className="mentor-sections-intro">Review interview activity and score trends for students assigned to you.</p>
            <button type="button" className="secondary-button" onClick={refreshSections} disabled={loading}>
              {loading ? 'Refreshing…' : 'Refresh sections'}
            </button>
          </div>
          {loading ? <p role="status">Loading your sections…</p> : error ? <p className="mentor-sections-error" role="alert">{error}</p> : sections.length === 0 ? (
            <p className="mentor-sections-empty">No sections have been assigned to you yet. Ask your college administrator to assign a section.</p>
          ) : (
            <div className="mentor-section-list">
              {sections.map((section) => (
                <article className="mentor-section-card" key={section.id}>
                  <div className="mentor-section-header">
                    <div><h3>{section.name}</h3><p>{section.student_count} students</p></div>
                    <button type="button" className="secondary-button" onClick={() => void toggleSection(section)} aria-expanded={expandedSection === section.id}>
                      {expandedSection === section.id ? 'Hide students' : 'View progress'}
                    </button>
                  </div>
                  {expandedSection === section.id && (
                    <div className="mentor-student-list" aria-live="polite">
                      {loadingSection === section.id ? <p role="status">Loading student progress…</p> : (studentsBySection[section.id] ?? []).length === 0 ? <p>No students are assigned to this section yet.</p> : (
                        (studentsBySection[section.id] ?? []).map((student) => (
                          <div className="mentor-student-row" key={student.id}>
                            <div><strong>{student.full_name}</strong><span>{student.email}{student.is_active ? '' : ' · Paused'}</span></div>
                            <span>{student.completed_interviews}/{student.total_interviews} interviews complete</span>
                            <span>Average {scoreLabel(student.average_score)}</span>
                            <span>Growth {student.growth_points === null ? '—' : `${student.growth_points > 0 ? '+' : ''}${student.growth_points.toFixed(1)}`}</span>
                            <button type="button" className="text-button mentor-view-report" onClick={() => void openStudentReport(section.id, student.id)} disabled={loadingReport}>
                              {loadingReport ? 'Loading report…' : 'View detailed report →'}
                            </button>
                          </div>
                        ))
                      )}
                    </div>
                  )}
                </article>
              ))}
            </div>
          )}
        </>
      )}
      {loadingReport && <p className="mentor-report-loading" role="status">Preparing the student report…</p>}
    </section>
  )
}

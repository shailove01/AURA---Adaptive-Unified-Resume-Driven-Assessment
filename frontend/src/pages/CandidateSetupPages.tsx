import { useEffect, useState, type ChangeEvent } from 'react'

export type PracticeSectionType = 'APTITUDE' | 'REASONING' | 'DSA' | 'TECHNICAL' | 'HR' | 'COMBINED'

export type CompanyPatternSection = {
  section_type: Exclude<PracticeSectionType, 'COMBINED'>
  time_limit_seconds: number
  question_count: number
}

export type CandidateCompanyPattern = {
  id: string
  company_name: string
  role_family: string
  official_source_url: string
  sections: CompanyPatternSection[]
  version: number
}

type CandidateResumePageProps = {
  resumeFile: File | null
  onFileChange: (file: File | undefined) => void
  onContinue: () => void
}

type CandidateRolePageProps = {
  apiBaseUrl: string
  resumeText: string
  targetRole: string
  sectionType: PracticeSectionType
  timeLimitMinutes: number | null
  companyPatternId: string
  onRoleChange: (role: string) => void
  onSectionTypeChange: (sectionType: PracticeSectionType) => void
  onTimeLimitChange: (minutes: number | null) => void
  onCompanyPatternChange: (patternId: string) => void
  onChooseDifferentResume: () => void
  onCreateInterview: () => void
}

export function CandidateResumePage({
  resumeFile,
  onFileChange,
  onContinue,
}: CandidateResumePageProps) {
  return (
    <>
      <div className="resume-field">
        <label htmlFor="resume">Choose your resume</label>
        <input
          id="resume"
          name="resume"
          type="file"
          accept=".pdf,.docx"
          onChange={(event: ChangeEvent<HTMLInputElement>) =>
            onFileChange(event.currentTarget.files?.[0])
          }
          aria-describedby="resume-help"
        />
        <p id="resume-help" className="field-help">
          PDF or DOCX · Up to 10 MB
        </p>
        {resumeFile && (
          <p className="resume-selected" role="status">
            Selected: {resumeFile.name}
          </p>
        )}
      </div>

      <button type="button" className="primary-button" onClick={onContinue}>
        Continue
      </button>
    </>
  )
}

export function CandidateRolePage({
  apiBaseUrl,
  resumeText,
  targetRole,
  sectionType,
  timeLimitMinutes,
  companyPatternId,
  onRoleChange,
  onSectionTypeChange,
  onTimeLimitChange,
  onCompanyPatternChange,
  onChooseDifferentResume,
  onCreateInterview,
}: CandidateRolePageProps) {
  const [companyPatterns, setCompanyPatterns] = useState<CandidateCompanyPattern[]>([])
  const [companyPatternLoadError, setCompanyPatternLoadError] = useState('')
  const [companyPatternsLoading, setCompanyPatternsLoading] = useState(true)

  useEffect(() => {
    const controller = new AbortController()
    fetch(`${apiBaseUrl}/api/v1/company-patterns`, { signal: controller.signal })
      .then(async (response) => {
        const result = await response.json()
        if (!response.ok) throw new Error(result.detail ?? 'Company patterns are unavailable.')
        return result as CandidateCompanyPattern[]
      })
      .then((result) => { if (!controller.signal.aborted) setCompanyPatterns(result) })
      .catch((requestError: unknown) => {
        if (!controller.signal.aborted) setCompanyPatternLoadError(requestError instanceof Error ? requestError.message : 'Company patterns are unavailable.')
      })
      .finally(() => { if (!controller.signal.aborted) setCompanyPatternsLoading(false) })
    return () => controller.abort()
  }, [apiBaseUrl])

  const selectedCompanyPattern = companyPatterns.find((pattern) => pattern.id === companyPatternId)

  return (
    <>
      <button
        type="button"
        className="text-button"
        onClick={onChooseDifferentResume}
      >
        Choose a different resume
      </button>

      <pre className="resume-preview">{resumeText}</pre>

      <div className="resume-field">
        <label htmlFor="target-role">What role are you preparing for?</label>
        <input
          id="target-role"
          name="target-role"
          type="text"
          value={targetRole}
          onChange={(event: ChangeEvent<HTMLInputElement>) =>
            onRoleChange(event.currentTarget.value)
          }
          placeholder="For example, Backend Developer"
          maxLength={120}
        />
      </div>

      <fieldset className="resume-field practice-track-picker">
        <legend>Choose your practice</legend>
        <p className="field-help">Pick a company’s published round plan or build a general practice session.</p>
        <div className="practice-track-grid" role="group" aria-label="Practice type">
          <button
            type="button"
            className={`practice-track-card${companyPatternId ? '' : ' is-selected'}`}
            aria-pressed={!companyPatternId}
            onClick={() => {
              onCompanyPatternChange('')
              onSectionTypeChange('TECHNICAL')
            }}
          >
            <span className="practice-track-kicker">Open practice</span>
            <strong>General practice</strong>
            <span>Choose one section and set a session timer.</span>
          </button>
          {companyPatterns.map((pattern) => (
            <button
              key={pattern.id}
              type="button"
              className={`practice-track-card${companyPatternId === pattern.id ? ' is-selected' : ''}`}
              aria-pressed={companyPatternId === pattern.id}
              onClick={() => {
                onCompanyPatternChange(pattern.id)
                onSectionTypeChange('COMBINED')
              }}
            >
              <span className="practice-track-kicker">Company assessment · v{pattern.version}</span>
              <strong>{pattern.company_name}</strong>
              <span>{pattern.role_family}</span>
              <span className="practice-track-rounds">
                {pattern.sections.map((section) => section.section_type).join('  ·  ')}
              </span>
              <span className="practice-track-detail">
                {pattern.sections.reduce((count, section) => count + section.question_count, 0)} questions
                {' · '}
                {pattern.sections.reduce((seconds, section) => seconds + section.time_limit_seconds, 0) / 60} min total
              </span>
            </button>
          ))}
        </div>
        {!companyPatternsLoading && !companyPatternLoadError && companyPatterns.length === 0 && (
          <div className="practice-pattern-empty" role="status">
            <strong>No company patterns have been published yet.</strong>
            <span>Your admin needs to add and publish a company round plan before it appears here. General practice is available now.</span>
          </div>
        )}
        {companyPatternsLoading && <p className="field-help" role="status">Loading published company patterns…</p>}
        {companyPatternLoadError && <p className="feedback-error" role="alert">Could not load company patterns: {companyPatternLoadError}</p>}
      </fieldset>

      {selectedCompanyPattern && (
        <section className="resume-field selected-pattern-summary" aria-label={`${selectedCompanyPattern.company_name} assessment plan`}>
          <div className="selected-pattern-heading">
            <div><span className="practice-track-kicker">Your round plan</span><h2>{selectedCompanyPattern.company_name} · {selectedCompanyPattern.role_family}</h2></div>
            <span className="pattern-version-pill">Version {selectedCompanyPattern.version}</span>
          </div>
          <ol className="pattern-round-list">
            {selectedCompanyPattern.sections.map((section, index) => (
              <li key={section.section_type}>
                <span className="pattern-round-number">{String(index + 1).padStart(2, '0')}</span>
                <span className="pattern-round-name">{section.section_type}</span>
                <span className="pattern-round-detail">{section.question_count} questions · {Math.ceil(section.time_limit_seconds / 60)} min</span>
              </li>
            ))}
          </ol>
          <a className="pattern-source-link" href={selectedCompanyPattern.official_source_url} target="_blank" rel="noreferrer">View the company source used for this plan</a>
          <p className="field-help">Each round gets its own timer. AURA follows this saved order and question count for your session.</p>
        </section>
      )}

      {!companyPatternId && <div className="resume-field">
        <label htmlFor="practice-section">Practice section</label>
        <select
          id="practice-section"
          value={sectionType}
          onChange={(event) => onSectionTypeChange(event.currentTarget.value as PracticeSectionType)}
        >
          <option value="APTITUDE">Aptitude</option>
          <option value="REASONING">Reasoning</option>
          <option value="DSA">DSA</option>
          <option value="TECHNICAL">Technical / Resume</option>
          <option value="HR">HR</option>
          <option value="COMBINED">Combined assessment</option>
        </select>
        <p className="field-help">
          {sectionType === 'COMBINED'
            ? 'A timed placement-style run through aptitude, reasoning, technical, DSA, and HR practice.'
            : sectionType === 'APTITUDE' || sectionType === 'REASONING'
            ? 'Timed multiple-choice practice with immediate answer explanations.'
            : sectionType === 'DSA'
              ? 'Solve coding problems, run your solution, and get feedback.'
              : sectionType === 'HR'
                ? 'Practice behavioral and workplace interview questions.'
                : 'Practice introductions, experience, and role-specific questions.'}
        </p>
      </div>}

      {!companyPatternId && <div className="resume-field">
        <label htmlFor="practice-time-limit">Time limit</label>
        <select
          id="practice-time-limit"
          value={timeLimitMinutes ?? ''}
          onChange={(event) => onTimeLimitChange(
            event.currentTarget.value ? Number(event.currentTarget.value) : null,
          )}
        >
          <option value="">No time limit</option>
          <option value="15">15 minutes</option>
          <option value="30">30 minutes</option>
          <option value="45">45 minutes</option>
          <option value="60">60 minutes</option>
        </select>
        <p className="field-help">The countdown starts when you begin practice and keeps running if you leave.</p>
      </div>}

      <button
        type="button"
        className="primary-button"
        onClick={onCreateInterview}
        disabled={!targetRole.trim()}
      >
        Create interview
      </button>
    </>
  )
}

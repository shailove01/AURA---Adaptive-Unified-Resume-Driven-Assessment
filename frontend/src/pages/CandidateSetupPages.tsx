import type { ChangeEvent } from 'react'

export type PracticeSectionType = 'APTITUDE' | 'REASONING' | 'DSA' | 'TECHNICAL' | 'HR' | 'COMBINED'

type CandidateResumePageProps = {
  resumeFile: File | null
  onFileChange: (file: File | undefined) => void
  onContinue: () => void
}

type CandidateRolePageProps = {
  resumeText: string
  targetRole: string
  sectionType: PracticeSectionType
  timeLimitMinutes: number | null
  onRoleChange: (role: string) => void
  onSectionTypeChange: (sectionType: PracticeSectionType) => void
  onTimeLimitChange: (minutes: number | null) => void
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
  resumeText,
  targetRole,
  sectionType,
  timeLimitMinutes,
  onRoleChange,
  onSectionTypeChange,
  onTimeLimitChange,
  onChooseDifferentResume,
  onCreateInterview,
}: CandidateRolePageProps) {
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

      <div className="resume-field">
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
      </div>

      <div className="resume-field">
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
      </div>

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

import type { ChangeEvent } from 'react'

type CandidateResumePageProps = {
  resumeFile: File | null
  onFileChange: (file: File | undefined) => void
  onContinue: () => void
}

type CandidateRolePageProps = {
  resumeText: string
  targetRole: string
  codingMode: boolean
  onRoleChange: (role: string) => void
  onCodingModeChange: (enabled: boolean) => void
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
  codingMode,
  onRoleChange,
  onCodingModeChange,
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

      <fieldset className="interview-mode-picker">
        <legend>Practice mode</legend>
        <label className={`interview-mode-option${!codingMode ? ' is-selected' : ''}`}>
          <input
            type="radio"
            name="interview-mode"
            checked={!codingMode}
            onChange={() => onCodingModeChange(false)}
          />
          <span>
            <strong>Standard interview</strong>
            <small>Practice introductions, experience, and role-specific questions.</small>
          </span>
        </label>
        <label className={`interview-mode-option${codingMode ? ' is-selected' : ''}`}>
          <input
            type="radio"
            name="interview-mode"
            checked={codingMode}
            onChange={() => onCodingModeChange(true)}
          />
          <span>
            <strong>Coding interview</strong>
            <small>Solve a coding problem, run your solution, and get adaptive feedback.</small>
          </span>
        </label>
      </fieldset>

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

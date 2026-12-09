import { useRef, useState, type ChangeEvent, type FormEvent } from 'react'
import { createPortal } from 'react-dom'
import { AuraMark } from '../components/AuraAssistantWidget'

type EvidenceReference = {
  source: 'resume' | 'job_description' | 'interview_question' | 'candidate_answer' | 'interview_feedback'
  quote: string
}

type InsightPoint = {
  title: string
  explanation: string
  evidence: EvidenceReference[]
}

type ResumeAnalysis = {
  role_suggestions: InsightPoint[]
  strengths: InsightPoint[]
  improvement_areas: InsightPoint[]
  requirements_to_verify: Array<{
    requirement: string
    job_evidence: EvidenceReference
    resume_evidence: EvidenceReference[]
  }>
  guidance_note: string
}

type ChatMessage = {
  role: 'user' | 'assistant'
  content: string
  evidence?: EvidenceReference[]
}

type APIError = { detail?: string }

type CandidateResumeInsightsPageProps = {
  apiBaseUrl: string
  accessToken: string
}

const MAX_RESUME_SIZE = 10 * 1024 * 1024
const MAX_RESUME_TEXT = 50_000
const MAX_JOB_DESCRIPTION = 25_000
const ACCEPTED_RESUME_TYPES = ['.pdf', '.docx']

function responseError(payload: APIError, fallback: string) {
  return typeof payload.detail === 'string' ? payload.detail : fallback
}

function evidenceSourceLabel(source: EvidenceReference['source']) {
  switch (source) {
    case 'job_description': return 'Job description'
    case 'interview_question': return 'Interview question'
    case 'candidate_answer': return 'Your answer'
    case 'interview_feedback': return 'Practice feedback'
    default: return 'Resume'
  }
}

async function readJson<T>(response: Response): Promise<T> {
  try {
    return await response.json() as T
  } catch {
    return {} as T
  }
}

function EvidenceList({ items }: { items: EvidenceReference[] }) {
  if (!items.length) return null
  return (
    <ul className="resume-insights-evidence">
      {items.map((item, index) => (
        <li key={`${item.source}-${index}`}>
          <span>{evidenceSourceLabel(item.source)}</span>
          <q>{item.quote}</q>
        </li>
      ))}
    </ul>
  )
}

function InsightSection({
  title,
  items,
  emptyText,
}: {
  title: string
  items: InsightPoint[]
  emptyText: string
}) {
  return (
    <section className="resume-insights-section" aria-label={title}>
      <h3>{title}</h3>
      {items.length ? (
        <div className="resume-insights-cards">
          {items.map((item, index) => (
            <article className="resume-insights-card" key={`${item.title}-${index}`}>
              <h4>{item.title}</h4>
              <p>{item.explanation}</p>
              <EvidenceList items={item.evidence} />
            </article>
          ))}
        </div>
      ) : (
        <p className="resume-insights-empty">{emptyText}</p>
      )}
    </section>
  )
}

export function CandidateResumeInsightsPage({
  apiBaseUrl,
  accessToken,
}: CandidateResumeInsightsPageProps) {
  const resumeInput = useRef<HTMLInputElement>(null)
  const [resumeFile, setResumeFile] = useState<File | null>(null)
  const [resumeText, setResumeText] = useState('')
  const [jobDescription, setJobDescription] = useState('')
  const [analysis, setAnalysis] = useState<ResumeAnalysis | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [question, setQuestion] = useState('')
  const [error, setError] = useState('')
  const [isAnalyzing, setIsAnalyzing] = useState(false)
  const [isAsking, setIsAsking] = useState(false)
  const [isCompanionOpen, setIsCompanionOpen] = useState(false)

  const handleResumeChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.currentTarget.files?.[0] ?? null
    setResumeFile(file)
    setResumeText('')
    setAnalysis(null)
    setMessages([])
    setError('')
  }

  const handleAnalyze = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setError('')
    if (!resumeFile) {
      setError('Choose a PDF or DOCX resume to continue.')
      return
    }
    const extension = `.${resumeFile.name.split('.').pop()?.toLowerCase() ?? ''}`
    if (!ACCEPTED_RESUME_TYPES.includes(extension)) {
      setError('Choose a PDF or DOCX resume.')
      return
    }
    if (resumeFile.size > MAX_RESUME_SIZE) {
      setError('Your resume must be 10 MB or smaller.')
      return
    }
    if (jobDescription.trim().length > MAX_JOB_DESCRIPTION) {
      setError('The job description must be 25,000 characters or fewer.')
      return
    }

    setIsAnalyzing(true)
    try {
      const formData = new FormData()
      formData.append('file', resumeFile)
      const parseResponse = await fetch(`${apiBaseUrl}/api/v1/resume/parse`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${accessToken}` },
        body: formData,
      })
      const parseResult = await readJson<{
        extracted_text?: string
        detail?: string
      }>(parseResponse)
      if (!parseResponse.ok || !parseResult.extracted_text) {
        throw new Error(responseError(parseResult, 'Could not read this resume.'))
      }
      if (parseResult.extracted_text.length > MAX_RESUME_TEXT) {
        throw new Error('This resume is too long to analyze. Please use a shorter version.')
      }

      setResumeText(parseResult.extracted_text)
      const analysisResponse = await fetch(`${apiBaseUrl}/api/v1/resume-insights/analyze`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${accessToken}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          resume_text: parseResult.extracted_text,
          job_description: jobDescription.trim() || null,
        }),
      })
      const result = await readJson<ResumeAnalysis & APIError>(analysisResponse)
      if (!analysisResponse.ok) {
        throw new Error(responseError(result, 'Could not analyze this resume.'))
      }
      setAnalysis(result)
      setMessages([])
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Could not analyze this resume.')
    } finally {
      setIsAnalyzing(false)
    }
  }

  const handleAsk = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const trimmedQuestion = question.trim()
    if (!trimmedQuestion || !resumeText || isAsking) return
    setError('')
    const userMessage: ChatMessage = { role: 'user', content: trimmedQuestion }
    const priorHistory = messages.slice(-8).map(({ role, content }) => ({
      role,
      content: content.slice(0, 1_500),
    }))
    setMessages((current) => [...current, userMessage])
    setQuestion('')
    setIsAsking(true)
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/resume-insights/chat`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${accessToken}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          resume_text: resumeText,
          job_description: jobDescription.trim() || null,
          question: trimmedQuestion,
          history: priorHistory,
        }),
      })
      const result = await readJson<{
        answer?: string
        evidence?: EvidenceReference[]
        detail?: string
      }>(response)
      if (!response.ok || !result.answer) {
        throw new Error(responseError(result, 'Could not answer that question.'))
      }
      setMessages((current) => [
        ...current,
        { role: 'assistant', content: result.answer!, evidence: result.evidence ?? [] },
      ])
    } catch (requestError) {
      setMessages((current) => current.filter((message) => message !== userMessage))
      setQuestion(trimmedQuestion)
      setError(requestError instanceof Error ? requestError.message : 'Could not answer that question.')
    } finally {
      setIsAsking(false)
    }
  }

  const handleStartOver = () => {
    if (resumeInput.current) resumeInput.current.value = ''
    setResumeFile(null)
    setResumeText('')
    setJobDescription('')
    setAnalysis(null)
    setMessages([])
    setQuestion('')
    setError('')
  }

  return (
    <div className="resume-insights-page">
      {analysis && (
        <div className="resume-insights-toolbar">
          <button type="button" className="text-button" onClick={handleStartOver}>Analyze another resume</button>
        </div>
      )}

      {!analysis ? (
        <>
          <div className="resume-insights-intro">
            <p className="eyebrow">YOUR RESUME, IN CONTEXT</p>
            <h2>See what your experience supports.</h2>
            <p>Get role suggestions, evidence-backed strengths, and areas to improve. Add a job description for a focused comparison, or leave it blank for general guidance.</p>
          </div>
          <form className="resume-insights-form" onSubmit={(event) => void handleAnalyze(event)}>
            <div className="resume-field">
              <label htmlFor="insights-resume">Your resume</label>
              <input
                id="insights-resume"
                name="resume"
                type="file"
                ref={resumeInput}
                accept=".pdf,.docx"
                onChange={handleResumeChange}
                aria-describedby="insights-resume-help"
              />
              <p className="field-help" id="insights-resume-help">PDF or DOCX · Up to 10 MB</p>
              {resumeFile && <p className="resume-selected" role="status">Selected: {resumeFile.name}</p>}
            </div>
            <div className="resume-field">
              <label htmlFor="insights-job-description">Job description <span>(optional)</span></label>
              <textarea
                id="insights-job-description"
                name="job-description"
                value={jobDescription}
                onChange={(event) => setJobDescription(event.currentTarget.value)}
                maxLength={MAX_JOB_DESCRIPTION}
                rows={7}
                placeholder="Paste a job description to see which requirements your resume supports and what to verify. Leave blank for general role suggestions."
              />
              <p className="field-help">{jobDescription.length.toLocaleString()} / {MAX_JOB_DESCRIPTION.toLocaleString()} characters</p>
            </div>
            <p className="resume-insights-privacy">
              The resume and optional job description are sent to AURA’s backend and Google Gemini to generate this response. This feature does not save them in AURA’s database; your chat stays in this screen and is cleared when you leave it.
            </p>
            {error && <p className="resume-insights-error" role="alert">{error}</p>}
            <button type="submit" className="primary-button" disabled={isAnalyzing}>
              {isAnalyzing ? 'Reading and analyzing…' : 'Analyze resume'}
            </button>
          </form>
        </>
      ) : (
        <>
          <div className="resume-insights-intro">
            <p className="eyebrow">RESUME REVIEW</p>
            <h2>What your resume shows</h2>
          </div>
          <div className="resume-insights-results">
            <InsightSection
              title="Potentially aligned roles"
              items={analysis.role_suggestions}
              emptyText="There is not enough clear resume evidence to suggest roles confidently. Add more detail about your skills and work to get more specific guidance."
            />
            <InsightSection
              title="Strengths supported by your resume"
              items={analysis.strengths}
              emptyText="No strengths could be supported with clear resume excerpts."
            />
            <InsightSection
              title={jobDescription.trim() ? 'Areas to improve for this role' : 'Areas to strengthen in your resume'}
              items={analysis.improvement_areas}
              emptyText="No specific improvement areas could be supported from the text provided."
            />
            {jobDescription.trim() && (
              <section className="resume-insights-section" aria-label="Job requirements to verify">
                <h3>Requirements to verify</h3>
                {analysis.requirements_to_verify.length ? (
                  <div className="resume-insights-cards">
                    {analysis.requirements_to_verify.map((item, index) => (
                      <article className="resume-insights-card" key={`${item.requirement}-${index}`}>
                        <h4>{item.requirement}</h4>
                        <p>The resume does not clearly establish this requirement. Verify it with the employer and add relevant evidence if you have it.</p>
                        <EvidenceList items={[item.job_evidence, ...item.resume_evidence]} />
                      </article>
                    ))}
                  </div>
                ) : (
                  <p className="resume-insights-empty">No specific requirement was flagged for manual verification.</p>
                )}
              </section>
            )}
            <p className="resume-insights-guidance">{analysis.guidance_note}</p>
          </div>

        </>
      )}
      {createPortal(
        <div className={`aura-assistant${isCompanionOpen ? ' is-open' : ''}`}>
          {isCompanionOpen && (
            <section className="aura-assistant-panel resume-companion-panel" aria-labelledby="resume-companion-title" role="dialog">
              <header className="aura-assistant-header">
                <div className="aura-assistant-header-avatar" aria-hidden="true"><AuraMark /></div>
                <div><h2 id="resume-companion-title">Aura</h2><p>Resume companion</p></div>
                <button type="button" className="aura-assistant-close" onClick={() => setIsCompanionOpen(false)} aria-label="Close resume companion">×</button>
              </header>
              <div className="aura-assistant-body" aria-live="polite">
                <p className="resume-companion-hint">Ask about roles, strengths, or a job description. Aura will stick to details it can support from your resume.</p>
                {!resumeText && <p className="resume-insights-chat-pending">Analyze a resume first so Aura can answer from its contents.</p>}
                {messages.map((message, index) => (
                  <article className={`resume-insights-chat-message is-${message.role}`} key={`${message.role}-${index}`}>
                    <strong>{message.role === 'user' ? 'You' : 'AURA'}</strong><p>{message.content}</p>
                    {message.evidence && <EvidenceList items={message.evidence} />}
                  </article>
                ))}
                {isAsking && <p role="status" className="resume-insights-chat-pending">Checking the resume evidence…</p>}
                {error && <p className="resume-insights-error" role="alert">{error}</p>}
              </div>
              <form className="resume-insights-chat-form resume-companion-form" onSubmit={(event) => void handleAsk(event)}>
                <label className="sr-only" htmlFor="resume-insights-question">Ask a question about your resume</label>
                <input id="resume-insights-question" autoComplete="off" value={question} onChange={(event) => setQuestion(event.currentTarget.value)} maxLength={1_000} placeholder="Ask Aura about your resume…" disabled={!resumeText || isAsking} />
                <button type="submit" className="primary-button" disabled={!resumeText || isAsking || !question.trim()}>{isAsking ? 'Thinking…' : 'Ask'}</button>
              </form>
            </section>
          )}
          <button type="button" className="aura-assistant-launcher" aria-expanded={isCompanionOpen} aria-label="Open resume companion" onClick={() => setIsCompanionOpen((open) => !open)}>
            <span className="aura-assistant-launcher-orbit aura-assistant-launcher-orbit--one" aria-hidden="true" />
            <span className="aura-assistant-launcher-orbit aura-assistant-launcher-orbit--two" aria-hidden="true" />
            <AuraMark /><span className="aura-assistant-launcher-label">Resume companion</span>
          </button>
        </div>,
        document.body,
      )}
    </div>
  )
}

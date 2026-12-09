import { useEffect, useId, useRef, useState } from 'react'

type EvidenceReference = {
  source: 'candidate_answer'
  quote: string
}

type AnswerSuggestion = {
  turnId: string
  stage: string
  suggested_answer: string
  key_improvements: string[]
  evidence: EvidenceReference[]
}

type AuraAssistantWidgetProps = {
  suggestion: AnswerSuggestion | null
  isGeneratingSuggestion: boolean
  suggestionError: string
  onRetrySuggestion: () => void
}

function Evidence({ items }: { items: EvidenceReference[] }) {
  if (!items.length) return null
  return (
    <ul className="aura-assistant-evidence">
      {items.map((item, index) => (
        <li key={`answer-${index}`}>
          <span>Your answer</span>
          <q>{item.quote}</q>
        </li>
      ))}
    </ul>
  )
}

export function AuraAssistantWidget({
  suggestion,
  isGeneratingSuggestion,
  suggestionError,
  onRetrySuggestion,
}: AuraAssistantWidgetProps) {
  const [isOpen, setIsOpen] = useState(false)
  const launcher = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (suggestion || isGeneratingSuggestion || suggestionError) setIsOpen(true)
  }, [suggestion, isGeneratingSuggestion, suggestionError])

  useEffect(() => {
    if (!isOpen) return
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setIsOpen(false)
        launcher.current?.focus()
      }
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [isOpen])

  const suggestionLabel = suggestion?.stage === 'CODING'
    ? 'A clearer solution approach'
    : 'A stronger way to answer'

  return (
    <div className={`aura-assistant${isOpen ? ' is-open' : ''}`}>
      {isOpen && (
        <section id="aura-assistant-panel" className="aura-assistant-panel" aria-labelledby="aura-assistant-title" role="dialog">
          <header className="aura-assistant-header">
            <div className="aura-assistant-header-avatar" aria-hidden="true"><AuraMark /></div>
            <div>
              <h2 id="aura-assistant-title">Aura</h2>
              <p>Your answer coach</p>
            </div>
            <button type="button" className="aura-assistant-close" onClick={() => setIsOpen(false)} aria-label="Close Aura suggestion">
              <svg viewBox="0 0 20 20" aria-hidden="true"><path d="m5 5 10 10M15 5 5 15" /></svg>
            </button>
          </header>

          <div className="aura-assistant-body" aria-live="polite">
            {isGeneratingSuggestion && <p className="aura-assistant-status" role="status">Aura is reviewing your answer…</p>}
            {suggestion && (
              <article className="aura-answer-suggestion">
                <p className="aura-answer-suggestion-label">{suggestionLabel}</p>
                {suggestion.stage === 'CODING'
                  ? <pre>{suggestion.suggested_answer}</pre>
                  : <p className="aura-answer-suggestion-text">{suggestion.suggested_answer}</p>}
                {suggestion.key_improvements.length > 0 && (
                  <div>
                    <strong>What makes it clearer</strong>
                    <ul>{suggestion.key_improvements.map((item, index) => <li key={index}>{item}</li>)}</ul>
                  </div>
                )}
                <Evidence items={suggestion.evidence} />
                <small>Use only details that are true for you. Add your own real examples where needed.</small>
              </article>
            )}
            {suggestionError && (
              <div className="aura-assistant-error" role="status">
                <p>{suggestionError}</p>
                <button type="button" onClick={onRetrySuggestion} disabled={isGeneratingSuggestion}>Try again</button>
              </div>
            )}
          </div>
        </section>
      )}

      <button
        ref={launcher}
        type="button"
        className="aura-assistant-launcher"
        aria-expanded={isOpen}
        aria-controls={isOpen ? 'aura-assistant-panel' : undefined}
        aria-label={isOpen ? 'Close Aura answer coach' : 'Open Aura answer coach'}
        onClick={() => setIsOpen((open) => !open)}
      >
        <span className="aura-assistant-launcher-orbit aura-assistant-launcher-orbit--one" aria-hidden="true" />
        <span className="aura-assistant-launcher-orbit aura-assistant-launcher-orbit--two" aria-hidden="true" />
        <AuraMark />
        <span className="aura-assistant-launcher-label">Aura’s suggestion</span>
      </button>
    </div>
  )
}

export function AuraMark() {
  const gradientPrefix = useId().replace(/:/g, '')
  const faceGradientId = `${gradientPrefix}-aura-face`
  const cheekGradientId = `${gradientPrefix}-aura-cheek`
  return (
    <svg viewBox="0 0 72 72" className="aura-assistant-mark" aria-hidden="true">
      <defs>
        <radialGradient id={faceGradientId} cx="35%" cy="24%" r="76%"><stop offset="0" stopColor="#f0ffe9" /><stop offset="0.44" stopColor="#9ae8ad" /><stop offset="1" stopColor="#2e9470" /></radialGradient>
        <linearGradient id={cheekGradientId} x1="0" x2="1" y1="0" y2="1"><stop offset="0" stopColor="#fff4a8" /><stop offset="1" stopColor="#ffbd39" /></linearGradient>
      </defs>
      <ellipse cx="36" cy="60" rx="19" ry="5" fill="#020c09" opacity="0.24" />
      <path d="M14 36c0-13 9-23 22-23s22 10 22 23-9 23-22 23S14 49 14 36Z" fill={`url(#${faceGradientId})`} stroke="#d4ffe0" strokeOpacity=".55" strokeWidth="1.5" />
      <path d="M22 29c2-7 8-12 16-12" fill="none" stroke="#fff" strokeLinecap="round" strokeOpacity=".72" strokeWidth="3" />
      <ellipse cx="29" cy="36" rx="2.3" ry="3.2" fill="#17382c" /><ellipse cx="43" cy="36" rx="2.3" ry="3.2" fill="#17382c" />
      <path d="M31 44c3 3 7 3 10 0" fill="none" stroke="#17382c" strokeLinecap="round" strokeWidth="2.2" />
      <circle cx="23" cy="42" r="3.2" fill={`url(#${cheekGradientId})`} opacity=".9" /><circle cx="49" cy="42" r="3.2" fill={`url(#${cheekGradientId})`} opacity=".9" />
      <path d="M48 13c2.2-5.2 4.1-7.2 7-9-1.3 3.8-1 6.6 2 9.1-3.7-.5-6.3-.2-9 2.5.4-1 .5-1.7 0-2.6Z" fill="#ffd34e" />
      <circle cx="57" cy="16" r="3" fill="#27c8c8" stroke="#d0fffa" strokeWidth="1.2" />
    </svg>
  )
}

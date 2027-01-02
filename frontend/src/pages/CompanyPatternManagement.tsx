import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'

type PatternSection = {
  section_type: 'APTITUDE' | 'REASONING' | 'DSA' | 'TECHNICAL' | 'HR'
  time_limit_seconds: number
  question_count: number
}

type CompanyPattern = {
  id: string
  company_name: string
  role_family: string
  official_source_url: string
  sections: PatternSection[]
  version: number
  status: 'DRAFT' | 'PUBLISHED' | 'REVIEW_REQUIRED'
  checked_at: string | null
  source_changed: boolean
}

type CompanyPatternVersion = {
  version: number
  sections: PatternSection[]
  published_at: string
}

const SECTION_OPTIONS: PatternSection['section_type'][] = ['APTITUDE', 'REASONING', 'DSA', 'TECHNICAL', 'HR']

type Props = { apiBaseUrl: string; accessToken: string }

export function CompanyPatternManagement({ apiBaseUrl, accessToken }: Props) {
  const [patterns, setPatterns] = useState<CompanyPattern[]>([])
  const [companyName, setCompanyName] = useState('')
  const [roleFamily, setRoleFamily] = useState('')
  const [sourceUrl, setSourceUrl] = useState('')
  const [sectionPlan, setSectionPlan] = useState<PatternSection[]>([])
  const [editingId, setEditingId] = useState('')
  const [versions, setVersions] = useState<CompanyPatternVersion[]>([])
  const [activeVersionsId, setActiveVersionsId] = useState('')
  const [busyId, setBusyId] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const autoCheckedIds = useRef(new Set<string>())

  const loadPatterns = useCallback(async (signal?: AbortSignal) => {
    const response = await fetch(`${apiBaseUrl}/api/v1/admin/company-patterns`, {
      headers: { Authorization: `Bearer ${accessToken}` },
      signal,
    })
    const result = await response.json()
    if (!response.ok) throw new Error(result.detail ?? 'Could not load company patterns.')
    setPatterns(result)
  }, [apiBaseUrl, accessToken])

  useEffect(() => {
    const controller = new AbortController()
    fetch(`${apiBaseUrl}/api/v1/admin/company-patterns`, {
      headers: { Authorization: `Bearer ${accessToken}` },
      signal: controller.signal,
    })
      .then(async (response) => {
        const result = await response.json()
        if (!response.ok) throw new Error(result.detail ?? 'Could not load company patterns.')
        return result as CompanyPattern[]
      })
      .then((result) => { if (!controller.signal.aborted) setPatterns(result) })
      .catch((requestError: unknown) => {
        if (!controller.signal.aborted) setError(requestError instanceof Error ? requestError.message : 'Could not load company patterns.')
      })
      .finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [loadPatterns, apiBaseUrl, accessToken])

  useEffect(() => {
    const dayInMs = 24 * 60 * 60 * 1000
    const duePatterns = patterns.filter((pattern) => {
      const lastCheck = pattern.checked_at ? Date.parse(pattern.checked_at) : 0
      return Date.now() - lastCheck >= dayInMs && !autoCheckedIds.current.has(pattern.id)
    })
    if (duePatterns.length === 0) return

    for (const pattern of duePatterns) autoCheckedIds.current.add(pattern.id)
    void Promise.allSettled(duePatterns.map((pattern) => fetch(
      `${apiBaseUrl}/api/v1/admin/company-patterns/${pattern.id}/check-source`,
      { method: 'POST', headers: { Authorization: `Bearer ${accessToken}` } },
    ))).then(async (results) => {
      const checked = await Promise.all(results.map(async (result) => {
        if (result.status !== 'fulfilled' || !result.value.ok) return false
        const body = await result.value.json()
        return body.source_changed === true
      }))
      const changed = checked.some(Boolean)
      await loadPatterns()
      if (changed) setNotice('An official source changed. Review the flagged company pattern before publishing a new version.')
    }).catch(() => undefined)
  }, [patterns, apiBaseUrl, accessToken, loadPatterns])

  function resetForm() {
    setEditingId('')
    setCompanyName('')
    setRoleFamily('')
    setSourceUrl('')
    setSectionPlan([])
  }

  function updateSection(index: number, update: Partial<PatternSection>) {
    setSectionPlan((current) => current.map((section, sectionIndex) =>
      sectionIndex === index ? { ...section, ...update } : section,
    ))
  }

  function moveSection(index: number, direction: -1 | 1) {
    const nextIndex = index + direction
    if (nextIndex < 0 || nextIndex >= sectionPlan.length) return
    setSectionPlan((current) => {
      const next = [...current]
      ;[next[index], next[nextIndex]] = [next[nextIndex], next[index]]
      return next
    })
  }

  async function saveDraft(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (sectionPlan.length === 0) {
      setError('Add at least one round to the company plan.')
      return
    }

    setBusyId(editingId || 'new')
    setError('')
    setNotice('')
    try {
      const response = await fetch(
        editingId
          ? `${apiBaseUrl}/api/v1/admin/company-patterns/${editingId}`
          : `${apiBaseUrl}/api/v1/admin/company-patterns`,
        {
          method: editingId ? 'PATCH' : 'POST',
          headers: { Authorization: `Bearer ${accessToken}`, 'Content-Type': 'application/json' },
          body: JSON.stringify({
            company_name: companyName,
            role_family: roleFamily,
            official_source_url: sourceUrl,
            sections: sectionPlan,
          }),
        },
      )
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail ?? 'Could not save the draft.')
      await loadPatterns()
      resetForm()
      setNotice('Draft saved. Publish it after reviewing the source and section plan.')
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Could not save the draft.')
    } finally {
      setBusyId('')
    }
  }

  async function patternAction(pattern: CompanyPattern, action: 'check-source' | 'publish') {
    setBusyId(pattern.id)
    setError('')
    setNotice('')
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/admin/company-patterns/${pattern.id}/${action}`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${accessToken}` },
      })
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail ?? 'The action could not be completed.')
      await loadPatterns()
      setNotice(action === 'check-source'
        ? result.source_changed
          ? `The official source changed. Review ${pattern.company_name} before publishing a new version.`
          : 'The source was checked; no change was detected.'
        : `Published ${pattern.company_name} pattern version ${result.version}.`)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'The action could not be completed.')
    } finally {
      setBusyId('')
    }
  }

  async function loadVersions(pattern: CompanyPattern) {
    if (activeVersionsId === pattern.id) {
      setActiveVersionsId('')
      setVersions([])
      return
    }
    setBusyId(pattern.id)
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/admin/company-patterns/${pattern.id}/versions`, {
        headers: { Authorization: `Bearer ${accessToken}` },
      })
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail ?? 'Could not load versions.')
      setVersions(result)
      setActiveVersionsId(pattern.id)
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Could not load versions.')
    } finally {
      setBusyId('')
    }
  }

  return (
    <section className="admin-user-management" aria-labelledby="company-pattern-heading">
      <h2 id="company-pattern-heading">Company practice patterns</h2>
      <p className="management-help">
        Build the rounds in the order candidates should complete them. Use the latest official placement notice for the selected batch; AURA checks its source daily and flags changes for review.
      </p>
      {error && <p className="feedback-error" role="alert">{error}</p>}
      {notice && <p className="feedback-success" role="status">{notice}</p>}

      <form className="company-pattern-form" onSubmit={(event) => void saveDraft(event)}>
        <h3>{editingId ? 'Edit draft' : 'Add a company pattern'}</h3>
        <label htmlFor="pattern-company">Company</label>
        <input id="pattern-company" value={companyName} onChange={(event) => setCompanyName(event.currentTarget.value)} maxLength={120} required />
        <label htmlFor="pattern-role-family">Role family</label>
        <input id="pattern-role-family" value={roleFamily} onChange={(event) => setRoleFamily(event.currentTarget.value)} maxLength={120} placeholder="Software engineering" required />
        <label htmlFor="pattern-source">Official source URL</label>
        <input id="pattern-source" type="url" value={sourceUrl} onChange={(event) => setSourceUrl(event.currentTarget.value)} placeholder="https://company.example/careers" required />
        <div className="pattern-builder-heading">
          <div><h4>Assessment rounds</h4><p>Add the rounds candidates will actually face, in order.</p></div>
          <button
            type="button"
            className="secondary-button"
            disabled={sectionPlan.length >= SECTION_OPTIONS.length}
            onClick={() => setSectionPlan((current) => {
              const nextType = SECTION_OPTIONS.find((type) => !current.some((section) => section.section_type === type))
              return nextType ? [...current, { section_type: nextType, time_limit_seconds: 900, question_count: 10 }] : current
            })}
          >
            Add round
          </button>
        </div>
        {sectionPlan.length === 0 ? (
          <p className="pattern-builder-empty">No rounds yet. Add each round from the current company placement notice.</p>
        ) : (
          <ol className="pattern-builder-list">
            {sectionPlan.map((section, index) => (
              <li className="pattern-builder-row" key={`${index}-${section.section_type}`}>
                <span className="pattern-builder-number">{String(index + 1).padStart(2, '0')}</span>
                <label>Round type
                  <select value={section.section_type} onChange={(event) => updateSection(index, { section_type: event.currentTarget.value as PatternSection['section_type'] })}>
                    {SECTION_OPTIONS.map((option) => (
                      <option
                        key={option}
                        value={option}
                        disabled={sectionPlan.some((item, itemIndex) => itemIndex !== index && item.section_type === option)}
                      >
                        {option}
                      </option>
                    ))}
                  </select>
                </label>
                <label>Time (minutes)
                  <input type="number" min={1} max={240} value={section.time_limit_seconds / 60} onChange={(event) => updateSection(index, { time_limit_seconds: Number(event.currentTarget.value) * 60 })} required />
                </label>
                <label>Questions
                  <input type="number" min={1} max={100} value={section.question_count} onChange={(event) => updateSection(index, { question_count: Number(event.currentTarget.value) })} required />
                </label>
                <div className="pattern-builder-actions" aria-label={`Round ${index + 1} controls`}>
                  <button type="button" className="text-button" disabled={index === 0} onClick={() => moveSection(index, -1)} aria-label={`Move round ${index + 1} up`}>↑</button>
                  <button type="button" className="text-button" disabled={index === sectionPlan.length - 1} onClick={() => moveSection(index, 1)} aria-label={`Move round ${index + 1} down`}>↓</button>
                  <button type="button" className="text-button" onClick={() => setSectionPlan((current) => current.filter((_, sectionIndex) => sectionIndex !== index))}>Remove</button>
                </div>
              </li>
            ))}
          </ol>
        )}
        <div className="admin-user-actions">
          <button className="primary-button" type="submit" disabled={busyId !== ''}>{busyId ? 'Saving…' : editingId ? 'Save draft' : 'Create draft'}</button>
          {editingId && <button className="text-button" type="button" onClick={resetForm}>Cancel edit</button>}
        </div>
      </form>

      <div className="company-pattern-list" aria-live="polite">
        {loading ? <p role="status">Loading patterns…</p> : patterns.length === 0 ? <p>No company patterns yet. Add a draft above.</p> : patterns.map((pattern) => (
          <article className="company-pattern-card" key={pattern.id}>
            <div className="company-pattern-heading">
              <div><h3>{pattern.company_name} · {pattern.role_family}</h3><p>Version {pattern.version || 'Not published'} · {pattern.status.replace('_', ' ').toLowerCase()}</p></div>
              {pattern.source_changed && <span className="pattern-review-badge">Source changed</span>}
            </div>
            <p>{pattern.sections.map((section) => `${section.section_type} · ${Math.ceil(section.time_limit_seconds / 60)} min · ${section.question_count} questions`).join(' / ')}</p>
            <a href={pattern.official_source_url} target="_blank" rel="noreferrer">Open official source</a>
            <div className="admin-user-actions">
              <button type="button" className="secondary-button" disabled={busyId !== ''} onClick={() => void patternAction(pattern, 'check-source')}>Check source</button>
              <button type="button" className="secondary-button" disabled={busyId !== ''} onClick={() => {
                setEditingId(pattern.id)
                setCompanyName(pattern.company_name)
                setRoleFamily(pattern.role_family)
                setSourceUrl(pattern.official_source_url)
                setSectionPlan(pattern.sections)
              }}>Edit draft</button>
              <button type="button" className="primary-button" disabled={busyId !== ''} onClick={() => void patternAction(pattern, 'publish')}>Review and publish</button>
              <button type="button" className="text-button" disabled={busyId !== ''} onClick={() => void loadVersions(pattern)}>Version history</button>
            </div>
            {activeVersionsId === pattern.id && <ol className="company-pattern-versions">{versions.map((entry) => <li key={entry.version}>Version {entry.version} · {new Date(entry.published_at).toLocaleDateString()} · {entry.sections.length} sections</li>)}</ol>}
          </article>
        ))}
      </div>
    </section>
  )
}

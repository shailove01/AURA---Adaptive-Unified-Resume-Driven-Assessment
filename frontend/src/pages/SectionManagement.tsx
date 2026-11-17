import { useCallback, useEffect, useState, type FormEvent } from 'react'

type Section = {
  id: string
  name: string
  mentor_user_id: string | null
  mentor_name: string | null
  student_count: number
}

type Account = {
  id: string
  full_name: string
  email: string
  is_admin: boolean
  is_faculty: boolean
  is_active: boolean
  section_id: string | null
}

type SectionStudent = {
  id: string
  full_name: string
  email: string
  is_active: boolean
  total_interviews: number
  completed_interviews: number
  average_score: number | null
  growth_points: number | null
}

type SectionManagementProps = {
  apiBaseUrl: string
  accessToken: string
}

async function responseError(response: Response, fallback: string) {
  try {
    const body: { detail?: string } = await response.json()
    return body.detail ?? fallback
  } catch {
    return fallback
  }
}

export function SectionManagement({ apiBaseUrl, accessToken }: SectionManagementProps) {
  const [sections, setSections] = useState<Section[]>([])
  const [accounts, setAccounts] = useState<Account[]>([])
  const [faculty, setFaculty] = useState<Account[]>([])
  const [sectionName, setSectionName] = useState('')
  const [newSectionMentor, setNewSectionMentor] = useState('')
  const [sectionMentors, setSectionMentors] = useState<Record<string, string>>({})
  const [studentSections, setStudentSections] = useState<Record<string, string>>({})
  const [search, setSearch] = useState('')
  const [isLoading, setIsLoading] = useState(true)
  const [savingId, setSavingId] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [rosterSectionId, setRosterSectionId] = useState('')
  const [roster, setRoster] = useState<SectionStudent[]>([])
  const [rosterLoading, setRosterLoading] = useState(false)

  const fetchStructure = useCallback(async (signal?: AbortSignal) => {
    const headers = { Authorization: `Bearer ${accessToken}` }
    const [sectionResponse, accountResponse, facultyResponse] = await Promise.all([
      fetch(`${apiBaseUrl}/api/v1/admin/sections`, { headers, signal }),
      fetch(`${apiBaseUrl}/api/v1/admin/users?include_inactive=true`, { headers, signal }),
      fetch(`${apiBaseUrl}/api/v1/admin/faculty`, { headers, signal }),
    ])
    if (!sectionResponse.ok) throw new Error(await responseError(sectionResponse, 'Could not load sections.'))
    if (!accountResponse.ok) throw new Error(await responseError(accountResponse, 'Could not load accounts.'))
    if (!facultyResponse.ok) throw new Error(await responseError(facultyResponse, 'Could not load faculty.'))
    const [nextSections, nextAccounts, nextFaculty] = await Promise.all([
      sectionResponse.json() as Promise<Section[]>,
      accountResponse.json() as Promise<Account[]>,
      facultyResponse.json() as Promise<Account[]>,
    ])
    return { nextSections, nextAccounts, nextFaculty }
  }, [accessToken, apiBaseUrl])

  const applyStructure = useCallback(({ nextSections, nextAccounts, nextFaculty }: Awaited<ReturnType<typeof fetchStructure>>) => {
    setSections(nextSections)
    setAccounts(nextAccounts.filter((account) => !account.is_admin && !account.is_faculty))
    setFaculty(nextFaculty)
    setSectionMentors(Object.fromEntries(nextSections.map((section) => [section.id, section.mentor_user_id ?? ''])))
    setStudentSections(Object.fromEntries(nextAccounts.map((account) => [account.id, account.section_id ?? ''])))
  }, [])

  const loadStructure = useCallback(async (signal?: AbortSignal) => {
    setError('')
    setIsLoading(true)
    try {
      applyStructure(await fetchStructure(signal))
    } catch (loadError) {
      if (signal?.aborted || (loadError instanceof DOMException && loadError.name === 'AbortError')) return
      setError(loadError instanceof Error ? loadError.message : 'Could not load college structure.')
    } finally {
      if (!signal?.aborted) setIsLoading(false)
    }
  }, [applyStructure, fetchStructure])

  useEffect(() => {
    const controller = new AbortController()
    fetchStructure(controller.signal)
      .then((structure) => {
        if (!controller.signal.aborted) applyStructure(structure)
      })
      .catch((loadError: unknown) => {
        if (!controller.signal.aborted) {
          setError(loadError instanceof Error ? loadError.message : 'Could not load college structure.')
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setIsLoading(false)
      })
    return () => controller.abort()
  }, [applyStructure, fetchStructure])

  async function handleCreateSection(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (savingId) return
    setSavingId('create')
    setError('')
    setNotice('')
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/admin/sections`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${accessToken}`, 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: sectionName.trim(), mentor_user_id: newSectionMentor || null }),
      })
      if (!response.ok) throw new Error(await responseError(response, 'Could not create section.'))
      const created: Section = await response.json()
      setSectionName('')
      setNewSectionMentor('')
      setNotice(`${created.name} section created.`)
      await loadStructure()
    } catch (createError) {
      setError(createError instanceof Error ? createError.message : 'Could not create section.')
    } finally {
      setSavingId('')
    }
  }

  async function saveSectionMentor(section: Section) {
    if (savingId) return
    setSavingId(section.id)
    setError('')
    setNotice('')
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/admin/sections/${section.id}`, {
        method: 'PATCH',
        headers: { Authorization: `Bearer ${accessToken}`, 'Content-Type': 'application/json' },
        body: JSON.stringify({ mentor_user_id: sectionMentors[section.id] || null }),
      })
      if (!response.ok) throw new Error(await responseError(response, 'Could not update section mentor.'))
      setNotice(`Mentor assignment saved for ${section.name}.`)
      await loadStructure()
    } catch (saveError) {
      setError(saveError instanceof Error ? saveError.message : 'Could not update section mentor.')
    } finally {
      setSavingId('')
    }
  }

  async function saveStudentSection(account: Account) {
    if (savingId) return
    setSavingId(account.id)
    setError('')
    setNotice('')
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/admin/users/${account.id}/section`, {
        method: 'PATCH',
        headers: { Authorization: `Bearer ${accessToken}`, 'Content-Type': 'application/json' },
        body: JSON.stringify({ section_id: studentSections[account.id] || null }),
      })
      if (!response.ok) throw new Error(await responseError(response, 'Could not update student section.'))
      setNotice(`Section saved for ${account.full_name}.`)
      await loadStructure()
    } catch (saveError) {
      setError(saveError instanceof Error ? saveError.message : 'Could not update student section.')
    } finally {
      setSavingId('')
    }
  }

  async function toggleRoster(section: Section) {
    if (rosterSectionId === section.id) {
      setRosterSectionId('')
      setRoster([])
      return
    }
    setRosterSectionId(section.id)
    setRosterLoading(true)
    setError('')
    try {
      const response = await fetch(`${apiBaseUrl}/api/v1/admin/sections/${section.id}/students`, {
        headers: { Authorization: `Bearer ${accessToken}` },
      })
      if (!response.ok) throw new Error(await responseError(response, 'Could not load this section’s students.'))
      setRoster(await response.json() as SectionStudent[])
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : 'Could not load this section’s students.')
      setRoster([])
    } finally {
      setRosterLoading(false)
    }
  }

  const visibleAccounts = accounts.filter((account) => {
    const query = search.trim().toLowerCase()
    return !query || account.full_name.toLowerCase().includes(query) || account.email.toLowerCase().includes(query)
  })

  return (
    <section className="section-management" aria-labelledby="section-management-heading">
      <div className="section-management-heading">
        <div>
          <h3 id="section-management-heading">Sections and mentors</h3>
          <p>Create student groups, assign a faculty mentor, and place candidates into their section.</p>
        </div>
        <button type="button" className="secondary-button" disabled={isLoading || Boolean(savingId)} onClick={() => void loadStructure()}>
          {isLoading ? 'Loading…' : 'Refresh'}
        </button>
      </div>

      <form className="section-create-form" onSubmit={(event) => void handleCreateSection(event)}>
        <label>
          Section name
          <input value={sectionName} onChange={(event) => setSectionName(event.currentTarget.value)} maxLength={120} placeholder="For example, MCA · Section A" required />
        </label>
        <label>
          Mentor
          <select value={newSectionMentor} onChange={(event) => setNewSectionMentor(event.currentTarget.value)}>
            <option value="">Assign later</option>
            {faculty.map((mentor) => <option key={mentor.id} value={mentor.id}>{mentor.full_name}</option>)}
          </select>
        </label>
        <button type="submit" className="primary-button" disabled={Boolean(savingId)}>{savingId === 'create' ? 'Creating…' : 'Create section'}</button>
      </form>

      {sections.length > 0 ? (
        <div className="section-group-list">
          {sections.map((section) => (
            <article className="section-group-card" key={section.id}>
              <div>
                <strong>{section.name}</strong>
                <span>{section.student_count} students · {section.mentor_name ?? 'No mentor assigned'}</span>
              </div>
              <label>
                Faculty mentor
                <select value={sectionMentors[section.id] ?? ''} onChange={(event) => {
                  const mentorUserId = event.currentTarget.value
                  setSectionMentors((current) => ({ ...current, [section.id]: mentorUserId }))
                }}>
                  <option value="">No mentor</option>
                  {faculty.map((mentor) => <option key={mentor.id} value={mentor.id}>{mentor.full_name}</option>)}
                </select>
              </label>
              <button type="button" className="secondary-button" disabled={Boolean(savingId)} onClick={() => void saveSectionMentor(section)}>
                {savingId === section.id ? 'Saving…' : 'Save mentor'}
              </button>
              <button type="button" className="text-button section-roster-toggle" onClick={() => void toggleRoster(section)}>
                {rosterSectionId === section.id ? 'Hide students' : 'View student progress'}
              </button>
              {rosterSectionId === section.id && (
                <div className="section-roster" aria-live="polite">
                  {rosterLoading ? <p role="status">Loading student progress…</p> : roster.length === 0 ? <p>No students are assigned to this section yet.</p> : (
                    roster.map((student) => (
                      <div className="section-roster-row" key={student.id}>
                        <div><strong>{student.full_name}</strong><span>{student.email}{student.is_active ? '' : ' · Paused'}</span></div>
                        <span>{student.completed_interviews}/{student.total_interviews} completed</span>
                        <span>Average {student.average_score === null ? '—' : student.average_score.toFixed(1)}</span>
                        <span>Growth {student.growth_points === null ? '—' : `${student.growth_points > 0 ? '+' : ''}${student.growth_points.toFixed(1)}`}</span>
                      </div>
                    ))
                  )}
                </div>
              )}
            </article>
          ))}
        </div>
      ) : !isLoading ? (
        <p className="section-management-empty">No sections yet. Create the first section above.</p>
      ) : null}

      <div className="section-student-heading">
        <div>
          <h4>Student section assignments</h4>
          <p>Each candidate belongs to one section at a time.</p>
        </div>
        <input type="search" value={search} onChange={(event) => setSearch(event.currentTarget.value)} placeholder="Find a student" aria-label="Find a student to assign to a section" />
      </div>
      {visibleAccounts.length === 0 ? (
        <p className="section-management-empty">{accounts.length ? 'No students match that search.' : 'No candidate accounts are available yet.'}</p>
      ) : (
        <div className="section-student-list">
          {visibleAccounts.map((account) => (
            <div className="section-student-row" key={account.id}>
              <div><strong>{account.full_name}</strong><span>{account.email}{!account.is_active ? ' · Paused' : ''}</span></div>
              <select aria-label={`Section for ${account.full_name}`} value={studentSections[account.id] ?? ''} onChange={(event) => {
                const sectionId = event.currentTarget.value
                setStudentSections((current) => ({ ...current, [account.id]: sectionId }))
              }}>
                <option value="">No section</option>
                {sections.map((section) => <option key={section.id} value={section.id}>{section.name}</option>)}
              </select>
              <button type="button" className="secondary-button" disabled={Boolean(savingId)} onClick={() => void saveStudentSection(account)}>
                {savingId === account.id ? 'Saving…' : 'Save'}
              </button>
            </div>
          ))}
        </div>
      )}
      {(error || notice) && <p className={`section-management-feedback${error ? ' is-error' : ''}`} role={error ? 'alert' : 'status'}>{error || notice}</p>}
    </section>
  )
}

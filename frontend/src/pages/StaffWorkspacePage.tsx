import { useState } from 'react'
import { AdminCandidateReviewPage } from './AdminCandidateReviewPage'
import { FacultyInvitationManagement } from './FacultyInvitationManagement'
import { SectionManagement } from './SectionManagement'
import { FacultyMentorWorkspace } from './FacultyMentorWorkspace'
import { CompanyPatternManagement } from './CompanyPatternManagement'
import type {
  AdminCandidate,
  AdminCandidatePerformance,
  CandidateInterviewPerformance,
} from './AdminCandidateReviewPage'

type StaffUser = {
  full_name: string
  is_admin: boolean
  is_faculty: boolean
}

type StaffInterview = {
  id: string
  candidate_name: string
  role: string
  faculty_user_id: string | null
}

type StaffTurn = {
  id: string
  sequence_number: number
  question_text: string
  candidate_answer: string | null
  score: number | null
  feedback: string | null
}

type FacultyUser = {
  id: string
  full_name: string
  email: string
}

type ManagedUser = FacultyUser & {
  is_admin: boolean
  is_faculty: boolean
  is_active: boolean
}

type AdminDashboard = {
  total_users: number
  active_users: number
  total_interviews: number
  active_interviews: number
  completed_interviews: number
  total_answered_turns: number
  average_score: number | null
}

type StaffWorkspacePageProps = {
  apiBaseUrl: string
  accessToken: string
  user: StaffUser
  route: string
  selectedReport: StaffInterview | null
  candidateId: string | null
  candidates: AdminCandidate[]
  candidateTotal: number
  candidateSearch: string
  candidatePerformance: AdminCandidatePerformance | null
  isLoadingCandidates: boolean
  isLoadingMoreCandidates: boolean
  isLoadingCandidatePerformance: boolean
  candidateError: string
  adminDashboard: AdminDashboard | null
  isLoadingAdminDashboard: boolean
  reportTurns: StaffTurn[]
  isLoadingReports: boolean
  isLoadingTurns: boolean
  isLoadingMoreReports: boolean
  hasMoreReports: boolean
  reportInterviews: StaffInterview[]
  facultyUsers: FacultyUser[]
  facultySelections: Record<string, string>
  adminUserQuery: string
  adminUsers: ManagedUser[]
  userSavingId: string
  assignmentSavingId: string
  reportBackLabel: string
  onNavigate: (path: '/admin/home' | '/admin/candidates' | '/admin/reports' | '/admin/users' | '/admin/company-patterns' | '/faculty/reports') => void
  onLogout: () => void
  onBackToReports: () => void
  onOpenReport: (interview: StaffInterview) => void
  onOpenCandidateInterview: (interview: CandidateInterviewPerformance, candidateId: string) => void
  onOpenCandidate: (candidateId: string) => void
  onBackToCandidates: () => void
  onCandidateSearchChange: (query: string) => void
  onLoadMoreCandidates: () => void
  onRetryCandidates: () => void
  onRetryCandidatePerformance: () => void
  onLoadMoreReports: () => void
  onFacultySelection: (interviewId: string, facultyUserId: string) => void
  onAssignFaculty: (interview: StaffInterview) => void
  onAdminUserQueryChange: (query: string) => void
  onUpdateUser: (user: ManagedUser, details: { full_name: string; email: string }) => Promise<boolean>
  onUserActiveChange: (user: ManagedUser, isActive: boolean) => Promise<boolean>
}

function getAccountRole(user: ManagedUser): string {
  if (user.is_admin && user.is_faculty) return 'Administrator · Faculty'
  if (user.is_admin) return 'Administrator'
  if (user.is_faculty) return 'Faculty'
  return 'Candidate'
}

export function StaffWorkspacePage({
  apiBaseUrl,
  accessToken,
  user,
  route,
  selectedReport,
  candidateId,
  candidates,
  candidateTotal,
  candidateSearch,
  candidatePerformance,
  isLoadingCandidates,
  isLoadingMoreCandidates,
  isLoadingCandidatePerformance,
  candidateError,
  adminDashboard,
  isLoadingAdminDashboard,
  reportTurns,
  isLoadingReports,
  isLoadingTurns,
  isLoadingMoreReports,
  hasMoreReports,
  reportInterviews,
  facultyUsers,
  facultySelections,
  adminUserQuery,
  adminUsers,
  userSavingId,
  assignmentSavingId,
  reportBackLabel,
  onNavigate,
  onLogout,
  onBackToReports,
  onOpenReport,
  onOpenCandidateInterview,
  onOpenCandidate,
  onBackToCandidates,
  onCandidateSearchChange,
  onLoadMoreCandidates,
  onRetryCandidates,
  onRetryCandidatePerformance,
  onLoadMoreReports,
  onFacultySelection,
  onAssignFaculty,
  onAdminUserQueryChange,
  onUpdateUser,
  onUserActiveChange,
}: StaffWorkspacePageProps) {
  const [editingUserId, setEditingUserId] = useState('')
  const [editingName, setEditingName] = useState('')
  const [editingEmail, setEditingEmail] = useState('')
  const [confirmDeactivateId, setConfirmDeactivateId] = useState('')
  const isAdmin = user.is_admin
  const isAdminUserRoute = isAdmin && route === '/admin/users'
  const isAdminHomeRoute = isAdmin && route === '/admin/home'
  const isAdminCompanyPatternsRoute = isAdmin && route === '/admin/company-patterns'
  const isAdminCandidateRoute = isAdmin && (route === '/admin/candidates' || Boolean(candidateId))
  const isViewingReport = Boolean(selectedReport && route.includes('/reports/'))
  const hasSearchQuery = adminUserQuery.trim().length > 0
  const filteredAdminUsers = adminUsers.filter((account) => {
    const query = adminUserQuery.trim().toLowerCase()
    return !query
      || account.full_name.toLowerCase().includes(query)
      || account.email.toLowerCase().includes(query)
  })

  return (
    <section className="welcome-panel staff-panel" aria-labelledby="staff-heading">
      <div className="staff-heading-row">
        <div>
          <h1 id="staff-heading">Welcome, {user.full_name}</h1>
          <p className="workspace-role">
            {isAdmin ? 'Administrator workspace' : 'Faculty workspace'}
          </p>
        </div>
        <nav className="workspace-nav" aria-label="Workspace">
          {isAdmin && (
            <button
              type="button"
              className={`workspace-nav-link${isAdminHomeRoute ? ' is-current' : ''}`}
              onClick={() => onNavigate('/admin/home')}
            >
              Home
            </button>
          )}
          {isAdmin && (
            <button
              type="button"
              className={`workspace-nav-link${isAdminCompanyPatternsRoute ? ' is-current' : ''}`}
              onClick={() => onNavigate('/admin/company-patterns')}
            >
              Company patterns
            </button>
          )}
          {isAdmin && (
            <button
              type="button"
              className={`workspace-nav-link${isAdminCandidateRoute ? ' is-current' : ''}`}
              onClick={() => onNavigate('/admin/candidates')}
            >
              Candidates
            </button>
          )}
          <button
            type="button"
            className={`workspace-nav-link${route.endsWith('/reports') || route.includes('/reports/') ? ' is-current' : ''}`}
            onClick={() => onNavigate(isAdmin ? '/admin/reports' : '/faculty/reports')}
          >
            Interview reports
          </button>
          {isAdmin && (
            <button
              type="button"
              className={`workspace-nav-link${route === '/admin/users' ? ' is-current' : ''}`}
              onClick={() => onNavigate('/admin/users')}
            >
              Faculty access
            </button>
          )}
        </nav>
        <button type="button" className="secondary-button" onClick={onLogout}>
          Log out
        </button>
      </div>

      {isViewingReport && selectedReport ? (
        <>
          <button type="button" className="text-button" onClick={onBackToReports}>
            {reportBackLabel}
          </button>
          <div className="report-heading">
            <h2>{selectedReport.candidate_name}</h2>
            <p>{selectedReport.role}</p>
          </div>
          {isLoadingTurns ? (
            <p role="status">Loading report…</p>
          ) : reportTurns.length === 0 ? (
            <p>No interview answers are available yet.</p>
          ) : (
            <div className="report-turn-list">
              {reportTurns.map((turn) => (
                <article className="report-turn" key={turn.id}>
                  <p className="eyebrow">QUESTION {turn.sequence_number}</p>
                  <h3>{turn.question_text}</h3>
                  <p className="report-label">Candidate answer</p>
                  <p className="report-answer">
                    {turn.candidate_answer || 'No answer submitted.'}
                  </p>
                  {turn.score !== null && <p><strong>Score:</strong> {turn.score}/10</p>}
                  {turn.feedback && <p><strong>Feedback:</strong> {turn.feedback}</p>}
                </article>
              ))}
            </div>
          )}
        </>
      ) : isAdminHomeRoute ? (
        <section className="admin-workspace-home" aria-labelledby="admin-home-heading">
          <h2 id="admin-home-heading">Workspace home</h2>
          <p>Review candidate practice, manage interview assignments, and oversee access.</p>
          {isLoadingAdminDashboard && !adminDashboard ? (
            <p role="status">Loading workspace overview…</p>
          ) : adminDashboard ? (
            <dl className="admin-home-metrics">
              <div><dt>Interviews</dt><dd>{adminDashboard.total_interviews}</dd></div>
              <div><dt>Completed</dt><dd>{adminDashboard.completed_interviews}</dd></div>
              <div><dt>Average score</dt><dd>{adminDashboard.average_score === null ? '—' : `${adminDashboard.average_score.toFixed(1)}/10`}</dd></div>
            </dl>
          ) : (
            <p>The workspace overview is not available right now.</p>
          )}
          <div className="admin-home-actions">
            <button type="button" className="primary-button" onClick={() => onNavigate('/admin/candidates')}>
              Review candidates
            </button>
            <button type="button" className="secondary-button" onClick={() => onNavigate('/admin/reports')}>
              View interview assignments
            </button>
          </div>
        </section>
      ) : isAdminCompanyPatternsRoute ? (
        <CompanyPatternManagement apiBaseUrl={apiBaseUrl} accessToken={accessToken} />
      ) : isAdminCandidateRoute ? (
        <AdminCandidateReviewPage
          candidateId={candidateId}
          candidates={candidates}
          candidateTotal={candidateTotal}
          search={candidateSearch}
          performance={candidatePerformance}
          isLoadingCandidates={isLoadingCandidates}
          isLoadingMoreCandidates={isLoadingMoreCandidates}
          isLoadingPerformance={isLoadingCandidatePerformance}
          error={candidateError}
          onSearchChange={onCandidateSearchChange}
          onOpenCandidate={onOpenCandidate}
          onLoadMore={onLoadMoreCandidates}
          onRetry={candidateId ? onRetryCandidatePerformance : onRetryCandidates}
          onBack={onBackToCandidates}
          onBackHome={() => onNavigate('/admin/home')}
          onOpenInterview={(interview) => {
            if (candidateId) onOpenCandidateInterview(interview, candidateId)
          }}
        />
      ) : (
        <>
          {isAdminUserRoute ? (
            <section className="admin-user-management" aria-labelledby="faculty-access-heading">
              <h2 id="faculty-access-heading">Accounts and access</h2>
              <p className="management-help">
                Invite new faculty with a one-time code, update account details, or pause an account. Paused accounts cannot sign in; their interview history is kept.
              </p>
              <SectionManagement apiBaseUrl={apiBaseUrl} accessToken={accessToken} />
              {user.is_faculty && <FacultyMentorWorkspace apiBaseUrl={apiBaseUrl} accessToken={accessToken} />}
              <FacultyInvitationManagement apiBaseUrl={apiBaseUrl} accessToken={accessToken} />
              <label htmlFor="admin-user-search">Search by name or email</label>
              <input
                id="admin-user-search"
                type="search"
                value={adminUserQuery}
                onChange={(event) => onAdminUserQueryChange(event.currentTarget.value)}
                placeholder="Search accounts"
              />
              {adminUsers.length === 0 ? (
                <p>No accounts found.</p>
              ) : hasSearchQuery && filteredAdminUsers.length === 0 ? (
                <p>No accounts match that search.</p>
              ) : (
                <div className="admin-user-list">
                  {filteredAdminUsers.map((account) => (
                    <article className="admin-user-row" key={account.id}>
                      <div>
                        <strong>{account.full_name}</strong>
                        <span>{account.email}</span>
                        <span className="account-role">
                          {getAccountRole(account)} · {account.is_active ? 'Active' : 'Paused'}
                        </span>
                      </div>
                      <div className="admin-user-actions">
                        {!account.is_admin && !account.is_active && (
                          <span className="account-paused-note">Faculty access is paused with this account.</span>
                        )}
                        <button
                          type="button"
                          className="secondary-button"
                          disabled={account.is_admin || userSavingId !== ''}
                          onClick={() => {
                            setEditingUserId(account.id)
                            setEditingName(account.full_name)
                            setEditingEmail(account.email)
                            setConfirmDeactivateId('')
                          }}
                        >
                          Edit details
                        </button>
                        {!account.is_admin && (
                          <button
                            type="button"
                            className="secondary-button"
                            disabled={userSavingId !== ''}
                            onClick={() => {
                              setEditingUserId('')
                              setConfirmDeactivateId(account.is_active ? account.id : '')
                              if (!account.is_active) void onUserActiveChange(account, true)
                            }}
                          >
                            {userSavingId === account.id
                              ? 'Saving…'
                              : account.is_active ? 'Pause account' : 'Reactivate account'}
                          </button>
                        )}
                      </div>
                      {editingUserId === account.id && (
                        <form
                          className="admin-user-edit-form"
                          onSubmit={async (event) => {
                            event.preventDefault()
                            if (await onUpdateUser(account, {
                              full_name: editingName,
                              email: editingEmail,
                            })) setEditingUserId('')
                          }}
                        >
                          <label htmlFor={`account-name-${account.id}`}>Full name</label>
                          <input
                            id={`account-name-${account.id}`}
                            value={editingName}
                            onChange={(event) => setEditingName(event.currentTarget.value)}
                            maxLength={120}
                            required
                          />
                          <label htmlFor={`account-email-${account.id}`}>Email</label>
                          <input
                            id={`account-email-${account.id}`}
                            type="email"
                            value={editingEmail}
                            onChange={(event) => setEditingEmail(event.currentTarget.value)}
                            maxLength={255}
                            required
                          />
                          <div className="admin-user-actions">
                            <button className="primary-button" type="submit" disabled={userSavingId !== ''}>
                              {userSavingId === account.id ? 'Saving…' : 'Save changes'}
                            </button>
                            <button className="secondary-button" type="button" onClick={() => setEditingUserId('')}>
                              Cancel
                            </button>
                          </div>
                        </form>
                      )}
                      {confirmDeactivateId === account.id && (
                        <div className="admin-account-confirm" role="group" aria-label={`Pause ${account.full_name}'s account`}>
                          <p>Pause this account? They will lose sign-in and faculty access, but their interviews and reports will remain saved.</p>
                          <div className="admin-user-actions">
                            <button
                              type="button"
                              className="secondary-button"
                              disabled={userSavingId !== ''}
                              onClick={async () => {
                                if (await onUserActiveChange(account, false)) setConfirmDeactivateId('')
                              }}
                            >
                              {userSavingId === account.id ? 'Pausing…' : 'Confirm pause'}
                            </button>
                            <button type="button" className="text-button" onClick={() => setConfirmDeactivateId('')}>
                              Keep active
                            </button>
                          </div>
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              )}
            </section>
          ) : (
            <>
              {!isAdmin && <FacultyMentorWorkspace apiBaseUrl={apiBaseUrl} accessToken={accessToken} />}
              <h2 className="section-heading">Interview reports</h2>
              {isLoadingReports ? (
                <p role="status">Loading interviews…</p>
              ) : reportInterviews.length === 0 ? (
                <p>{isAdmin ? 'No interviews found.' : 'No interviews are assigned to you yet.'}</p>
              ) : (
                <div className="staff-interview-list">
                  {reportInterviews.map((interview) => isAdmin ? (
                    <article className="staff-interview-card admin-interview-card" key={interview.id}>
                      <button
                        type="button"
                        className="staff-interview-open"
                        onClick={() => onOpenReport(interview)}
                      >
                        <span className="staff-interview-name">{interview.candidate_name}</span>
                        <span>{interview.role}</span>
                        <span className="card-action">View report</span>
                      </button>
                      <div className="assignment-controls">
                        <label htmlFor={`faculty-${interview.id}`}>Assign to faculty</label>
                        <select
                          id={`faculty-${interview.id}`}
                          value={facultySelections[interview.id] ?? interview.faculty_user_id ?? ''}
                          onChange={(event) =>
                            onFacultySelection(interview.id, event.currentTarget.value)
                          }
                        >
                          <option value="">Unassigned</option>
                          {facultyUsers.map((faculty) => (
                            <option value={faculty.id} key={faculty.id}>
                              {faculty.full_name} · {faculty.email}
                            </option>
                          ))}
                        </select>
                        <button
                          type="button"
                          className="secondary-button"
                          onClick={() => onAssignFaculty(interview)}
                          disabled={assignmentSavingId !== ''}
                        >
                          {assignmentSavingId === interview.id ? 'Saving…' : 'Save assignment'}
                        </button>
                      </div>
                    </article>
                  ) : (
                    <button
                      type="button"
                      className="staff-interview-card"
                      key={interview.id}
                      onClick={() => onOpenReport(interview)}
                    >
                      <span className="staff-interview-name">{interview.candidate_name}</span>
                      <span>{interview.role}</span>
                      <span className="card-action">View report</span>
                    </button>
                  ))}
                </div>
              )}
              {hasMoreReports && (
                <button
                  type="button"
                  className="secondary-button"
                  onClick={onLoadMoreReports}
                  disabled={isLoadingMoreReports}
                >
                  {isLoadingMoreReports ? 'Loading…' : 'Load more interviews'}
                </button>
              )}
            </>
          )}
        </>
      )}
    </section>
  )
}

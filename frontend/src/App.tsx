import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import './App.css'
import {
  CandidateAlreadyAnsweredPage,
  CandidateFeedbackPage,
  CandidateQuestionPage,
} from './pages/CandidateInterviewPages'
import {
  CandidateResumePage,
  CandidateRolePage,
  type CompanyPatternSection,
  type PracticeSectionType,
} from './pages/CandidateSetupPages'
import { CandidateDashboardPage } from './pages/CandidateDashboardPage'
import { CandidateResumeInsightsPage } from './pages/CandidateResumeInsightsPage'
import { StaffWorkspacePage } from './pages/StaffWorkspacePage'
import { PlatformOwnerPage } from './pages/PlatformOwnerPage'
import { CollegeActivationPage } from './pages/CollegeActivationPage'
import { FirstRunPage } from './pages/FirstRunPage'
import {
  type AdminCandidate,
  type AdminCandidatePerformance,
} from './pages/AdminCandidateReviewPage'
import { AuthenticationPage, InterviewCompletePage } from './pages/AccessPages'
import auraLogo from '../src-tauri/icons/128x128@2x.png'
import { DesktopUpdateControl } from './components/DesktopUpdateControl'
import { AuraAssistantWidget } from './components/AuraAssistantWidget'
import { AuraMark } from './components/AuraAssistantWidget'
import { executeInBrowser } from './coding/codingRunner'

type Theme = 'light' | 'dark'
let auraIntroShownThisSession = false

function AuraBrand({ theme, onToggleTheme }: { theme: Theme; onToggleTheme: () => void }) {
  const nextThemeLabel = theme === 'light' ? 'Switch to dark theme' : 'Switch to light theme'

  return (
    <button
      type="button"
      className="app-brand"
      onClick={onToggleTheme}
      aria-label={nextThemeLabel}
      aria-pressed={theme === 'dark'}
      title={`${nextThemeLabel} with the AURA logo`}
    >
      <img src={auraLogo} alt="" />
      <span>AURA</span>
    </button>
  )
}

function AppHeader({
  theme,
  onToggleTheme,
  rightAction,
}: {
  theme: Theme
  onToggleTheme: () => void
  rightAction?: ReactNode
}) {
  return (
    <header className="app-header">
      <AuraBrand theme={theme} onToggleTheme={onToggleTheme} />
      <div className="app-header-actions">
        <DesktopUpdateControl />
        {rightAction && <div className="header-practice-action">{rightAction}</div>}
      </div>
    </header>
  )
}

function AuraIntro() {
  const [isLeaving, setIsLeaving] = useState(false)
  const [isVisible, setIsVisible] = useState(false)

  useEffect(() => {
    if (auraIntroShownThisSession) return

    let shouldShow = true
    try {
      shouldShow = window.sessionStorage.getItem('aura-intro-played') !== 'true'
    } catch {
      // The in-memory guard still prevents replay when browser storage is unavailable.
    }

    if (!shouldShow) {
      auraIntroShownThisSession = true
      return
    }

    const frame = window.requestAnimationFrame(() => {
      auraIntroShownThisSession = true
      try {
        window.sessionStorage.setItem('aura-intro-played', 'true')
      } catch {
        // Keep the in-memory guard when browser storage is unavailable.
      }
      setIsVisible(true)
    })
    return () => window.cancelAnimationFrame(frame)
  }, [])

  useEffect(() => {
    if (!isVisible) return

    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const leaveTimer = window.setTimeout(
      () => setIsLeaving(true),
      prefersReducedMotion ? 1400 : 2200,
    )
    return () => window.clearTimeout(leaveTimer)
  }, [isVisible])

  useEffect(() => {
    if (!isLeaving) return

    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const removeTimer = window.setTimeout(
      () => setIsVisible(false),
      prefersReducedMotion ? 120 : 480,
    )
    return () => window.clearTimeout(removeTimer)
  }, [isLeaving])

  if (!isVisible) return null

  return (
    <div
      className={`aura-intro${isLeaving ? ' aura-intro--leaving' : ''}`}
      role="status"
      aria-label="Opening AURA"
      onAnimationEnd={(event) => {
        if (event.target === event.currentTarget && isLeaving) setIsVisible(false)
      }}
    >
      <div className="aura-intro-orbit aura-intro-orbit--outer" aria-hidden="true" />
      <div className="aura-intro-orbit aura-intro-orbit--inner" aria-hidden="true" />
      <div className="aura-intro-content">
        <div className="aura-intro-logo"><AuraMark /></div>
        <p className="aura-intro-kicker">A MORE HUMAN WAY TO PREPARE</p>
        <h1>AURA</h1>
        <p className="aura-intro-tagline">Practice with purpose. Show up with confidence.</p>
      </div>
      <button
        type="button"
        className="aura-intro-skip"
        onClick={() => setIsLeaving(true)}
        aria-label="Skip AURA introduction"
      >
        Skip intro
      </button>
      <span className="aura-intro-progress" aria-hidden="true" />
    </div>
  )
}

const MAX_RESUME_SIZE = 10 * 1024 * 1024
const ALLOWED_RESUME_EXTENSIONS = ['.pdf', '.docx']
const REPORT_PAGE_SIZE = 50
const CANDIDATE_PAGE_SIZE = 50
const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL?.trim()
  || 'https://aura-api-g5hpa6gnbqdha0hc.indiasouthcentral-01.azurewebsites.net'
).replace(/\/+$/, '')

type CurrentUser = {
  id: string
  email: string
  full_name: string
  is_admin: boolean
  is_faculty: boolean
  is_platform_owner: boolean
}

type ReportInterview = {
  id: string
  candidate_name: string
  role: string
  faculty_user_id: string | null
}

type FacultyOption = {
  id: string
  full_name: string
  email: string
}

type AdminUser = FacultyOption & {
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

type ReportTurn = {
  id: string
  sequence_number: number
  question_text: string
  candidate_answer: string | null
  score: number | null
  feedback: string | null
  evaluated_at: string | null
}

type InterviewStage =
  | 'SETUP'
  | 'DEVICE_CHECK'
  | 'INTRODUCTION'
  | 'RESUME_DISCUSSION'
  | 'TECHNICAL'
  | 'CODING'
  | 'APTITUDE'
  | 'REASONING'
  | 'HR'
  | 'CODING_EVALUATION'
  | 'CODE_DISCUSSION'
  | 'CLOSING'
  | 'COMPLETED'

type CodingLanguage = 'python' | 'javascript'

type CodingSubmission = {
  id: string
  execution_status: 'PENDING' | 'RUNNING' | 'SUCCEEDED' | 'FAILED'
  stdout: string | null
  stderr: string | null
  detail?: string
}

type CandidateDashboard = {
  total_interviews: number
  active_interviews: number
  completed_interviews: number
  total_answered_turns: number
  rubric_averages: {
    evaluated_answers: number
    relevance_score: number | null
    evidence_score: number | null
    completeness_score: number | null
  }
  recent_progress: Array<{
    interview_id: string
    role: string
    created_at: string
    evaluated_answers: number
    overall_score: number
    relevance_score: number
    evidence_score: number
    completeness_score: number
  }>
}

type CandidateInterview = {
  id: string
  role: string
  difficulty: string
  status: 'CREATED' | 'IN_PROGRESS' | 'PAUSED' | 'COMPLETED' | 'CANCELLED'
  coding_required: boolean
  interview_mode?: 'STANDARD' | 'CODING'
  section_type?: PracticeSectionType
  company_pattern_id?: string | null
  company_pattern_version?: number | null
  company_pattern_sections?: CompanyPatternSection[] | null
  time_limit_seconds?: number | null
  deadline_at?: string | null
  current_stage: InterviewStage
  created_at: string
}

type InterviewTurn = {
  id: string
  stage: InterviewStage
  sequence_number: number
  question_text: string
  answer_options?: string[] | null
  candidate_answer: string | null
  score?: number | null
  relevance_score?: number | null
  evidence_score?: number | null
  completeness_score?: number | null
  feedback?: string | null
  evaluated_at?: string | null
}

type CandidateEvaluation = {
  score: number
  feedback: string
  relevance_score: number | null
  evidence_score: number | null
  completeness_score: number | null
}

type CandidateAnswerSuggestion = {
  turnId: string
  stage: string
  suggested_answer: string
  key_improvements: string[]
  evidence: Array<{ source: 'candidate_answer'; quote: string }>
}

function getNextStage(
  stage: InterviewStage,
  codingRequired: boolean,
  codingMode: boolean,
  codingChallengesCompleted: number,
  sectionType: PracticeSectionType,
  practiceQuestionsCompleted: number,
  companyPatternSections: CompanyPatternSection[] | null,
): InterviewStage | null {
  if (sectionType === 'COMBINED' && companyPatternSections?.length) {
    const stageForSection: Record<CompanyPatternSection['section_type'], InterviewStage> = {
      APTITUDE: 'APTITUDE',
      REASONING: 'REASONING',
      DSA: 'CODING',
      TECHNICAL: 'TECHNICAL',
      HR: 'HR',
    }
    const currentIndex = companyPatternSections.findIndex(
      (section) => stageForSection[section.section_type] === stage,
    )
    if (currentIndex >= 0) {
      if (practiceQuestionsCompleted < companyPatternSections[currentIndex].question_count) return stage
      return currentIndex + 1 < companyPatternSections.length
        ? stageForSection[companyPatternSections[currentIndex + 1].section_type]
        : 'CLOSING'
    }
    if (stage === 'CLOSING') return 'COMPLETED'
  }
  if (sectionType === 'COMBINED') {
    if (stage === 'APTITUDE') return practiceQuestionsCompleted < 5 ? 'APTITUDE' : 'REASONING'
    if (stage === 'REASONING') return practiceQuestionsCompleted < 5 ? 'REASONING' : 'DEVICE_CHECK'
    if (stage === 'CODING') return codingChallengesCompleted < 3 ? 'CODING' : 'HR'
    if (stage === 'HR') return practiceQuestionsCompleted < 5 ? 'HR' : 'CLOSING'
    if (stage === 'CLOSING') return 'COMPLETED'
  }
  if (sectionType === 'APTITUDE' || sectionType === 'REASONING' || sectionType === 'HR') {
    if (stage === sectionType) {
      return practiceQuestionsCompleted < 5 ? stage : 'CLOSING'
    }
    if (stage === 'CLOSING') return 'COMPLETED'
  }
  switch (stage) {
    case 'DEVICE_CHECK': return codingMode ? 'CODING' : 'INTRODUCTION'
    case 'INTRODUCTION': return 'RESUME_DISCUSSION'
    case 'RESUME_DISCUSSION': return 'TECHNICAL'
    case 'TECHNICAL': return codingRequired ? 'CODING' : 'CLOSING'
    case 'CODING':
      if (!codingMode) return 'CODING_EVALUATION'
      return codingChallengesCompleted < 3 ? 'CODING' : 'CLOSING'
    case 'CODING_EVALUATION': return 'CODE_DISCUSSION'
    case 'CODE_DISCUSSION': return 'CLOSING'
    default: return null
  }
}

function formatRemainingTime(seconds: number) {
  const minutes = Math.floor(seconds / 60)
  const secondsPart = seconds % 60
  return `${String(minutes).padStart(2, '0')}:${String(secondsPart).padStart(2, '0')}`
}

function App() {
  const [route, setRoute] = useState(() => window.location.hash.slice(1) || '/start')
  const [theme, setTheme] = useState<Theme>(() => {
    try {
      return window.localStorage.getItem('aura-theme') === 'dark' ? 'dark' : 'light'
    } catch {
      return 'light'
    }
  })
  const [resumeFile, setResumeFile] = useState<File | null>(null)
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [isAuthenticating, setIsAuthenticating] = useState(false)
  const [registrationPending, setRegistrationPending] = useState(false)
  const [registrationOtp, setRegistrationOtp] = useState('')
  const [registrationPlacement, setRegistrationPlacement] = useState<
    { workspace_id: string; section_id: string } | undefined
  >()
  const [accessToken, setAccessToken] = useState('')
  const [currentUser, setCurrentUser] = useState<CurrentUser | null>(null)
  const [candidateDashboard, setCandidateDashboard] = useState<CandidateDashboard | null>(null)
  const [candidateInterviews, setCandidateInterviews] = useState<CandidateInterview[]>([])
  const [isLoadingCandidateDashboard, setIsLoadingCandidateDashboard] = useState(false)
  const [candidateDashboardError, setCandidateDashboardError] = useState('')
  const [candidateInterviewActionId, setCandidateInterviewActionId] = useState('')
  const [cancelConfirmation, setCancelConfirmation] = useState<CandidateInterview | null>(null)
  const [reportInterviews, setReportInterviews] = useState<ReportInterview[]>([])
  const [hasMoreReports, setHasMoreReports] = useState(false)
  const [isLoadingMoreReports, setIsLoadingMoreReports] = useState(false)
  const [facultyUsers, setFacultyUsers] = useState<FacultyOption[]>([])
  const [adminUsers, setAdminUsers] = useState<AdminUser[]>([])
  const [adminDashboard, setAdminDashboard] = useState<AdminDashboard | null>(null)
  const [isLoadingAdminDashboard, setIsLoadingAdminDashboard] = useState(false)
  const [adminUserQuery, setAdminUserQuery] = useState('')
  const [userSavingId, setUserSavingId] = useState('')
  const [facultySelections, setFacultySelections] = useState<Record<string, string>>({})
  const [assignmentSavingId, setAssignmentSavingId] = useState('')
  const [adminCandidates, setAdminCandidates] = useState<AdminCandidate[]>([])
  const [adminCandidateTotal, setAdminCandidateTotal] = useState(0)
  const [adminCandidateQuery, setAdminCandidateQuery] = useState('')
  const [isLoadingAdminCandidates, setIsLoadingAdminCandidates] = useState(false)
  const [isLoadingMoreAdminCandidates, setIsLoadingMoreAdminCandidates] = useState(false)
  const [adminCandidateError, setAdminCandidateError] = useState('')
  const [adminCandidatePerformance, setAdminCandidatePerformance] = useState<AdminCandidatePerformance | null>(null)
  const [isLoadingAdminCandidatePerformance, setIsLoadingAdminCandidatePerformance] = useState(false)
  const [adminCandidatePerformanceError, setAdminCandidatePerformanceError] = useState('')
  const [adminCandidateReload, setAdminCandidateReload] = useState(0)

  useEffect(() => {
    if (!currentUser?.is_admin || !accessToken || !route.startsWith('/admin/reports')) return
    const controller = new AbortController()
    void (async () => {
      try {
        const response = await fetch(`${API_BASE_URL}/api/v1/admin/users?include_inactive=true`, {
          headers: { Authorization: `Bearer ${accessToken}` },
          signal: controller.signal,
        })
        if (!response.ok) return
        const users: AdminUser[] = await response.json()
        if (!controller.signal.aborted) {
          setAdminUsers(users)
          setFacultyUsers(users
            .filter((account) => account.is_active && account.is_faculty && !account.is_admin)
            .map(({ id, full_name, email: facultyEmail }) => ({
              id,
              full_name,
              email: facultyEmail,
            })))
        }
      } catch {
        // Keep the existing faculty list if a background refresh is unavailable.
      }
    })()
    return () => controller.abort()
  }, [accessToken, currentUser?.is_admin, route])
  const [adminCandidatePerformanceReload, setAdminCandidatePerformanceReload] = useState(0)
  const [reportReturnPath, setReportReturnPath] = useState('')
  const [selectedReport, setSelectedReport] = useState<ReportInterview | null>(null)
  const [reportTurns, setReportTurns] = useState<ReportTurn[]>([])
  const [isLoadingReports, setIsLoadingReports] = useState(false)
  const [isLoadingTurns, setIsLoadingTurns] = useState(false)
  const [message, setMessage] = useState('')
  const [messageIsError, setMessageIsError] = useState(false)
  const [resumeText , setResumeText] = useState('')
  const [targetRole, setTargetRole] = useState('')
  const [sectionType, setSectionType] = useState<PracticeSectionType>('TECHNICAL')
  const [companyPatternId, setCompanyPatternId] = useState('')
  const [companyPatternSections, setCompanyPatternSections] = useState<CompanyPatternSection[] | null>(null)
  const codingMode = sectionType === 'DSA' || Boolean(
    companyPatternSections?.some((section) => section.section_type === 'DSA'),
  )
  const [timeLimitMinutes, setTimeLimitMinutes] = useState<number | null>(null)
  const [deadlineAt, setDeadlineAt] = useState<string | null>(null)
  const [timeRemainingSeconds, setTimeRemainingSeconds] = useState<number | null>(null)
  const timerExpiryStarted = useRef(false)
  const handleTimeExpiredRef = useRef<() => void>(() => undefined)
  const [interviewId, setInterviewId] = useState('')
  const [interviewCreatedAt, setInterviewCreatedAt] = useState('')
  const [codingRequired, setCodingRequired] = useState(false)
  const [codingChallengesCompleted, setCodingChallengesCompleted] = useState(0)
  const [practiceQuestionsCompleted, setPracticeQuestionsCompleted] = useState(0)
  const [currentStage, setCurrentStage] = useState<InterviewStage>('SETUP')
  const [questionStage, setQuestionStage] = useState<InterviewStage>('SETUP')
  const [firstQuestion, setFirstQuestion] = useState('')
  const [answerOptions, setAnswerOptions] = useState<string[] | null>(null)
  const [isGeneratingQuestion, setIsGeneratingQuestion] = useState(false)
  const[turnId, setTurnId] = useState('')
  const[answeredText, setAnsweredText] = useState('')
  const [candidateEvaluation, setCandidateEvaluation] = useState<CandidateEvaluation | null>(null)
  const [answerSuggestion, setAnswerSuggestion] = useState<CandidateAnswerSuggestion | null>(null)
  const [isGeneratingAnswerSuggestion, setIsGeneratingAnswerSuggestion] = useState(false)
  const [answerSuggestionError, setAnswerSuggestionError] = useState('')
  const answerSuggestionRequest = useRef(0)
  const[savingAnswer, setSavingAnswer] = useState(false)
  const [answerEvaluated, setAnswerEvaluated] = useState(false)
  const [codingLanguage, setCodingLanguage] = useState<CodingLanguage>('python')
  const [sourceCode, setSourceCode] = useState('')
  const [codingSubmissionId, setCodingSubmissionId] = useState('')
  const [codingSubmittedCode, setCodingSubmittedCode] = useState('')
  const [codingExecutionStatus, setCodingExecutionStatus] = useState('')
  const [codingOutput, setCodingOutput] = useState('')
  const [pendingCodeAnswer, setPendingCodeAnswer] = useState('')
  const [isRunningCode, setIsRunningCode] = useState(false)
  const [isCompletingInterview, setIsCompletingInterview] = useState(false)
  const [interviewCompleted, setInterviewCompleted] = useState(false)

  useEffect(() => {
    const syncRoute = () => setRoute(window.location.hash.slice(1) || '/start')
    window.addEventListener('hashchange', syncRoute)
    if (!window.location.hash) window.location.hash = '/start'
    return () => window.removeEventListener('hashchange', syncRoute)
  }, [])

  useEffect(() => {
    const targetHash = `#${route}`
    if (route && window.location.hash !== targetHash) window.location.hash = route
    window.scrollTo(0, 0)
  }, [route])

  useEffect(() => {
    document.documentElement.dataset.theme = theme
    try {
      window.localStorage.setItem('aura-theme', theme)
    } catch {
      // The selected theme still applies for this session if storage is unavailable.
    }
  }, [theme])

  useEffect(() => {
    if (!deadlineAt || !interviewId || interviewCompleted) {
      return
    }

    const updateRemaining = () => {
      const seconds = Math.max(0, Math.ceil((Date.parse(deadlineAt) - Date.now()) / 1000))
      setTimeRemainingSeconds(seconds)
      if (seconds === 0 && !timerExpiryStarted.current) {
        timerExpiryStarted.current = true
        void handleTimeExpiredRef.current()
      }
    }

    updateRemaining()
    const intervalId = window.setInterval(updateRemaining, 1000)
    return () => window.clearInterval(intervalId)
  }, [deadlineAt, interviewId, interviewCompleted])

  useEffect(() => {
    handleTimeExpiredRef.current = handleTimeExpired
  })

  useEffect(() => {
    if (!currentUser) {
      const publicRoutes = new Set(['/start', '/login', '/register'])
      if (!publicRoutes.has(route)) window.location.hash = '/start'
      return
    }

    if (currentUser.is_platform_owner) {
      if (route !== '/owner') window.location.hash = '/owner'
      return
    }

    if (currentUser.is_admin || currentUser.is_faculty) {
      if (route.startsWith('/candidate') || route === '/login' || route === '/register') {
        window.location.hash = currentUser.is_admin ? '/admin/candidates' : '/faculty/reports'
      }
      return
    }

    if (route.startsWith('/admin') || route.startsWith('/faculty') || route === '/login' || route === '/register') {
      window.location.hash = '/candidate'
    }
  }, [currentUser, route])

  useEffect(() => {
    if (!currentUser || route === '/login' || route === '/register') return

    if (currentUser.is_platform_owner) {
      if (route !== '/owner') navigateTo('/owner')
      return
    }

    if (currentUser.is_admin || currentUser.is_faculty) {
      const workspace = currentUser.is_admin ? '/admin' : '/faculty'
      const isValidRoute = route === `${workspace}/reports`
        || (currentUser.is_admin && route === '/admin/candidates')
        || (currentUser.is_admin && route === '/admin/home')
        || (currentUser.is_admin && route === '/admin/company-patterns')
        || (currentUser.is_admin && route === '/admin/users')
        || (currentUser.is_admin && /^\/admin\/candidates\/[0-9a-f-]+$/i.test(route))
        || new RegExp(`^${workspace}/reports/[0-9a-f-]+$`, 'i').test(route)
      if (!isValidRoute) navigateTo(`${workspace}/reports`)
      return
    }

    const candidateRoutes = new Set([
      '/candidate',
      '/candidate/resume-insights',
      '/candidate/resume',
      '/candidate/role',
      '/candidate/interview',
      '/candidate/interview/question',
      '/candidate/interview/feedback',
      '/candidate/complete',
      '/candidate/activate-college',
    ])
    if (!candidateRoutes.has(route)) {
      navigateTo('/candidate')
    } else if (route === '/candidate/role' && !resumeText) {
      navigateTo('/candidate/resume')
    } else if (route.startsWith('/candidate/interview') && !interviewId) {
      navigateTo('/candidate')
    } else if (
      (route === '/candidate/interview/question' || route === '/candidate/interview/feedback')
      && !firstQuestion
    ) {
      navigateTo('/candidate/interview')
    } else if (route === '/candidate/interview/feedback' && !answerEvaluated) {
      navigateTo('/candidate/interview/question')
    } else if (route === '/candidate/complete' && !interviewCompleted) {
      navigateTo('/candidate')
    }
  }, [
    currentUser,
    route,
    resumeText,
    interviewId,
    firstQuestion,
    answerEvaluated,
    interviewCompleted,
  ])

  useEffect(() => {
    if (!currentUser?.is_admin || !accessToken || route !== '/admin/home') return

    const controller = new AbortController()
    async function loadAdminDashboard() {
      setIsLoadingAdminDashboard(true)
      try {
        const response = await fetch(`${API_BASE_URL}/api/v1/admin/dashboard`, {
          headers: { Authorization: `Bearer ${accessToken}` },
          signal: controller.signal,
        })
        const result: AdminDashboard | { detail?: string } = await response.json()
        if (!response.ok || !('total_users' in result)) {
          throw new Error('Could not load the workspace overview.')
        }
        setAdminDashboard(result)
      } catch (error) {
        if (controller.signal.aborted) return
        setMessage(error instanceof Error ? error.message : 'Could not load the workspace overview.')
        setMessageIsError(true)
      } finally {
        if (!controller.signal.aborted) setIsLoadingAdminDashboard(false)
      }
    }

    void loadAdminDashboard()
    return () => controller.abort()
  }, [accessToken, currentUser?.is_admin, route])

  useEffect(() => {
    if (!currentUser?.is_admin || route !== '/admin/candidates' || !accessToken) return

    const controller = new AbortController()
    const timeoutId = window.setTimeout(async () => {
      setIsLoadingAdminCandidates(true)
      setAdminCandidateError('')
      try {
        const params = new URLSearchParams({
          limit: String(CANDIDATE_PAGE_SIZE),
          offset: '0',
        })
        if (adminCandidateQuery.trim()) params.set('search', adminCandidateQuery.trim())
        const response = await fetch(
          `${API_BASE_URL}/api/v1/admin/candidates?${params.toString()}`,
          { headers: { Authorization: `Bearer ${accessToken}` }, signal: controller.signal },
        )
        const result: {
          candidates?: AdminCandidate[]
          total?: number
          detail?: string
        } = await response.json()
        if (!response.ok || !Array.isArray(result.candidates)) {
          throw new Error(result.detail ?? 'Could not load candidates. Please try again.')
        }
        setAdminCandidates(result.candidates)
        setAdminCandidateTotal(result.total ?? result.candidates.length)
      } catch (error) {
        if (controller.signal.aborted) return
        setAdminCandidateError(error instanceof Error
          ? error.message
          : 'Could not load candidates. Please try again.')
      } finally {
        if (!controller.signal.aborted) setIsLoadingAdminCandidates(false)
      }
    }, adminCandidateQuery.trim() ? 250 : 0)

    return () => {
      window.clearTimeout(timeoutId)
      controller.abort()
    }
  }, [
    accessToken,
    currentUser?.is_admin,
    route,
    adminCandidateQuery,
    adminCandidateReload,
  ])

  const candidateProfileMatch = route.match(/^\/admin\/candidates\/([0-9a-f-]+)$/i)
  const candidateProfileId = currentUser?.is_admin ? candidateProfileMatch?.[1] ?? null : null

  useEffect(() => {
    if (!currentUser?.is_admin || !candidateProfileId || !accessToken) return

    const controller = new AbortController()

    async function loadPerformance() {
      try {
        const response = await fetch(
          `${API_BASE_URL}/api/v1/admin/candidates/${candidateProfileId}/performance`,
          { headers: { Authorization: `Bearer ${accessToken}` }, signal: controller.signal },
        )
        const result: AdminCandidatePerformance | { detail?: string } = await response.json()
        if (!response.ok || !('candidate' in result)) {
          throw new Error('detail' in result
            ? result.detail ?? 'Could not load this candidate profile.'
            : 'Could not load this candidate profile.')
        }
        setAdminCandidatePerformance(result)
      } catch (error) {
        if (controller.signal.aborted) return
        setAdminCandidatePerformanceError(error instanceof Error
          ? error.message
          : 'Could not load this candidate profile.')
      } finally {
        if (!controller.signal.aborted) setIsLoadingAdminCandidatePerformance(false)
      }
    }

    void loadPerformance()
    return () => controller.abort()
  }, [
    accessToken,
    currentUser?.is_admin,
    candidateProfileId,
    adminCandidatePerformanceReload,
  ])

  function navigateTo(path: string) {
    setRoute(path)
  }

  function toggleTheme() {
    setTheme((currentTheme) => currentTheme === 'light' ? 'dark' : 'light')
  }

  useEffect(() => {
    if (!message) return

    const isProgressMessage = /^(Loading|Reading|Creating|Generating|Saving|Removing|Granting|Completing)\b/i.test(message)
    const dismissAfterMs = messageIsError ? 7000 : isProgressMessage ? 30000 : 4500
    const timeoutId = window.setTimeout(() => setMessage(''), dismissAfterMs)

    return () => window.clearTimeout(timeoutId)
  }, [message, messageIsError])


  function handleResumeChange(file: File | undefined) {
    setMessage('')
    setMessageIsError(false)

    if (!file) {
      setResumeFile(null)
      return
    }

    const fileName = file.name.toLowerCase()
    const hasAllowedExtension = ALLOWED_RESUME_EXTENSIONS.some((extension) =>
      fileName.endsWith(extension),
    )

    if (!hasAllowedExtension) {
      setResumeFile(null)
      setMessage('Choose a PDF or DOCX file.')
      setMessageIsError(true)
      return
    }

    if (file.size > MAX_RESUME_SIZE) {
      setResumeFile(null)
      setMessage('Your resume must be 10 MB or smaller.')
      setMessageIsError(true)
      return
    }

    setResumeFile(file)
  }

  async function loadCandidateWorkspace(token: string): Promise<boolean> {
    setIsLoadingCandidateDashboard(true)
    setCandidateDashboardError('')

    try {
      const [dashboardResponse, interviewsResponse] = await Promise.all([
        fetch(`${API_BASE_URL}/api/v1/dashboard`, {
          headers: { Authorization: `Bearer ${token}` },
        }),
        fetch(`${API_BASE_URL}/api/v1/interviews`, {
          headers: { Authorization: `Bearer ${token}` },
        }),
      ])
      const dashboardResult: CandidateDashboard | { detail?: string } =
        await dashboardResponse.json()
      const interviewsResult: CandidateInterview[] | { detail?: string } =
        await interviewsResponse.json()

      if (!dashboardResponse.ok || !interviewsResponse.ok ||
        !('total_interviews' in dashboardResult) || !Array.isArray(interviewsResult)) {
        const errorMessage = 'Could not load your interview history. Please try again.'
        setCandidateDashboardError(errorMessage)
        setMessage(errorMessage)
        setMessageIsError(true)
        return false
      }

      setCandidateDashboard(dashboardResult)
      setCandidateInterviews(interviewsResult)
      setCandidateDashboardError('')
      return true
    } catch {
      const errorMessage = 'Cannot reach the AURA server. Check your connection and try again.'
      setCandidateDashboardError(errorMessage)
      setMessage(errorMessage)
      setMessageIsError(true)
      return false
    } finally {
      setIsLoadingCandidateDashboard(false)
    }
  }

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (isAuthenticating) return
    setIsAuthenticating(true)
    setMessage('')
    setMessageIsError(false)

    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: email.trim(), password }),
      })

      const result: { access_token?: string; detail?: string } =
        await response.json()

      if (!response.ok || !result.access_token) {
        setAccessToken('')
        setCurrentUser(null)
        setMessage(result.detail ?? 'Login failed. Please check your details.')
        setMessageIsError(true)
        return
      }

      const profileResponse = await fetch(`${API_BASE_URL}/api/v1/auth/me`, {
        headers: { Authorization: `Bearer ${result.access_token}` },
      })
      const profile: CurrentUser | { detail?: string } = await profileResponse.json()

      if (!profileResponse.ok || !('is_admin' in profile) || !('is_faculty' in profile) || !('is_platform_owner' in profile)) {
        setAccessToken('')
        setCurrentUser(null)
        setMessage('Could not load your account role. Please try logging in again.')
        setMessageIsError(true)
        return
      }

      setAccessToken(result.access_token)
      setCurrentUser(profile)

      if (profile.is_platform_owner) {
        navigateTo('/owner')
        setMessage('Login successful. Platform access is ready.')
        setMessageIsError(false)
      } else if (profile.is_admin || profile.is_faculty) {
        navigateTo(profile.is_admin ? '/admin/candidates' : '/faculty/reports')
        setIsLoadingReports(true)
        const reportsResponse = await fetch(
          `${API_BASE_URL}/api/v1/reports/interviews?limit=${REPORT_PAGE_SIZE}&offset=0`,
          {
            headers: { Authorization: `Bearer ${result.access_token}` },
          },
        )
        const reportsResult: ReportInterview[] | { detail?: string } =
          await reportsResponse.json()

        if (!reportsResponse.ok || !Array.isArray(reportsResult)) {
          setMessage('Could not load interview reports. Please try again.')
          setMessageIsError(true)
        } else {
          setReportInterviews(reportsResult)
          setHasMoreReports(reportsResult.length === REPORT_PAGE_SIZE)
          let loginMessage = 'Login successful.'
          let loginHasError = false
          if (profile.is_admin) {
              const usersResponse = await fetch(`${API_BASE_URL}/api/v1/admin/users?include_inactive=true`, {
              headers: { Authorization: `Bearer ${result.access_token}` },
            })
            const usersResult: AdminUser[] | { detail?: string } =
              await usersResponse.json()

            if (usersResponse.ok && Array.isArray(usersResult)) {
              setAdminUsers(usersResult)
              setFacultyUsers(usersResult
                .filter((user) => user.is_active && user.is_faculty && !user.is_admin)
                .map(({ id, full_name, email: facultyEmail }) => ({
                  id,
                  full_name,
                  email: facultyEmail,
                })))
            } else {
              loginMessage = 'Reports loaded, but the account list could not be loaded.'
              loginHasError = true
            }
          }
          setFacultySelections({})
          setMessage(loginMessage)
          setMessageIsError(loginHasError)
        }
        setIsLoadingReports(false)
      } else {
        navigateTo('/candidate')
        const loaded = await loadCandidateWorkspace(result.access_token)
        if (loaded) {
          setMessage('Login successful. Choose a saved practice or start a new one.')
          setMessageIsError(false)
        }
      }
    } catch {
      setAccessToken('')
      setCurrentUser(null)
      setIsLoadingReports(false)
      setMessage('Cannot reach the AURA server. Is the backend running?')
      setMessageIsError(true)
    } finally {
      setIsAuthenticating(false)
    }
  }

  async function handleLoadMoreReports() {
    if (!accessToken || isLoadingMoreReports || !hasMoreReports) return

    setIsLoadingMoreReports(true)
    try {
      const response = await fetch(
        `${API_BASE_URL}/api/v1/reports/interviews?limit=${REPORT_PAGE_SIZE}&offset=${reportInterviews.length}`,
        { headers: { Authorization: `Bearer ${accessToken}` } },
      )
      const result: ReportInterview[] | { detail?: string } = await response.json()

      if (!response.ok || !Array.isArray(result)) {
        setMessage('Could not load more interviews. Please try again.')
        setMessageIsError(true)
        return
      }

      setReportInterviews((current) => [...current, ...result])
      setHasMoreReports(result.length === REPORT_PAGE_SIZE)
    } catch {
      setMessage('Cannot reach the AURA server. Please try again.')
      setMessageIsError(true)
    } finally {
      setIsLoadingMoreReports(false)
    }
  }

  async function handleLoadMoreAdminCandidates() {
    if (!accessToken || isLoadingAdminCandidates || isLoadingMoreAdminCandidates) return
    if (adminCandidates.length >= adminCandidateTotal) return

    setIsLoadingMoreAdminCandidates(true)
    setAdminCandidateError('')
    try {
      const params = new URLSearchParams({
        limit: String(CANDIDATE_PAGE_SIZE),
        offset: String(adminCandidates.length),
      })
      if (adminCandidateQuery.trim()) params.set('search', adminCandidateQuery.trim())
      const response = await fetch(
        `${API_BASE_URL}/api/v1/admin/candidates?${params.toString()}`,
        { headers: { Authorization: `Bearer ${accessToken}` } },
      )
      const result: { candidates?: AdminCandidate[]; total?: number; detail?: string } =
        await response.json()
      if (!response.ok || !Array.isArray(result.candidates)) {
        throw new Error(result.detail ?? 'Could not load more candidates. Please try again.')
      }
      setAdminCandidates((current) => [...current, ...result.candidates!])
      setAdminCandidateTotal(result.total ?? adminCandidateTotal)
    } catch (error) {
      setAdminCandidateError(error instanceof Error
        ? error.message
        : 'Could not load more candidates. Please try again.')
    } finally {
      setIsLoadingMoreAdminCandidates(false)
    }
  }

  async function handleRegister(
    event: FormEvent<HTMLFormElement>,
    placement?: { workspace_id: string; section_id: string },
  ) {
    event.preventDefault()
    if (isAuthenticating) return
    setIsAuthenticating(true)
    setMessage('')
    setMessageIsError(false)

    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          full_name: fullName.trim(),
          email: email.trim(),
          password,
          ...(placement ?? {}),
        }),
      })

      const result: { detail?: string; message?: string; verification_required?: boolean } =
        await response.json()

      if (!response.ok) {
        setMessage(result.detail ?? 'Could not create your account.')
        setMessageIsError(true)
        return
      }

      if (result.verification_required) {
        setRegistrationPlacement(placement)
        setRegistrationOtp('')
        setRegistrationPending(true)
        setMessage(result.message ?? 'Check your email for a verification code.')
        setMessageIsError(false)
        return
      }

      setFullName('')
      setPassword('')
      navigateTo('/login')
      setMessage('Candidate account created. Log in to continue.')
      setMessageIsError(false)
    } catch {
      setMessage('Cannot reach the AURA server. Is the backend running?')
      setMessageIsError(true)
    } finally {
      setIsAuthenticating(false)
    }
  }

  async function handleVerifyRegistrationOtp(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (isAuthenticating || !registrationPending) return
    setIsAuthenticating(true)
    setMessage('')
    setMessageIsError(false)
    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/auth/register/verify`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: email.trim(), code: registrationOtp.trim() }),
      })
      const result: { detail?: string; email?: string } = await response.json()
      if (!response.ok) {
        setMessage(result.detail ?? 'Could not verify this code. Request a new one and try again.')
        setMessageIsError(true)
        return
      }
      setRegistrationPending(false)
      setRegistrationOtp('')
      setRegistrationPlacement(undefined)
      setFullName('')
      setPassword('')
      navigateTo('/login')
      setMessage('Email verified and account created. Log in to continue.')
      setMessageIsError(false)
    } catch {
      setMessage('Cannot reach the AURA server. Please try again.')
      setMessageIsError(true)
    } finally {
      setIsAuthenticating(false)
    }
  }

  async function handleResendRegistrationOtp() {
    if (isAuthenticating || !registrationPending) return
    setIsAuthenticating(true)
    setMessage('')
    setMessageIsError(false)
    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          full_name: fullName.trim(),
          email: email.trim(),
          password,
          ...(registrationPlacement ?? {}),
        }),
      })
      const result: { detail?: string; message?: string; verification_required?: boolean } =
        await response.json()
      if (!response.ok) {
        setMessage(result.detail ?? 'Could not resend the verification code.')
        setMessageIsError(true)
        return
      }
      setRegistrationOtp('')
      setMessage(result.message ?? 'If this email can be registered, a new code has been sent.')
      setMessageIsError(false)
    } catch {
      setMessage('Cannot reach the AURA server. Please try again.')
      setMessageIsError(true)
    } finally {
      setIsAuthenticating(false)
    }
  }

  async function handleOpenReport(interview: ReportInterview, returnTo?: string) {
    if (!accessToken) return

    setReportReturnPath(returnTo ?? (currentUser?.is_admin ? '/admin/reports' : '/faculty/reports'))
    setSelectedReport(interview)
    navigateTo(`${currentUser?.is_admin ? '/admin' : '/faculty'}/reports/${interview.id}`)
    setReportTurns([])
    setIsLoadingTurns(true)
    setMessage('Loading interview report...')
    setMessageIsError(false)

    try {
      const response = await fetch(
        `${API_BASE_URL}/api/v1/reports/interviews/${interview.id}/turns`,
        { headers: { Authorization: `Bearer ${accessToken}` } },
      )
      const result: ReportTurn[] | { detail?: string } = await response.json()

      if (!response.ok || !Array.isArray(result)) {
        setMessage('Could not load this interview report.')
        setMessageIsError(true)
        return
      }

      setReportTurns(result)
      setMessage('Interview report loaded.')
    } catch {
      setMessage('Cannot reach the AURA server. Please try again.')
      setMessageIsError(true)
    } finally {
      setIsLoadingTurns(false)
    }
  }

  async function handleAssignFaculty(interview: ReportInterview) {
    if (!accessToken || !currentUser?.is_admin || assignmentSavingId) return

    const selectedFacultyId =
      facultySelections[interview.id] ?? interview.faculty_user_id ?? ''
    setAssignmentSavingId(interview.id)
    setMessage('Saving interview assignment...')
    setMessageIsError(false)

    try {
      const response = await fetch(
        `${API_BASE_URL}/api/v1/admin/interviews/${interview.id}/faculty`,
        {
          method: 'PATCH',
          headers: {
            Authorization: `Bearer ${accessToken}`,
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({ faculty_user_id: selectedFacultyId || null }),
        },
      )
      const result: { faculty_user_id?: string | null; detail?: string } =
        await response.json()

      if (!response.ok) {
        setMessage(result.detail ?? 'Could not save this assignment.')
        setMessageIsError(true)
        return
      }

      setReportInterviews((current) => current.map((item) =>
        item.id === interview.id
          ? { ...item, faculty_user_id: result.faculty_user_id ?? null }
          : item,
      ))
      setFacultySelections((current) => ({
        ...current,
        [interview.id]: result.faculty_user_id ?? '',
      }))
      setMessage(
        result.faculty_user_id
          ? `Assigned to ${facultyUsers.find((user) => user.id === result.faculty_user_id)?.full_name ?? 'faculty'}.`
          : 'Interview unassigned.',
      )
      setMessageIsError(false)
    } catch {
      setMessage('Cannot reach the AURA server. Please try again.')
      setMessageIsError(true)
    } finally {
      setAssignmentSavingId('')
    }
  }

  async function handleUpdateAdminUser(
    user: AdminUser,
    details: { full_name: string; email: string },
  ): Promise<boolean> {
    if (!accessToken || !currentUser?.is_admin || userSavingId) return false

    setUserSavingId(user.id)
    setMessage('Saving account details...')
    setMessageIsError(false)
    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/admin/users/${user.id}`, {
        method: 'PATCH',
        headers: {
          Authorization: `Bearer ${accessToken}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          full_name: details.full_name.trim(),
          email: details.email.trim(),
        }),
      })
      const result: AdminUser & { detail?: string } = await response.json()
      if (!response.ok || !result.id) {
        setMessage(result.detail ?? 'Could not update this account.')
        setMessageIsError(true)
        return false
      }

      setAdminUsers((current) => current.map((item) => item.id === user.id ? result : item))
      setFacultyUsers((current) => current.map((item) => item.id === user.id
        ? { id: result.id, full_name: result.full_name, email: result.email }
        : item))
      setMessage('Account details updated.')
      setMessageIsError(false)
      return true
    } catch {
      setMessage('Cannot reach the AURA server. Please try again.')
      setMessageIsError(true)
      return false
    } finally {
      setUserSavingId('')
    }
  }

  async function handleAdminUserActiveChange(
    user: AdminUser,
    isActive: boolean,
  ): Promise<boolean> {
    if (!accessToken || !currentUser?.is_admin || userSavingId) return false

    setUserSavingId(user.id)
    setMessage(isActive ? 'Reactivating account...' : 'Pausing account...')
    setMessageIsError(false)
    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/admin/users/${user.id}/active`, {
        method: 'PATCH',
        headers: {
          Authorization: `Bearer ${accessToken}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ is_active: isActive }),
      })
      const result: AdminUser & { detail?: string } = await response.json()
      if (!response.ok || !result.id || result.is_active !== isActive) {
        setMessage(result.detail ?? 'Could not update account access.')
        setMessageIsError(true)
        return false
      }

      setAdminUsers((current) => current.map((item) => item.id === user.id ? result : item))
      setFacultyUsers((current) => isActive && result.is_faculty
        ? [...current.filter((item) => item.id !== user.id), {
          id: result.id,
          full_name: result.full_name,
          email: result.email,
        }]
        : current.filter((item) => item.id !== user.id))
      if (!isActive) {
        setReportInterviews((current) => current.map((interview) =>
          interview.faculty_user_id === user.id
            ? { ...interview, faculty_user_id: null }
            : interview,
        ))
        setFacultySelections((current) => Object.fromEntries(
          Object.entries(current).map(([interviewId, facultyId]) => [
            interviewId,
            facultyId === user.id ? '' : facultyId,
          ]),
        ))
      }
      setMessage(isActive
        ? `${result.full_name}'s account is active again.`
        : `${result.full_name}'s account is paused. Their interview history was kept.`)
      setMessageIsError(false)
      return true
    } catch {
      setMessage('Cannot reach the AURA server. Please try again.')
      setMessageIsError(true)
      return false
    } finally {
      setUserSavingId('')
    }
  }

  function handleLogout() {
    setAccessToken('')
    setCurrentUser(null)
    setCancelConfirmation(null)
    setCandidateDashboard(null)
    setCandidateDashboardError('')
    setCandidateInterviews([])
    setIsLoadingCandidateDashboard(false)
    setCandidateInterviewActionId('')
    setPassword('')
    setResumeFile(null)
    setResumeText('')
    setTargetRole('')
    setInterviewId('')
    setInterviewCreatedAt('')
    setCodingRequired(false)
    setSectionType('TECHNICAL')
    setCompanyPatternId('')
    setCompanyPatternSections(null)
    setCodingChallengesCompleted(0)
    setPracticeQuestionsCompleted(0)
    setCurrentStage('SETUP')
    setQuestionStage('SETUP')
    setFirstQuestion('')
    setAnswerOptions(null)
    setTurnId('')
    setAnsweredText('')
    setCandidateEvaluation(null)
    clearAnswerSuggestion()
    setAnswerEvaluated(false)
    setSourceCode('')
    setCodingSubmissionId('')
    setCodingSubmittedCode('')
    setCodingExecutionStatus('')
    setCodingOutput('')
    setPendingCodeAnswer('')
    setInterviewCompleted(false)
    setReportInterviews([])
    setHasMoreReports(false)
    setIsLoadingMoreReports(false)
    setFacultyUsers([])
    setAdminUsers([])
    setAdminUserQuery('')
    setFacultySelections({})
    setSelectedReport(null)
    setReportTurns([])
    setMessage('You have been logged out.')
    setMessageIsError(false)
    navigateTo('/login')
  }

  function clearPracticeState() {
    clearAnswerSuggestion()
    setResumeFile(null)
    setResumeText('')
    setTargetRole('')
    setInterviewId('')
    setInterviewCreatedAt('')
    setCodingRequired(false)
    setSectionType('TECHNICAL')
    setCompanyPatternId('')
    setCompanyPatternSections(null)
    setCodingChallengesCompleted(0)
    setPracticeQuestionsCompleted(0)
    setCurrentStage('SETUP')
    setQuestionStage('SETUP')
    setFirstQuestion('')
    setAnswerOptions(null)
    setTurnId('')
    setAnsweredText('')
    setCandidateEvaluation(null)
    setAnswerEvaluated(false)
    setSourceCode('')
    setCodingSubmissionId('')
    setCodingSubmittedCode('')
    setCodingExecutionStatus('')
    setCodingOutput('')
    setPendingCodeAnswer('')
    setInterviewCompleted(false)
    setDeadlineAt(null)
    setTimeRemainingSeconds(null)
    timerExpiryStarted.current = false
  }

  function clearAnswerSuggestion() {
    answerSuggestionRequest.current += 1
    setAnswerSuggestion(null)
    setIsGeneratingAnswerSuggestion(false)
    setAnswerSuggestionError('')
  }

  async function loadAnswerSuggestion(
    targetInterviewId: string,
    targetTurnId: string,
    targetStage: string,
  ) {
    if (!accessToken) return
    const requestId = ++answerSuggestionRequest.current
    setAnswerSuggestion(null)
    setAnswerSuggestionError('')
    setIsGeneratingAnswerSuggestion(true)
    try {
      const response = await fetch(
        `${API_BASE_URL}/api/v1/interviews/${targetInterviewId}/turns/${targetTurnId}/suggest-answer`,
        { method: 'POST', headers: { Authorization: `Bearer ${accessToken}` } },
      )
      let result: {
        suggested_answer?: string
        key_improvements?: string[]
        evidence?: Array<{ source: 'candidate_answer'; quote: string }>
        detail?: string
      } = {}
      try {
        result = await response.json()
      } catch {
        // Use a clear fallback when the server response is not JSON.
      }
      if (!response.ok || !result.suggested_answer || !result.evidence?.length) {
        throw new Error(result.detail ?? 'Aura could not prepare an answer suggestion. You can try again later.')
      }
      if (requestId === answerSuggestionRequest.current) {
        setAnswerSuggestion({
          turnId: targetTurnId,
          stage: targetStage,
          suggested_answer: result.suggested_answer,
          key_improvements: result.key_improvements ?? [],
          evidence: result.evidence,
        })
      }
    } catch (requestError) {
      if (requestId === answerSuggestionRequest.current) {
        setAnswerSuggestionError(
          requestError instanceof Error
            ? requestError.message
            : 'Aura could not prepare an answer suggestion. You can try again later.',
        )
      }
    } finally {
      if (requestId === answerSuggestionRequest.current) {
        setIsGeneratingAnswerSuggestion(false)
      }
    }
  }

  async function handleResumeInterview(interview: CandidateInterview) {
    if (!accessToken || candidateInterviewActionId) return

    setCancelConfirmation(null)
    setCandidateInterviewActionId(interview.id)
    setMessage('Restoring your practice...')
    setMessageIsError(false)

    try {
      let restoredStage = interview.current_stage
      let restoredDeadline = interview.deadline_at ?? null

      if (interview.status === 'PAUSED') {
        const resumeResponse = await fetch(
          `${API_BASE_URL}/api/v1/interviews/${interview.id}/resume`,
          {
            method: 'POST',
            headers: { Authorization: `Bearer ${accessToken}` },
          },
        )
        const resumeResult: { current_stage?: InterviewStage; deadline_at?: string | null; detail?: string } =
          await resumeResponse.json()

        if (!resumeResponse.ok) {
          setMessage(resumeResult.detail ?? 'Could not continue this practice.')
          setMessageIsError(true)
          return
        }

        restoredStage = resumeResult.current_stage ?? restoredStage
        restoredDeadline = resumeResult.deadline_at ?? restoredDeadline
      }

      const turnsResponse = await fetch(
        `${API_BASE_URL}/api/v1/interviews/${interview.id}/turns`,
        { headers: { Authorization: `Bearer ${accessToken}` } },
      )
      const turnsResult: InterviewTurn[] | { detail?: string } = await turnsResponse.json()

      if (!turnsResponse.ok || !Array.isArray(turnsResult)) {
        setMessage('Could not restore this practice. Please try again.')
        setMessageIsError(true)
        return
      }

      const latestTurn = turnsResult.at(-1)
      clearPracticeState()
      setInterviewId(interview.id)
      setTargetRole(interview.role)
      setInterviewCreatedAt(interview.created_at)
      setCodingRequired(interview.coding_required)
      const restoredSection = interview.section_type
        ?? (interview.interview_mode === 'CODING' ? 'DSA' : 'TECHNICAL')
      setSectionType(restoredSection)
      setCompanyPatternId(interview.company_pattern_id ?? '')
      setCompanyPatternSections(interview.company_pattern_sections ?? null)
      setDeadlineAt(restoredDeadline)
      setTimeLimitMinutes(
        interview.time_limit_seconds ? Math.ceil(interview.time_limit_seconds / 60) : null,
      )
      timerExpiryStarted.current = false
      setCodingChallengesCompleted(
        turnsResult.filter((turn) => turn.stage === 'CODING' && turn.score != null).length,
      )
      const practiceStage = restoredSection === 'APTITUDE'
        ? 'APTITUDE'
        : restoredSection === 'REASONING'
          ? 'REASONING'
          : restoredSection === 'HR' ? 'HR' : null
      const restoredPracticeStage = practiceStage
        ?? (restoredSection === 'COMBINED' && ['APTITUDE', 'REASONING', 'HR'].includes(restoredStage)
          ? restoredStage
          : restoredSection === 'COMBINED' && interview.company_pattern_sections?.some((section) => {
              const stageForSection: Record<CompanyPatternSection['section_type'], InterviewStage> = {
                APTITUDE: 'APTITUDE', REASONING: 'REASONING', DSA: 'CODING', TECHNICAL: 'TECHNICAL', HR: 'HR',
              }
              return stageForSection[section.section_type] === restoredStage
            })
            ? restoredStage
            : null)
      setPracticeQuestionsCompleted(restoredPracticeStage
        ? turnsResult.filter((turn) => turn.stage === restoredPracticeStage && turn.score != null).length
        : 0)
      setCurrentStage(restoredStage)

      if (restoredStage === 'COMPLETED') {
        setInterviewCompleted(true)
        navigateTo('/candidate/complete')
        setCandidateInterviewActionId('')
        setMessage('This timed practice has ended.')
        return
      }

      if (latestTurn && latestTurn.stage === restoredStage) {
        setQuestionStage(latestTurn.stage)
        setFirstQuestion(latestTurn.question_text)
        setAnswerOptions(latestTurn.answer_options ?? null)
        setTurnId(latestTurn.id)
        setAnsweredText(latestTurn.candidate_answer ?? '')
        setCandidateEvaluation(
          typeof latestTurn.score === 'number' && latestTurn.feedback
            ? {
                score: latestTurn.score,
                feedback: latestTurn.feedback,
                relevance_score: latestTurn.relevance_score ?? null,
                evidence_score: latestTurn.evidence_score ?? null,
                completeness_score: latestTurn.completeness_score ?? null,
              }
            : null,
        )
        setAnswerEvaluated(latestTurn.evaluated_at != null || latestTurn.score != null)
      }

      await loadCandidateWorkspace(accessToken)
      navigateTo(!latestTurn
        ? '/candidate/interview'
        : latestTurn.evaluated_at != null || latestTurn.score != null
          ? '/candidate/interview/feedback'
          : '/candidate/interview/question')
      setMessage(
        latestTurn?.candidate_answer === null
          ? 'Your unfinished question is ready.'
          : 'Your practice is ready to continue.',
      )
      setMessageIsError(false)
      if (
        latestTurn
        && (latestTurn.evaluated_at != null || latestTurn.score != null)
      ) {
        void loadAnswerSuggestion(interview.id, latestTurn.id, latestTurn.stage)
      }
    } catch {
      setMessage('Cannot reach the AURA server. Please try again.')
      setMessageIsError(true)
    } finally {
      setCandidateInterviewActionId('')
    }
  }

  async function handlePauseInterview() {
    if (!accessToken || !interviewId || candidateInterviewActionId) return

    setCandidateInterviewActionId(interviewId)
    setMessage('Saving your practice...')
    setMessageIsError(false)

    try {
      const response = await fetch(
        `${API_BASE_URL}/api/v1/interviews/${interviewId}/pause`,
        {
          method: 'POST',
          headers: { Authorization: `Bearer ${accessToken}` },
        },
      )
      const result: { detail?: string; status?: string; current_stage?: InterviewStage; deadline_at?: string | null } = await response.json()

      if (!response.ok) {
        setMessage(result.detail ?? 'Could not save your practice.')
        setMessageIsError(true)
        return
      }

      clearPracticeState()
      await loadCandidateWorkspace(accessToken)
      navigateTo('/candidate')
      setMessage('Your practice was saved. You can continue it later.')
      setMessageIsError(false)
    } catch {
      setMessage('Cannot reach the AURA server. Please try again.')
      setMessageIsError(true)
    } finally {
      setCandidateInterviewActionId('')
    }
  }

  async function handleCancelInterview(interview: CandidateInterview) {
    if (!accessToken || candidateInterviewActionId) return

    setCandidateInterviewActionId(interview.id)
    setCancelConfirmation(null)
    setMessage('Cancelling your practice...')
    setMessageIsError(false)

    try {
      const response = await fetch(
        `${API_BASE_URL}/api/v1/interviews/${interview.id}/cancel`,
        {
          method: 'POST',
          headers: { Authorization: `Bearer ${accessToken}` },
        },
      )
      const result: { detail?: string } = await response.json()

      if (!response.ok) {
        setMessage(result.detail ?? 'Could not cancel this practice.')
        setMessageIsError(true)
        return
      }

      await loadCandidateWorkspace(accessToken)
      setMessage('Practice cancelled.')
      setMessageIsError(false)
    } catch {
      setMessage('Cannot reach the AURA server. Please try again.')
      setMessageIsError(true)
    } finally {
      setCandidateInterviewActionId('')
    }
  }

  async function handleStartPractice() {
    if (!accessToken) {
      setMessage('Log in before continuing.')
      setMessageIsError(true)
      return
    }

    if (!resumeFile) {
      setMessage('Choose your resume first to continue.')
      setMessageIsError(true)
      return
    }
    const formData = new FormData()
    formData.append('file', resumeFile)

    try{
      setMessage('Reading your resume...')
      setMessageIsError(false)

      const response = await fetch(`${API_BASE_URL}/api/v1/resume/parse`, {
        method: 'POST',
        headers : {Authorization : `Bearer ${accessToken}`},
        body: formData})
        const result : {
          extracted_text? : string
          detail? : string} = await response.json()
          if (!response.ok || !result.extracted_text){
            setMessage(result.detail ?? 'Could not read this resume.')
            setMessageIsError(true)
            return}
            setResumeText(result.extracted_text)
            navigateTo('/candidate/role')
            setMessage('Resume read successfully. Please review the extracted text.')}

            catch{
              setMessage('Cannot reach the AURA server. Is the backend running ?')
              setMessageIsError(true)
            }
          }
  async function handleCreateInterview() {
    const role = targetRole.trim()

    if (!accessToken) {
      setMessage('Log in before continuing.')
      setMessageIsError(true)
      return
    }

    if (!role) {
      setMessage('Enter the role you want to practice for.')
      setMessageIsError(true)
      return
    }

    try {
      setMessage('Creating your interview...')
      setMessageIsError(false)
      setInterviewId('')
      setInterviewCreatedAt('')
      setDeadlineAt(null)
      setTimeRemainingSeconds(null)
      timerExpiryStarted.current = false
      setCodingRequired(false)
      setCodingChallengesCompleted(0)
      setPracticeQuestionsCompleted(0)
      setCurrentStage('SETUP')
      setQuestionStage('SETUP')
      setFirstQuestion('')
      setTurnId('')
      setAnsweredText('')
      setAnswerOptions(null)
      setCandidateEvaluation(null)
      clearAnswerSuggestion()
      setAnswerEvaluated(false)
      setSourceCode('')
      setCodingSubmissionId('')
      setCodingSubmittedCode('')
      setCodingExecutionStatus('')
      setCodingOutput('')
      setPendingCodeAnswer('')
      setInterviewCompleted(false)
      const response = await fetch(`${API_BASE_URL}/api/v1/interviews`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${accessToken}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          role,
          difficulty: 'INTERMEDIATE',
          interview_mode: sectionType === 'DSA' ? 'CODING' : 'STANDARD',
          section_type: sectionType,
          time_limit_seconds: timeLimitMinutes === null ? null : timeLimitMinutes * 60,
          company_pattern_id: companyPatternId || null,
        }),
      })

      const result: { id?: string; coding_required?: boolean; interview_mode?: 'STANDARD' | 'CODING'; section_type?: PracticeSectionType; time_limit_seconds?: number | null; created_at?: string; company_pattern_id?: string | null; company_pattern_version?: number | null; company_pattern_sections?: CompanyPatternSection[] | null; detail?: string } =
        await response.json()
      if (!response.ok || !result.id || typeof result.coding_required !== 'boolean' || !result.created_at) {
        setMessage(result.detail ?? 'Could not create the interview.')
        setMessageIsError(true)
        return
      }
      setInterviewId(result.id)
      setInterviewCreatedAt(result.created_at)
      setCodingRequired(result.coding_required)
      setCodingChallengesCompleted(0)
      setPracticeQuestionsCompleted(0)
      setSectionType(result.section_type ?? sectionType)
      setTimeLimitMinutes(result.time_limit_seconds ? Math.ceil(result.time_limit_seconds / 60) : null)
      setCompanyPatternId(result.company_pattern_id ?? '')
      setCompanyPatternSections(result.company_pattern_sections ?? null)

      const firstPatternSection = result.company_pattern_sections?.[0]
      const patternStage: Record<CompanyPatternSection['section_type'], InterviewStage> = {
        APTITUDE: 'APTITUDE', REASONING: 'REASONING', DSA: 'CODING', TECHNICAL: 'TECHNICAL', HR: 'HR',
      }
      const initialStage = firstPatternSection
        ? patternStage[firstPatternSection.section_type]
        : ({
            APTITUDE: 'APTITUDE',
            REASONING: 'REASONING',
            DSA: 'CODING',
            TECHNICAL: 'DEVICE_CHECK',
            HR: 'HR',
            COMBINED: 'APTITUDE',
          } as const)[sectionType]

      const stageResponse = await fetch(`${API_BASE_URL}/api/v1/interviews/${result.id}/stage`,
        {
          method: 'PATCH',
          headers: {
            Authorization: `Bearer ${accessToken}`,
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({
            next_stage: initialStage,
          }),
        })

      if (!stageResponse.ok) {
        const stageResult: { detail?: string } = await stageResponse.json()
        setMessage(
          stageResult.detail ?? 'Interview was created, but could not start the device check.')
        setMessageIsError(true)
        return}

      const stageResult: { current_stage?: InterviewStage; deadline_at?: string | null } =
        await stageResponse.json()
      setCurrentStage(stageResult.current_stage ?? initialStage)
      setDeadlineAt(stageResult.deadline_at ?? null)
      navigateTo('/candidate/interview')

      setMessage('Interview created successfully.')
    } catch {
      setMessage('Cannot reach the AURA server. Is the backend running?')
      setMessageIsError(true)}}

  async function handleGenerateQuestion() {
    if (!accessToken || !interviewId) {
      setMessage('Create or continue an interview first.')
      setMessageIsError(true)
      return
    }

    setIsGeneratingQuestion(true)
    setMessage('Generating a question from your resume...')
    setMessageIsError(false)

    try {
      let stageForQuestion = currentStage

      // Advance only once. If generation fails after the stage changes, a retry
      // continues from that stage instead of skipping another one.
      if (answerEvaluated && questionStage === currentStage) {
        const nextStage = getNextStage(
          currentStage,
          codingRequired,
          codingMode,
          codingChallengesCompleted,
          sectionType,
          practiceQuestionsCompleted,
          companyPatternSections,
        )
        if (!nextStage) {
          setMessage('There are no more interview questions. You can finish now.')
          setMessageIsError(true)
          return
        }

        const stageResponse = await fetch(
          `${API_BASE_URL}/api/v1/interviews/${interviewId}/stage`,
          {
            method: 'PATCH',
            headers: {
              Authorization: `Bearer ${accessToken}`,
              'Content-Type': 'application/json',
            },
            body: JSON.stringify({ next_stage: nextStage }),
          },
        )
        const stageResult: { current_stage?: InterviewStage; deadline_at?: string | null; detail?: string } =
          await stageResponse.json()

        if (!stageResponse.ok) {
          setMessage(stageResult.detail ?? 'Could not move to the next interview stage.')
          setMessageIsError(true)
          return
        }

        stageForQuestion = stageResult.current_stage ?? nextStage
        if (stageForQuestion !== currentStage) setPracticeQuestionsCompleted(0)
        setDeadlineAt(stageResult.deadline_at ?? deadlineAt)
        setCurrentStage(stageForQuestion)
      }

      const response = await fetch(
        `${API_BASE_URL}/api/v1/interviews/${interviewId}/generate-question`,
        {
          method: 'POST',
          headers: {
            Authorization: `Bearer ${accessToken}`,
            'Content-Type': 'application/json',
          },
          body: resumeText
            ? JSON.stringify({ resume_text: resumeText })
            : undefined,
        }
      )

      const result: {
        question_text?: string
        id?: string
        stage?: InterviewStage
        answer_options?: string[] | null
        detail?: string
      } =
        await response.json()

      if (!response.ok || !result.question_text || !result.id) {
        setMessage(result.detail ?? 'Could not generate an interview question.')
        setMessageIsError(true)
        return
      }

      const generatedStage = result.stage ?? stageForQuestion
      setCurrentStage(generatedStage)
      setAnsweredText('')
      setAnswerOptions(result.answer_options ?? null)
      setCandidateEvaluation(null)
      clearAnswerSuggestion()
      setAnswerEvaluated(false)
      setQuestionStage(generatedStage)
      setFirstQuestion(result.question_text)
      setMessage('Your first question is ready.')
      setTurnId(result.id)
      setSourceCode('')
      setCodingSubmissionId('')
      setCodingSubmittedCode('')
      setCodingExecutionStatus('')
      setCodingOutput('')
      setPendingCodeAnswer('')
      navigateTo('/candidate/interview/question')
    } catch {
      setMessage('Cannot reach the AURA server. Is the backend running?')
      setMessageIsError(true)
    } finally {
      setIsGeneratingQuestion(false)}
  }


  async function saveAndEvaluateAnswer(candidateAnswer: string): Promise<boolean> {
    if (savingAnswer) return false
    if (!accessToken || !interviewId || !turnId) {
      setMessage('Interview details are missing. Please generate the question again.')
      setMessageIsError(true)
      return false
    }

    setSavingAnswer(true)

    try {
      setMessage('Saving your answer...')

      const response = await fetch(
        `${API_BASE_URL}/api/v1/interviews/${interviewId}/turns/${turnId}/answer`,
        {
          method: 'PATCH',
          headers: {
            Authorization: `Bearer ${accessToken}`,
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({ candidate_answer: candidateAnswer }),
        },
      )

      if (!response.ok) {
        const result = await response.json()
        const answerAlreadySaved = response.status === 409
          && result.detail === 'An answer has already been submitted for this turn'

        if (!answerAlreadySaved) {
          setMessage(result.detail ?? 'Could not save your answer.')
          setMessageIsError(true)
          return false
        }
      }

      const evaluationResponse = await fetch(
        `${API_BASE_URL}/api/v1/interviews/${interviewId}/turns/${turnId}/evaluate-ai`,
        {
          method: 'POST',
          headers: {
            Authorization: `Bearer ${accessToken}`,
            'Content-Type': 'application/json',
          },
        },
      )

      const evaluationResult: {
        message?: string
        detail?: string
        score?: number
        relevance_score?: number
        evidence_score?: number
        completeness_score?: number
        feedback?: string
      } =
        await evaluationResponse.json()

      let wasAlreadyEvaluated = false
      if (!evaluationResponse.ok) {
        const answerWasAlreadyEvaluated =
          evaluationResponse.status === 409
          && evaluationResult.detail === 'This answer has already been evaluated'

        if (!answerWasAlreadyEvaluated) {
          setMessage(evaluationResult.detail ?? 'Evaluation failed. Please try again.')
          setMessageIsError(true)
          return false
        }
        wasAlreadyEvaluated = true
        const turnsResponse = await fetch(
          `${API_BASE_URL}/api/v1/interviews/${interviewId}/turns`,
          { headers: { Authorization: `Bearer ${accessToken}` } },
        )
        const turns: InterviewTurn[] = await turnsResponse.json()
        const savedTurn = turnsResponse.ok && Array.isArray(turns)
          ? turns.find((turn) => turn.id === turnId)
          : undefined
        if (typeof savedTurn?.score !== 'number' || !savedTurn.feedback) {
          setMessage('The answer was evaluated, but its feedback could not be loaded. Reopen this practice to view it.')
          setMessageIsError(true)
          return false
        }
        setCandidateEvaluation({
          score: savedTurn.score,
          feedback: savedTurn.feedback,
          relevance_score: savedTurn.relevance_score ?? null,
          evidence_score: savedTurn.evidence_score ?? null,
          completeness_score: savedTurn.completeness_score ?? null,
        })
      } else if (!evaluationResult.message) {
        setMessage('The evaluation response was incomplete. Please try again.')
        setMessageIsError(true)
        return false
      } else if (
        typeof evaluationResult.score !== 'number'
        || (evaluationResult.relevance_score !== null && typeof evaluationResult.relevance_score !== 'number')
        || (evaluationResult.evidence_score !== null && typeof evaluationResult.evidence_score !== 'number')
        || (evaluationResult.completeness_score !== null && typeof evaluationResult.completeness_score !== 'number')
        || !evaluationResult.feedback?.trim()
      ) {
        setMessage('The evaluation response did not include feedback. Please try again.')
        setMessageIsError(true)
        return false
      } else {
        setCandidateEvaluation({
          score: evaluationResult.score,
          feedback: evaluationResult.feedback.trim(),
          relevance_score: evaluationResult.relevance_score,
          evidence_score: evaluationResult.evidence_score,
          completeness_score: evaluationResult.completeness_score,
        })
      }

      setAnswerEvaluated(true)
      if (questionStage === 'CODING' && !wasAlreadyEvaluated) {
        setCodingChallengesCompleted((count) => count + 1)
      }
      if (!companyPatternSections && ['APTITUDE', 'REASONING', 'HR'].includes(questionStage) && !wasAlreadyEvaluated) {
        setPracticeQuestionsCompleted((count) => count + 1)
      }
      if (companyPatternSections && !wasAlreadyEvaluated) {
        setPracticeQuestionsCompleted((count) => count + 1)
      }
      setPendingCodeAnswer('')
      setMessage('Answer saved and evaluated. Continue to the next stage.')
      setMessageIsError(false)
      navigateTo('/candidate/interview/feedback')
      if (!answerOptions?.length) void loadAnswerSuggestion(interviewId, turnId, questionStage)
      return true
    } catch {
      setMessage('Could not reach the AURA server. Please try again.')
      setMessageIsError(true)
      return false
    } finally {
      setSavingAnswer(false)
    }
  }

  async function handleSubmitAnswer() {
    const candidateAnswer = answeredText.trim()
    if (!candidateAnswer) {
      setMessage('Please answer the question.')
      setMessageIsError(true)
      return
    }

    await saveAndEvaluateAnswer(candidateAnswer)
  }

  async function pollCodingSubmission(submissionId: string, submittedCode: string) {
    if (!accessToken || !interviewId || !turnId) return

    for (let attempt = 0; attempt < 15; attempt += 1) {
      const response = await fetch(
        `${API_BASE_URL}/api/v1/interviews/${interviewId}/turns/${turnId}/submissions/${submissionId}/refresh`,
        {
          method: 'POST',
          headers: { Authorization: `Bearer ${accessToken}` },
        },
      )
      const result: CodingSubmission = await response.json()

      if (!response.ok) {
        setMessage(result.detail ?? 'Could not check the code execution result.')
        setMessageIsError(true)
        return
      }

      setCodingExecutionStatus(result.execution_status)
      setCodingOutput(result.stderr || result.stdout || '')

      if (result.execution_status === 'SUCCEEDED') {
        setMessage('Code ran successfully. Evaluating your solution...')
        setPendingCodeAnswer(submittedCode)
        setMessageIsError(false)
        await saveAndEvaluateAnswer(submittedCode)
        return
      }

      if (result.execution_status === 'FAILED') {
        setMessage('Code execution failed. Review the output and try again.')
        setMessageIsError(true)
        return
      }

      await new Promise((resolve) => window.setTimeout(resolve, 1000))
    }

    setMessage('Code is still running. Check the result again in a moment.')
    setMessageIsError(false)
  }

  async function handleRunCode() {
    if (isRunningCode || savingAnswer) return
    if (!accessToken || !interviewId || !turnId) {
      setMessage('Interview details are missing. Please generate the coding question again.')
      setMessageIsError(true)
      return
    }

    const code = sourceCode.trim()
    if (!code) {
      setMessage('Write your solution before running it.')
      setMessageIsError(true)
      return
    }

    setIsRunningCode(true)
    setCodingExecutionStatus('RUNNING')
    setCodingOutput('')
    setPendingCodeAnswer('')
    setMessage('Running your code in an isolated browser worker...')
    setMessageIsError(false)

    try {
      setCodingSubmittedCode(code)
      const execution = await executeInBrowser(codingLanguage, code)
      setCodingExecutionStatus('SUCCEEDED')
      setCodingOutput([execution.stdout, execution.stderr].filter(Boolean).join('\n') || 'Code finished without printing output.')
      setPendingCodeAnswer(code)
      setMessage('Code ran successfully. Evaluating your solution...')
      setMessageIsError(false)
      await saveAndEvaluateAnswer(code)
    } catch (error) {
      setCodingExecutionStatus('FAILED')
      setCodingOutput(error instanceof Error ? error.message : 'Code execution failed.')
      setMessage('Could not run this code. Check your connection and try again.')
      setMessageIsError(true)
    } finally {
      setIsRunningCode(false)
    }
  }

  async function handleCheckCodeResult() {
    if (!codingSubmissionId || isRunningCode || savingAnswer) return
    setIsRunningCode(true)
    setMessage('Checking code execution...')
    setMessageIsError(false)

    try {
      if (codingExecutionStatus === 'SUCCEEDED' && pendingCodeAnswer) {
        await saveAndEvaluateAnswer(pendingCodeAnswer)
      } else {
        await pollCodingSubmission(codingSubmissionId, codingSubmittedCode)
      }
    } catch {
      setMessage('Could not check the code execution result. Please try again.')
      setMessageIsError(true)
    } finally {
      setIsRunningCode(false)
    }
  }

  async function handleCompleteInterview() {
    if (isCompletingInterview) return

    if (!accessToken || !interviewId || !answerEvaluated) {
      setMessage('Submit and review your current answer before ending the interview.')
      setMessageIsError(true)
      return
    }

    if (!window.confirm('End this interview now? You will not be able to continue it.')) {
      return
    }

    setIsCompletingInterview(true)
    setMessage('Completing your interview...')
    setMessageIsError(false)

    try {
      const response = await fetch(
        `${API_BASE_URL}/api/v1/interviews/${interviewId}/complete`,
        {
          method: 'POST',
          headers: { Authorization: `Bearer ${accessToken}` },
        },
      )

      const result: { detail?: string } = await response.json()

      if (!response.ok) {
        setMessage(result.detail ?? 'Could not complete your interview.')
        setMessageIsError(true)
        return
      }

      setInterviewCompleted(true)
      navigateTo('/candidate/complete')
      setMessage('')
    } catch {
      setMessage('Cannot reach the AURA server. Please try again.')
      setMessageIsError(true)
    } finally {
      setIsCompletingInterview(false)
    }
  }

  async function handleTimeExpired() {
    if (!accessToken || !interviewId) return

    setMessage('Time is up. Finishing your practice…')
    setMessageIsError(false)
    if (
      route === '/candidate/interview/question'
      && !answerEvaluated
      && questionStage !== 'CODING'
      && answeredText.trim()
    ) {
      await saveAndEvaluateAnswer(answeredText)
    }

    try {
      const response = await fetch(
        `${API_BASE_URL}/api/v1/interviews/${interviewId}/complete`,
        {
          method: 'POST',
          headers: { Authorization: `Bearer ${accessToken}` },
        },
      )
      const result: { detail?: string; status?: string; current_stage?: InterviewStage; deadline_at?: string | null } = await response.json()
      if (!response.ok) {
        setMessage(result.detail ?? 'Time is up, but AURA could not finish this practice. Reopen it to recover your work.')
        setMessageIsError(true)
        return
      }
      if (result.status === 'COMPLETED' || result.current_stage === 'COMPLETED') {
        setInterviewCompleted(true)
        setTimeRemainingSeconds(null)
        setMessage('Time is up. Your practice is complete.')
        navigateTo('/candidate/complete')
      } else {
        setCurrentStage(result.current_stage ?? currentStage)
        setDeadlineAt(result.deadline_at ?? null)
        setPracticeQuestionsCompleted(0)
        setFirstQuestion('')
        setTurnId('')
        setAnsweredText('')
        setAnswerOptions(null)
        setCandidateEvaluation(null)
        setAnswerEvaluated(false)
        setMessage('Section time ended. The next section is ready.')
        navigateTo('/candidate/interview')
      }
    } catch {
      setMessage('Time is up, but AURA could not reach the server to finish this practice.')
      setMessageIsError(true)
    }
  }

  const toast = message ? (
    <div
      className={`action-toast${messageIsError ? ' action-toast-error' : ''}`}
      role={messageIsError ? 'alert' : 'status'}
      aria-live={messageIsError ? 'assertive' : 'polite'}
      aria-atomic="true"
    >
      <span>{message}</span>
      <button
        type="button"
        className="toast-dismiss"
        onClick={() => setMessage('')}
        aria-label="Dismiss notification"
      >
        <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true">
          <path d="m5 5 10 10M15 5 5 15" fill="none" stroke="currentColor" strokeLinecap="round" strokeWidth="1.8" />
        </svg>
      </button>
    </div>
  ) : null

  const cancelConfirmationToast = cancelConfirmation ? (
    <section
      className="action-toast cancel-confirmation"
      role="region"
      aria-label="Confirm practice cancellation"
      aria-live="polite"
    >
      <div className="cancel-confirmation-copy">
        <strong>Cancel this practice?</strong>
        <span>
          Your {cancelConfirmation.role} practice cannot be resumed after cancellation.
        </span>
      </div>
      <div className="cancel-confirmation-actions">
        <button
          type="button"
          className="secondary-button"
          onClick={() => setCancelConfirmation(null)}
        >
          Keep practice
        </button>
        <button
          type="button"
          className="cancel-confirm-button"
          onClick={() => void handleCancelInterview(cancelConfirmation)}
          disabled={candidateInterviewActionId !== ''}
        >
          Cancel practice
        </button>
      </div>
    </section>
  ) : null

  if (currentUser?.is_platform_owner) {
    return (
      <>
        <AppHeader theme={theme} onToggleTheme={toggleTheme} />
        <main className="owner-main">
          <PlatformOwnerPage
            accessToken={accessToken}
            fullName={currentUser.full_name}
            email={currentUser.email}
            apiBaseUrl={API_BASE_URL}
            onLogout={handleLogout}
            onEmailChanged={(email) => setCurrentUser((current) => current ? { ...current, email } : current)}
          />
        </main>
        <AuraIntro />
      </>
    )
  }

  if (currentUser && (currentUser.is_admin || currentUser.is_faculty)) {
    return (
      <>
        <AppHeader theme={theme} onToggleTheme={toggleTheme} />
        {toast}
        <main>
          <StaffWorkspacePage
            key={route}
            apiBaseUrl={API_BASE_URL}
            accessToken={accessToken}
            user={currentUser}
            route={route}
            selectedReport={selectedReport}
            candidateId={candidateProfileId}
            candidates={adminCandidates}
            candidateTotal={adminCandidateTotal}
            candidateSearch={adminCandidateQuery}
            candidatePerformance={adminCandidatePerformance}
            isLoadingCandidates={isLoadingAdminCandidates}
            isLoadingMoreCandidates={isLoadingMoreAdminCandidates}
            isLoadingCandidatePerformance={isLoadingAdminCandidatePerformance}
            candidateError={candidateProfileId
              ? adminCandidatePerformanceError
              : adminCandidateError}
            adminDashboard={adminDashboard}
            isLoadingAdminDashboard={isLoadingAdminDashboard}
            reportTurns={reportTurns}
            isLoadingReports={isLoadingReports}
            isLoadingTurns={isLoadingTurns}
            isLoadingMoreReports={isLoadingMoreReports}
            hasMoreReports={hasMoreReports}
            reportInterviews={reportInterviews}
            facultyUsers={facultyUsers}
            facultySelections={facultySelections}
            adminUserQuery={adminUserQuery}
            adminUsers={adminUsers}
            userSavingId={userSavingId}
            assignmentSavingId={assignmentSavingId}
            reportBackLabel={reportReturnPath.startsWith('/admin/candidates/')
              ? 'Back to candidate'
              : 'Back to interviews'}
            onNavigate={(path) => {
              setSelectedReport(null)
              setReportTurns([])
              navigateTo(path)
            }}
            onLogout={handleLogout}
            onBackToReports={() => {
              setSelectedReport(null)
              setReportTurns([])
              setMessage('')
              navigateTo(reportReturnPath || (currentUser.is_admin ? '/admin/reports' : '/faculty/reports'))
              setReportReturnPath('')
            }}
            onOpenReport={(interview) => void handleOpenReport(interview)}
            onOpenCandidateInterview={(interview, candidateId) => {
              void handleOpenReport(
                {
                  id: interview.id,
                  candidate_name: interview.candidate_name,
                  role: interview.role,
                  faculty_user_id: interview.faculty_user_id,
                },
                `/admin/candidates/${candidateId}`,
              )
            }}
            onOpenCandidate={(candidateId) => {
              setSelectedReport(null)
              setReportTurns([])
              setAdminCandidatePerformance(null)
              setAdminCandidatePerformanceError('')
              setIsLoadingAdminCandidatePerformance(true)
              navigateTo(`/admin/candidates/${candidateId}`)
            }}
            onBackToCandidates={() => {
              setAdminCandidatePerformance(null)
              navigateTo('/admin/candidates')
            }}
            onCandidateSearchChange={setAdminCandidateQuery}
            onLoadMoreCandidates={() => void handleLoadMoreAdminCandidates()}
            onRetryCandidates={() => setAdminCandidateReload((value) => value + 1)}
            onRetryCandidatePerformance={() => {
              setAdminCandidatePerformanceError('')
              setIsLoadingAdminCandidatePerformance(true)
              setAdminCandidatePerformanceReload((value) => value + 1)
            }}
            onLoadMoreReports={() => void handleLoadMoreReports()}
            onFacultySelection={(interviewId, facultyUserId) => {
              setFacultySelections((current) => ({
                ...current,
                [interviewId]: facultyUserId,
              }))
            }}
            onAssignFaculty={(interview) => void handleAssignFaculty(interview)}
            onAdminUserQueryChange={setAdminUserQuery}
            onUpdateUser={handleUpdateAdminUser}
            onUserActiveChange={handleAdminUserActiveChange}
          />
        </main>
        <AuraIntro />
      </>
    )
  }
  if (interviewCompleted || route === '/candidate/complete') {
    return (
      <>
        <AppHeader theme={theme} onToggleTheme={toggleTheme} />
        {toast}
        <main>
          <InterviewCompletePage
            onReturnHome={() => {
              clearPracticeState()
              void loadCandidateWorkspace(accessToken)
              navigateTo('/candidate')
            }}
          />
        </main>
        <AuraIntro />
      </>
    )
  }
  if (currentUser && !currentUser.is_admin && !currentUser.is_faculty && route === '/candidate/activate-college') {
    return (
      <>
        <AppHeader theme={theme} onToggleTheme={toggleTheme} />
        {toast}
        <main>
          <CollegeActivationPage
            apiBaseUrl={API_BASE_URL}
            accessToken={accessToken}
            onBack={() => navigateTo('/candidate')}
            onContinueToLogin={() => {
              setAccessToken('')
              setCurrentUser(null)
              setMessage('College workspace activated. Sign in to continue as its administrator.')
              setMessageIsError(false)
              navigateTo('/login')
            }}
          />
        </main>
        <AuraIntro />
      </>
    )
  }
  if (!currentUser && route === '/start') {
    return (
      <>
        {toast}
        <main className="main-auth first-run-main">
          <FirstRunPage
            apiBaseUrl={API_BASE_URL}
            onToggleTheme={toggleTheme}
            onChooseCandidate={() => navigateTo('/login')}
            onSignIn={() => navigateTo('/login')}
            onActivationComplete={(collegeName, activatedEmail) => {
              setEmail(activatedEmail)
              setPassword('')
              setMessage(`${collegeName} account is ready. Sign in to continue.`)
              setMessageIsError(false)
              navigateTo('/login')
            }}
          />
        </main>
        <AuraIntro />
      </>
    )
  }
  return (
    <>
      {route !== '/login' && <AppHeader
        theme={theme}
        onToggleTheme={toggleTheme}
        rightAction={
          currentUser && !currentUser.is_admin && !currentUser.is_faculty
            && route.startsWith('/candidate/interview')
            && interviewId ? (
              <div className="interview-header-actions">
                {timeRemainingSeconds !== null && (
                  <span
                    className={`practice-countdown${timeRemainingSeconds < 60 ? ' is-urgent' : ''}`}
                    role="timer"
                    aria-label={`Time remaining ${formatRemainingTime(timeRemainingSeconds)}`}
                  >
                    {formatRemainingTime(timeRemainingSeconds)}
                  </span>
                )}
                <button
                  type="button"
                  className="secondary-button pause-practice-button header-pause-button"
                  onClick={() => void handlePauseInterview()}
                  disabled={candidateInterviewActionId !== '' || isCompletingInterview}
                >
                  {candidateInterviewActionId === interviewId ? 'Saving…' : 'Save and finish later'}
                </button>
              </div>
            ) : undefined
        }
      />}
      {toast}
      {cancelConfirmationToast}

      <main className={route === '/login' ? 'main-auth main-auth-login' : route === '/register' ? 'main-auth' : undefined}>
        {currentUser && !currentUser.is_admin && !currentUser.is_faculty && route.startsWith('/candidate/') && route !== '/candidate/complete' && !route.startsWith('/candidate/interview') && (
          <nav className="candidate-page-nav" aria-label="Candidate navigation">
            <button
              type="button"
              className="secondary-button candidate-back-button"
              onClick={() => navigateTo(
                route === '/candidate/role' ? '/candidate/resume' : '/candidate',
              )}
            >
              {route === '/candidate/resume' ? '← Back to practice home'
                : route === '/candidate/role' ? '← Back to resume'
                  : '← Practice home'}
            </button>
            <button type="button" className="secondary-button" onClick={handleLogout}>
              Log out
            </button>
          </nav>
        )}
        {currentUser && !currentUser.is_admin && !currentUser.is_faculty
          && route.startsWith('/candidate/')
          && route !== '/candidate/complete'
          && route !== '/candidate/resume-insights' && (
          <nav className="workflow-progress" aria-label="Interview setup progress">
            {[
              { path: '/candidate/resume', label: 'Resume' },
              { path: '/candidate/role', label: 'Role' },
              { path: '/candidate/interview', label: 'Interview' },
            ].map((step, index) => {
              const activeIndex = route.includes('/interview') ? 2
                : route === '/candidate/role' ? 1 : 0
              return (
                <div
                  className={`workflow-step${index < activeIndex ? ' is-complete' : ''}${index === activeIndex ? ' is-active' : ''}`}
                  key={step.path}
                  aria-current={index === activeIndex ? 'step' : undefined}
                >
                  <span className="workflow-step-index">{index + 1}</span>
                  <span>{step.label}</span>
                  {index < activeIndex && <span className="workflow-step-status">Done</span>}
                </div>
              )
            })}
          </nav>
        )}
        <section
          key={route}
          className={`welcome-panel${route.startsWith('/candidate/interview') ? ' interview-panel' : ''}${route === '/login' || route === '/register' ? ' auth-page' : ''}${route === '/candidate/resume' || route === '/candidate/role' ? ' candidate-setup-panel' : ''}`}
          aria-labelledby={route === '/candidate' ? 'candidate-dashboard-heading' : 'welcome-heading'}
        >
          {route === '/login' && (
            <div className="auth-brand-row">
              <button type="button" className="auth-brand-button" onClick={toggleTheme} aria-label="Toggle color theme">
                <AuraMark />
                <span>AURA</span>
              </button>
              <DesktopUpdateControl />
            </div>
          )}
          {route !== '/candidate' && (
          <div className="welcome-copy">
            {(route === '/login' || route === '/register') && (
              <p className="eyebrow auth-eyebrow">INTERVIEW PRACTICE, BUILT AROUND YOU</p>
            )}
            <h1 id="welcome-heading">
              {route === '/login' ? <>Turn your <span className="auth-glow-word">experience</span> into <span className="auth-glow-word">confidence.</span></>
                : route === '/register' ? 'Create your candidate account.'
                : route === '/candidate' ? `Welcome back, ${currentUser?.full_name ?? ''}.`
                  : route === '/candidate/resume-insights' ? 'Get a clearer view of your experience.'
                    : route === '/candidate/resume' ? 'Start with your resume.'
                      : route === '/candidate/role' ? 'Choose your interview role.'
                        : route === '/candidate/interview' ? 'Your interview is ready.'
                          : route === '/candidate/interview/feedback' ? 'Take a moment to review.'
                            : 'Focus on the question in front of you.'}
            </h1>
            {route !== '/login' && <p className="intro-copy">
              {route === '/register'
                ? 'Create a candidate account to save your resume and interview practice.'
                : route === '/candidate'
                ? 'Pick up a saved practice or start a fresh session.'
                : route === '/candidate/resume-insights'
                  ? 'Explore roles, strengths, and ways to improve your resume.'
                : route === '/candidate/resume'
                  ? 'Upload your resume to tailor questions to your experience.'
                  : route === '/candidate/role'
                    ? 'Check the extracted details and choose the role you want to practice.'
                    : route.startsWith('/candidate/interview')
                      ? 'Your practice is underway. Take your time with each question.'
                      : 'Sign in to continue to your AURA workspace.'}
            </p>}
          </div>
          )}

          {currentUser && !currentUser.is_admin && !currentUser.is_faculty && route === '/candidate' && (
            <CandidateDashboardPage
              fullName={currentUser.full_name}
              dashboard={candidateDashboard}
              interviews={candidateInterviews}
              isLoading={isLoadingCandidateDashboard}
              error={candidateDashboardError}
              activeActionId={candidateInterviewActionId}
              onLogout={handleLogout}
              onNewPractice={() => navigateTo('/candidate/resume')}
              onResumeInsights={() => navigateTo('/candidate/resume-insights')}
              onRetry={() => void loadCandidateWorkspace(accessToken)}
              onRequestCancel={(interviewId) => {
                const interview = candidateInterviews.find(
                  (candidateInterview) => candidateInterview.id === interviewId,
                )
                if (!interview) return
                setMessage('')
                setCancelConfirmation(interview)
              }}
              onResume={(interviewId) => {
                const interview = candidateInterviews.find(
                  (candidateInterview) => candidateInterview.id === interviewId,
                )
                if (interview) void handleResumeInterview(interview)
              }}
            />
          )}
          {currentUser && !currentUser.is_admin && !currentUser.is_faculty
            && route === '/candidate/resume-insights' && (
              <CandidateResumeInsightsPage
                apiBaseUrl={API_BASE_URL}
                accessToken={accessToken}
              />
            )}

          {!currentUser && (route === '/login' || route === '/register') && (
            <AuthenticationPage
              apiBaseUrl={API_BASE_URL}
              mode={route === '/register' ? 'register' : 'login'}
              isSubmitting={isAuthenticating}
              registrationPending={registrationPending}
              registrationOtp={registrationOtp}
              fullName={fullName}
              email={email}
              password={password}
              onFullNameChange={setFullName}
              onEmailChange={setEmail}
              onPasswordChange={setPassword}
              onRegistrationOtpChange={setRegistrationOtp}
              onVerifyRegistrationOtp={handleVerifyRegistrationOtp}
              onResendRegistrationOtp={() => void handleResendRegistrationOtp()}
              onSubmit={route === '/register' ? handleRegister : handleLogin}
              onBackToStart={() => {
                setMessage('')
                setMessageIsError(false)
                navigateTo('/start')
              }}
              onSwitchMode={() => {
                navigateTo(route === '/register' ? '/login' : '/register')
                setMessage('')
                setMessageIsError(false)
              }}
            />
          )}
          {currentUser && !currentUser.is_admin && !currentUser.is_faculty && route === '/candidate/resume' && (
            <CandidateResumePage
              resumeFile={resumeFile}
              onFileChange={handleResumeChange}
              onContinue={handleStartPractice}
            />
          )}

          {route === '/candidate/role' && resumeText && (
            <CandidateRolePage
              apiBaseUrl={API_BASE_URL}
              resumeText={resumeText}
              targetRole={targetRole}
              sectionType={sectionType}
              timeLimitMinutes={timeLimitMinutes}
              companyPatternId={companyPatternId}
              onRoleChange={setTargetRole}
              onSectionTypeChange={setSectionType}
              onTimeLimitChange={setTimeLimitMinutes}
              onCompanyPatternChange={setCompanyPatternId}
              onChooseDifferentResume={() => navigateTo('/candidate/resume')}
              onCreateInterview={() => void handleCreateInterview()}
            />
          )}

          {route === '/candidate/interview' && interviewId && !firstQuestion && (
            <>
              {interviewCreatedAt && (
                <p className="interview-created-at">
                  Created {new Date(interviewCreatedAt).toLocaleString(undefined, {
                    dateStyle: 'medium',
                    timeStyle: 'short',
                  })}
                </p>
              )}
              <button
                type="button"
                className="primary-button"
                onClick={handleGenerateQuestion}
                disabled={isGeneratingQuestion}
              >
                {isGeneratingQuestion ? 'Generating...' : 'Generate first question'}
              </button>
            </>
          )}
          {route === '/candidate/interview/question' && firstQuestion && turnId && !answerEvaluated && (
            <CandidateQuestionPage
              question={firstQuestion}
              stage={questionStage}
              codingLanguage={codingLanguage}
              sourceCode={sourceCode}
              answeredText={answeredText}
              answerOptions={answerOptions}
              savingAnswer={savingAnswer}
              answerEvaluated={answerEvaluated}
              isRunningCode={isRunningCode}
              codingExecutionStatus={codingExecutionStatus}
              codingOutput={codingOutput}
              pendingCodeAnswer={pendingCodeAnswer}
              onCodingLanguageChange={setCodingLanguage}
              onSourceCodeChange={setSourceCode}
              onAnswerChange={setAnsweredText}
              onRetryEvaluation={() => void saveAndEvaluateAnswer(pendingCodeAnswer)}
              onCheckCodeResult={() => void handleCheckCodeResult()}
              onRunCode={() => void handleRunCode()}
              onSubmitAnswer={() => void handleSubmitAnswer()}
            />
          )}

          {route === '/candidate/interview/question' && answerEvaluated && (
            <CandidateAlreadyAnsweredPage
              onReview={() => navigateTo('/candidate/interview/feedback')}
            />
          )}

          {route === '/candidate/interview/feedback' && answerEvaluated && (
            <CandidateFeedbackPage
              question={firstQuestion}
              stage={questionStage}
              answer={answeredText}
              sourceCode={sourceCode}
              isClosing={currentStage === 'CLOSING'}
              isCompleting={isCompletingInterview}
              isGenerating={isGeneratingQuestion}
              onComplete={() => void handleCompleteInterview()}
              onContinue={() => void handleGenerateQuestion()}
              evaluation={candidateEvaluation}
            />
          )}
        </section>
      </main>
      {currentUser
        && !currentUser.is_admin
        && !currentUser.is_faculty
        && route === '/candidate/interview/feedback'
        && answerEvaluated && (
          <AuraAssistantWidget
            suggestion={answerSuggestion}
            isGeneratingSuggestion={isGeneratingAnswerSuggestion}
            suggestionError={answerSuggestionError}
            onRetrySuggestion={() => void loadAnswerSuggestion(interviewId, turnId, questionStage)}
          />
        )}
      <AuraIntro />
    </>
  )
}

export default App

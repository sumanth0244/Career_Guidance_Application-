import React from 'react'
import {
  streamAgent,
  analyzeProfile,
  getDemoProfile,
  getAuthToken,
  authMe,
  authLogout,
  updateOnboardingStatus,
  generateStudentProfile,
  getAgentStatus,
  getMyStudentProfile,
  getSkillForgeInput,
} from './api.js'
import { Logo, Icon } from './components/ui.jsx'
import Landing from './views/Landing.jsx'
import Intake from './views/Intake.jsx'
import AgentRun from './views/AgentRun.jsx'
import Results from './views/Results.jsx'
import Progress from './views/Progress.jsx'
import DeveloperIntelligence from './views/DeveloperIntelligence.jsx'
import OnboardingSources from './views/OnboardingSources.jsx'
import OnboardingQuestions from './views/OnboardingQuestions.jsx'
import ProfileReview from './views/ProfileReview.jsx'
import ResumeBuilder from './views/ResumeBuilder.jsx'
import SkillGames from './views/SkillGames.jsx'
import SkillAssessment from './views/SkillAssessment.jsx'
import AuthModal from './views/AuthModal.jsx'

const EMPTY = {
  name: '',
  role: 'data-scientist',
  currentRole: '',
  experience: '0-1',
  goal: '',
  skills: [],
  certifications: [],
  hoursPerWeek: 10,
  weeks: 12,
  learningStyle: 'mixed',
  projects: 0,
  location: '',
  github: '',
  linkedin: '',
  linkedinHeadline: '',
  linkedinConnections: '',
  linkedinPosts: '',
}

const PATH_TO_VIEW = {
  '/': 'landing',
  '/register': 'register',
  '/login': 'login',
  '/intake': 'intake',
  '/onboarding/sources': 'onboarding_sources',
  '/onboarding/processing': 'onboarding_processing',
  '/onboarding/questions': 'onboarding_questions',
  '/onboarding/review': 'onboarding_review',
  '/dashboard': 'results',
  '/resumes': 'resume_builder',
  '/games': 'skill_games',
  '/assessment': 'skill_assessment',
  '/assessment/domains': 'skill_assessment_domains',
  '/assessment/agent': 'skill_assessment_agent',
  '/progress': 'progress',
  '/developer': 'developer',
}

const VIEW_TO_PATH = {
  landing: '/',
  register: '/register',
  login: '/login',
  intake: '/intake',
  run: '/intake',
  onboarding_sources: '/onboarding/sources',
  onboarding_processing: '/onboarding/processing',
  onboarding_questions: '/onboarding/questions',
  onboarding_review: '/onboarding/review',
  results: '/dashboard',
  resume_builder: '/resumes',
  skill_games: '/games',
  skill_assessment: '/assessment',
  skill_assessment_domains: '/assessment/domains',
  skill_assessment_agent: '/assessment/agent',
  progress: '/progress',
  developer: '/developer',
}

function stageForStudent(student) {
  const st = student?.onboarding_status || 'account_created'
  if (st === 'onboarding_completed' || st === 'profile_approved') return 'results'
  if (st === 'profile_review_pending') return 'onboarding_review'
  if (st === 'clarification_in_progress' || st === 'extraction_completed') return 'onboarding_questions'
  if (st === 'extraction_in_progress' || st === 'sources_submitted') return 'onboarding_processing'
  return 'onboarding_sources'
}

export default function App() {
  const initialView = PATH_TO_VIEW[window.location.pathname] || 'landing'
  const [view, setView] = React.useState(initialView)
  const [profile, setProfile] = React.useState(EMPTY)
  const [steps, setSteps] = React.useState([])
  const [result, setResult] = React.useState(null)
  const [progressId, setProgressId] = React.useState(null)
  const [running, setRunning] = React.useState(false)
  const [error, setError] = React.useState('')
  const [toast, setToast] = React.useState('')
  const [scrolled, setScrolled] = React.useState(false)
  const [mobileMenuOpen, setMobileMenuOpen] = React.useState(false)
  const [exploreMenuOpen, setExploreMenuOpen] = React.useState(false)
  const abortRef = React.useRef(null)

  const [student, setStudent] = React.useState(() => {
    try {
      const saved = localStorage.getItem('sf_student')
      return saved ? JSON.parse(saved) : null
    } catch (_) {
      return null
    }
  })
  const [authReady, setAuthReady] = React.useState(!getAuthToken())
  const [authMode, setAuthMode] = React.useState(initialView === 'register' ? 'register' : 'login')
  const [showAuth, setShowAuth] = React.useState(initialView === 'register' || initialView === 'login')
  const [intelStatus, setIntelStatus] = React.useState(null)
  const [activeProfileId, setActiveProfileId] = React.useState(null)
  const [careerOverrides, setCareerOverrides] = React.useState({})

  const navigate = React.useCallback((nextView, replace = false) => {
    setView(nextView)
    setError('')
    const targetPath = VIEW_TO_PATH[nextView] || '/'
    if (window.location.pathname !== targetPath) {
      if (replace) window.history.replaceState({}, '', targetPath)
      else window.history.pushState({}, '', targetPath)
    }
    window.scrollTo({ top: 0, behavior: 'instant' in window ? 'instant' : 'auto' })
  }, [])

  React.useEffect(() => {
    const onPop = () => {
      const v = PATH_TO_VIEW[window.location.pathname] || 'landing'
      setView(v)
    }
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [])

  const launchSkillForgeFromProfile = React.useCallback(async (pid, overrides = {}) => {
    const mapped = await getSkillForgeInput(pid, overrides)
    const payload = { ...EMPTY, ...mapped }
    setProfile(payload)
    setSteps([])
    setIntelStatus(null)
    setResult(null)
    setProgressId(null)
    setError('')
    setRunning(true)
    navigate('run')
    const ctrl = new AbortController()
    abortRef.current = ctrl
    try {
      await streamAgent(payload, {
        signal: ctrl.signal,
        onStep: (s) => setSteps((prev) => [...prev, s]),
        onResult: (r) => {
          setResult(r)
          if (r.progressId) setProgressId(r.progressId)
        },
      })
    } catch (e) {
      if (e.name !== 'AbortError') {
        const r = await analyzeProfile(payload)
        setResult(r)
        if (r.progressId) setProgressId(r.progressId)
      }
    } finally {
      setRunning(false)
      abortRef.current = null
    }
  }, [navigate])

  const pollExtractionTask = React.useCallback(async (taskId) => {
    setRunning(true)
    setError('')
    setIntelStatus({ current_step: 'planning', overall_progress: 5, agents: [] })
    navigate('onboarding_processing')
    try {
      let finished = false
      while (!finished) {
        const st = await getAgentStatus(taskId)
        setIntelStatus(st)
        if (st.overall_status === 'waiting_for_conversation' || st.overall_status === 'completed') {
          finished = true
          setRunning(false)
          const me = await authMe()
          setStudent(me)
          localStorage.setItem('sf_student', JSON.stringify(me))
          setActiveProfileId(st.profile_id || me.active_profile_id)
          if (st.missing_fields_count > 0 || st.conflicting_fields_count > 0) {
            navigate('onboarding_questions')
          } else {
            navigate('onboarding_review')
          }
          break
        }
        if (st.overall_status === 'failed') {
          finished = true
          setRunning(false)
          setError('Multi-agent profile extraction failed. Please check your sources and try again.')
          break
        }
        await new Promise((r) => setTimeout(r, 1200))
      }
    } catch (e) {
      setRunning(false)
      setError(e.message || 'Could not retrieve agent extraction progress')
    }
  }, [navigate])

  // Restore session and enforce protected onboarding/dashboard route rules on load/refresh
  React.useEffect(() => {
    if (!getAuthToken()) {
      setAuthReady(true)
      return
    }
    authMe()
      .then(async (me) => {
        setStudent(me)
        localStorage.setItem('sf_student', JSON.stringify(me))
        if (me.active_profile_id) {
          setActiveProfileId(me.active_profile_id)
        } else {
          const ex = await getMyStudentProfile().catch(() => null)
          if (ex?.id) setActiveProfileId(ex.id)
        }

        const curPath = window.location.pathname
        const isCompleted = me.onboarding_status === 'onboarding_completed'
        if (!isCompleted && curPath === '/dashboard') {
          const resumeView = stageForStudent(me)
          navigate(resumeView, true)
          if (resumeView === 'onboarding_processing' && me.active_task_id) {
            pollExtractionTask(me.active_task_id)
          }
        } else if (isCompleted && curPath === '/dashboard' && !result) {
          const pid = me.active_profile_id
          if (pid) await launchSkillForgeFromProfile(pid, {})
        }
      })
      .catch(() => {
        setStudent(null)
      })
      .finally(() => setAuthReady(true))
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  // Guard protected routes when navigating client-side
  React.useEffect(() => {
    if (!authReady) return
    const onboardingViews = new Set(['onboarding_sources', 'onboarding_processing', 'onboarding_questions', 'onboarding_review'])
    if (onboardingViews.has(view) && !student) {
      setAuthMode('register')
      setShowAuth(true)
      navigate('register', true)
      return
    }
    if (view === 'results' && student && student.onboarding_status !== 'onboarding_completed' && !result) {
      navigate(stageForStudent(student), true)
    }
  }, [view, student, authReady, result, navigate])

  React.useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8)
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  React.useEffect(() => {
    if (!toast) return
    const t = setTimeout(() => setToast(''), 2600)
    return () => clearTimeout(t)
  }, [toast])

  const run = async (input) => {
    const payload = { ...EMPTY, ...input }
    setProfile(payload)
    setSteps([])
    setIntelStatus(null)
    setResult(null)
    setProgressId(null)
    setError('')
    setRunning(true)
    navigate('run')
    const ctrl = new AbortController()
    abortRef.current = ctrl
    try {
      await streamAgent(payload, {
        signal: ctrl.signal,
        onStep: (s) => setSteps((prev) => [...prev, s]),
        onResult: (r) => {
          setResult(r)
          if (r.progressId) setProgressId(r.progressId)
        },
      })
    } catch (e) {
      if (e.name !== 'AbortError') {
        try {
          const r = await analyzeProfile(payload)
          setResult(r)
          if (r.progressId) setProgressId(r.progressId)
        } catch (e2) {
          setError(e2.message || 'The agent could not finish. Is the backend running?')
        }
      }
    } finally {
      setRunning(false)
      abortRef.current = null
    }
  }

  const handleSubmitOnboardingSources = async (sourcePayload) => {
    setRunning(true)
    setError('')
    try {
      const gen = await generateStudentProfile(sourcePayload)
      setActiveProfileId(gen.profile_id)
      const me = await authMe()
      setStudent(me)
      localStorage.setItem('sf_student', JSON.stringify(me))
      await pollExtractionTask(gen.task_id)
    } catch (e) {
      setRunning(false)
      setError(e.message || 'Failed to start Student Intelligence agents')
    }
  }

  const handleApprovedLaunch = async (pid) => {
    const me = await authMe()
    setStudent(me)
    localStorage.setItem('sf_student', JSON.stringify(me))
    setToast('Profile approved — launching SkillForge Career Engine')
    await launchSkillForgeFromProfile(pid, careerOverrides)
  }

  // Move to results once SkillForge's stream finishes
  React.useEffect(() => {
    if (view !== 'run' || !result || intelStatus) return
    const t = setTimeout(() => navigate('results'), 700)
    return () => clearTimeout(t)
  }, [result, view, intelStatus, navigate])

  const loadDemo = async () => {
    try {
      const demo = await getDemoProfile()
      setProfile({ ...EMPTY, ...demo })
      navigate('intake')
      setToast('Sample profile loaded — edit anything you like')
    } catch (e) {
      setToast('Could not load the sample profile')
    }
  }

  const cancel = () => {
    abortRef.current?.abort()
    setRunning(false)
    setIntelStatus(null)
    navigate(view === 'onboarding_processing' ? 'onboarding_sources' : 'intake')
  }

  const startOver = () => {
    setResult(null)
    setSteps([])
    setIntelStatus(null)
    setProgressId(null)
    navigate('intake')
  }

  const handleLogout = async () => {
    await authLogout()
    setStudent(null)
    setActiveProfileId(null)
    setResult(null)
    navigate('landing')
    setToast('Signed out')
  }

  const handleAuthSuccess = async (me, modeUsed) => {
    setStudent(me)
    setShowAuth(false)
    if (me.active_profile_id) setActiveProfileId(me.active_profile_id)

    if (modeUsed === 'register' || me.onboarding_status === 'account_created' || me.onboarding_status === 'onboarding_started') {
      const updated = await updateOnboardingStatus('onboarding_started').catch(() => me)
      setStudent(updated)
      localStorage.setItem('sf_student', JSON.stringify(updated))
      setToast(`Welcome, ${updated.full_name}! Let's build your student profile.`)
      navigate('onboarding_sources')
      return
    }

    if (me.onboarding_status === 'onboarding_completed') {
      setToast(`Welcome back, ${me.full_name}`)
      const pid = me.active_profile_id || (await getMyStudentProfile().catch(() => null))?.id
      if (pid) {
        setActiveProfileId(pid)
        await launchSkillForgeFromProfile(pid, {})
      } else {
        navigate('results')
      }
      return
    }

    // Resume unfinished onboarding at exact stage
    const resumeView = stageForStudent(me)
    setToast(`Resuming your onboarding, ${me.full_name}`)
    navigate(resumeView)
    if (resumeView === 'onboarding_processing' && me.active_task_id) {
      await pollExtractionTask(me.active_task_id)
    }
  }

  React.useEffect(() => {
    const onKey = (e) => {
      if (e.key === 'Escape') {
        setMobileMenuOpen(false)
        setExploreMenuOpen(false)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const openDashboard = async () => {
    setMobileMenuOpen(false)
    setExploreMenuOpen(false)
    if (result) {
      navigate('results')
      return
    }
    if (student && student.onboarding_status !== 'onboarding_completed') {
      navigate(stageForStudent(student))
      return
    }
    if (activeProfileId) {
      await launchSkillForgeFromProfile(activeProfileId, {})
      return
    }
    navigate('intake')
  }

  const goNav = (targetView) => {
    setMobileMenuOpen(false)
    setExploreMenuOpen(false)
    navigate(targetView)
  }

  const goLandingAnchor = (e, hash) => {
    setMobileMenuOpen(false)
    setExploreMenuOpen(false)
    if (view !== 'landing') {
      e.preventDefault()
      navigate('landing')
      setTimeout(() => {
        const el = document.querySelector(hash)
        if (el) el.scrollIntoView({ behavior: 'smooth' })
      }, 60)
    }
  }

  return (
    <>
      <nav className={`nav ${scrolled ? 'scrolled' : ''}`}>
        <div className="wrap nav-inner">
          <button
            className="nav-brand-btn"
            onClick={() => goNav('landing')}
            aria-label="SkillForge AI home"
          >
            <Logo />
          </button>

          <div className="nav-links">
            {(student || result) && (
              <button
                className={`nav-link nav-link-primary ${view === 'results' ? 'active' : ''}`}
                type="button"
                onClick={openDashboard}
              >
                Dashboard
              </button>
            )}
            <a className="nav-link nav-secondary-link" href="#how" onClick={(e) => goLandingAnchor(e, '#how')}>How It Works</a>
            <a className="nav-link nav-secondary-link" href="#features" onClick={(e) => goLandingAnchor(e, '#features')}>Capabilities</a>
            <a className="nav-link nav-secondary-link" href="#responsible" onClick={(e) => goLandingAnchor(e, '#responsible')}>Responsible AI</a>
            <button className={`nav-link ${view === 'developer' ? 'active' : ''}`} type="button" onClick={() => goNav('developer')}>Developer Agent</button>

            <div className="nav-explore-wrap">
              <button
                type="button"
                className="nav-link"
                aria-expanded={exploreMenuOpen}
                onClick={() => setExploreMenuOpen((o) => !o)}
              >
                More ▾
              </button>
              {exploreMenuOpen && (
                <div className="nav-dropdown" role="menu">
                  <a className="nav-dropdown-item" href="#how" onClick={(e) => goLandingAnchor(e, '#how')}>How It Works</a>
                  <a className="nav-dropdown-item" href="#features" onClick={(e) => goLandingAnchor(e, '#features')}>Capabilities</a>
                  <a className="nav-dropdown-item" href="#responsible" onClick={(e) => goLandingAnchor(e, '#responsible')}>Responsible AI</a>
                </div>
              )}
            </div>
          </div>

          <div className="nav-actions">
            {student ? (
              <>
                {student.onboarding_status !== 'onboarding_completed' && (
                  <button className="btn btn-primary btn-sm" onClick={() => goNav(stageForStudent(student))}>
                    <Icon name="spark" size={14} /> Resume Onboarding
                  </button>
                )}
                <button
                  className={`btn btn-sm ${view === 'onboarding_review' || view === 'onboarding_sources' ? 'btn-primary' : 'btn-ghost'}`}
                  onClick={() => goNav(activeProfileId ? 'onboarding_review' : 'onboarding_sources')}
                >
                  <Icon name="user" size={14} /> My Profile
                </button>
                <button className={`btn btn-sm ${view === 'resume_builder' ? 'btn-primary' : 'btn-ghost'}`} onClick={() => goNav('resume_builder')}>
                  <Icon name="sparkles" size={14} /> Resume Builder
                </button>
                <button
                  className={`btn btn-sm ${view.startsWith('skill_assessment') ? 'btn-primary' : 'btn-ghost'}`}
                  onClick={() => goNav('skill_assessment')}
                >
                  <Icon name="shield" size={14} /> Skill Assessment
                </button>
                <button className={`btn btn-sm ${view === 'skill_games' ? 'btn-primary' : 'btn-ghost'}`} onClick={() => goNav('skill_games')}>
                  <Icon name="code" size={14} /> Skill Games
                </button>
                <button className={`btn btn-sm ${view === 'progress' ? 'btn-primary' : 'btn-ghost'}`} onClick={() => goNav('progress')}>
                  <span className="live-dot" /> Progress
                </button>
                {result && (
                  <button className="btn btn-ghost btn-sm nav-hide-laptop" onClick={() => { setMobileMenuOpen(false); startOver() }}>
                    <Icon name="refresh" size={15} /> New plan
                  </button>
                )}
                <button className="btn btn-ghost btn-sm" onClick={() => { setMobileMenuOpen(false); handleLogout() }} title={`Signed in as ${student.email}`}>
                  Sign Out ({student.full_name.split(' ')[0]})
                </button>
              </>
            ) : (
              <>
                {result && (
                  <>
                    <button className="btn btn-primary btn-sm" onClick={openDashboard}>
                      <Icon name="chart" size={15} /> Dashboard
                    </button>
                    {progressId && (
                      <button className="btn btn-ghost btn-sm" onClick={() => goNav('progress')}>
                        <span className="live-dot" /> Progress
                      </button>
                    )}
                    <button className="btn btn-ghost btn-sm" onClick={startOver}><Icon name="refresh" size={15} /> New plan</button>
                  </>
                )}
                <button className="btn btn-ghost btn-sm" onClick={() => { setAuthMode('login'); setShowAuth(true); goNav('login') }}>
                  Sign in
                </button>
                <button className="btn btn-primary btn-sm" onClick={() => { setAuthMode('register'); setShowAuth(true); goNav('register') }}>
                  <Icon name="spark" size={15} /> Create account
                </button>
                {!result && (
                  <button className="btn btn-ghost btn-sm nav-hide-laptop" onClick={() => { setMobileMenuOpen(false); loadDemo() }}>
                    <Icon name="play" size={14} /> See a sample
                  </button>
                )}
              </>
            )}
          </div>

          <button
            type="button"
            className="nav-hamburger"
            aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={mobileMenuOpen}
            aria-controls="sf-mobile-nav"
            onClick={() => setMobileMenuOpen((o) => !o)}
          >
            <Icon name={mobileMenuOpen ? 'close' : 'layout'} size={20} />
          </button>
        </div>

        {mobileMenuOpen && (
          <div id="sf-mobile-nav" className="nav-mobile-drawer" role="dialog" aria-label="Mobile navigation">
            <div className="wrap nav-mobile-list">
              {(student || result) && (
                <button type="button" className="btn btn-primary nav-mobile-item" onClick={openDashboard}>
                  <Icon name="chart" size={16} /> Dashboard
                </button>
              )}
              {student && student.onboarding_status !== 'onboarding_completed' && (
                <button type="button" className="btn btn-primary nav-mobile-item" onClick={() => goNav(stageForStudent(student))}>
                  <Icon name="spark" size={16} /> Resume Onboarding
                </button>
              )}
              {student && (
                <>
                  <button type="button" className="btn btn-ghost nav-mobile-item" onClick={() => goNav(activeProfileId ? 'onboarding_review' : 'onboarding_sources')}>
                    <Icon name="user" size={16} /> My Profile
                  </button>
                  <button type="button" className="btn btn-ghost nav-mobile-item" onClick={() => goNav('resume_builder')}>
                    <Icon name="sparkles" size={16} /> Resume Builder
                  </button>
                  <button type="button" className="btn btn-ghost nav-mobile-item" onClick={() => goNav('skill_assessment_domains')}>
                    <Icon name="shield" size={16} /> Skill Assessment — Domain Tests
                  </button>
                  <button type="button" className="btn btn-ghost nav-mobile-item" onClick={() => goNav('skill_assessment_agent')}>
                    <Icon name="brain" size={16} /> Skill Assessment — AI Assessment Agent
                  </button>
                  <button type="button" className="btn btn-ghost nav-mobile-item" onClick={() => goNav('skill_games')}>
                    <Icon name="code" size={16} /> Skill Games
                  </button>
                  <button type="button" className="btn btn-ghost nav-mobile-item" onClick={() => goNav('progress')}>
                    <span className="live-dot" /> Progress
                  </button>
                </>
              )}
              {!student && (progressId || result) && (
                <button type="button" className="btn btn-ghost nav-mobile-item" onClick={() => goNav('progress')}>
                  <span className="live-dot" /> Progress
                </button>
              )}
              <button type="button" className="btn btn-ghost nav-mobile-item" onClick={() => goNav('developer')}>
                <Icon name="cpu" size={16} /> Developer Agent
              </button>
              <a className="btn btn-ghost nav-mobile-item" href="#how" onClick={(e) => goLandingAnchor(e, '#how')}>How It Works</a>
              <a className="btn btn-ghost nav-mobile-item" href="#features" onClick={(e) => goLandingAnchor(e, '#features')}>Capabilities</a>
              <a className="btn btn-ghost nav-mobile-item" href="#responsible" onClick={(e) => goLandingAnchor(e, '#responsible')}>Responsible AI</a>
              {result && (
                <button type="button" className="btn btn-ghost nav-mobile-item" onClick={() => { setMobileMenuOpen(false); startOver() }}>
                  <Icon name="refresh" size={16} /> New Plan
                </button>
              )}
              {student ? (
                <button type="button" className="btn btn-ghost nav-mobile-item" onClick={() => { setMobileMenuOpen(false); handleLogout() }}>
                  Sign Out ({student.full_name.split(' ')[0]})
                </button>
              ) : (
                <>
                  <button type="button" className="btn btn-ghost nav-mobile-item" onClick={() => { setAuthMode('login'); setShowAuth(true); goNav('login') }}>
                    Sign in
                  </button>
                  <button type="button" className="btn btn-primary nav-mobile-item" onClick={() => { setAuthMode('register'); setShowAuth(true); goNav('register') }}>
                    <Icon name="spark" size={16} /> Create account
                  </button>
                  {!result && (
                    <button type="button" className="btn btn-ghost nav-mobile-item" onClick={() => { setMobileMenuOpen(false); loadDemo() }}>
                      <Icon name="play" size={16} /> See a sample
                    </button>
                  )}
                </>
              )}
            </div>
          </div>
        )}
      </nav>

      {(view === 'landing' || view === 'login' || view === 'register') && (
        <Landing
          onStart={() => {
            if (student) {
              navigate(student.onboarding_status === 'onboarding_completed' ? 'intake' : stageForStudent(student))
            } else {
              setAuthMode('register')
              setShowAuth(true)
              navigate('register')
            }
          }}
          onDemo={loadDemo}
        />
      )}

      {view === 'onboarding_sources' && student && (
        <OnboardingSources
          student={student}
          busy={running}
          onBack={() => navigate('landing')}
          onSubmitSources={handleSubmitOnboardingSources}
        />
      )}

      {view === 'onboarding_processing' && (
        <AgentRun steps={steps} running={running} error={error} onCancel={cancel} profile={profile} intelStatus={intelStatus} />
      )}

      {view === 'onboarding_questions' && activeProfileId && (
        <OnboardingQuestions
          profileId={activeProfileId}
          onBack={() => navigate('onboarding_sources')}
          onComplete={() => navigate('onboarding_review')}
        />
      )}

      {view === 'onboarding_review' && activeProfileId && (
        <ProfileReview
          profileId={activeProfileId}
          onApprovedLaunch={handleApprovedLaunch}
          onBack={() => navigate('onboarding_sources')}
          onOpenResumes={() => navigate('resume_builder')}
          onToast={(msg) => setToast(msg)}
        />
      )}
      {view === 'resume_builder' && (
        <ResumeBuilder
          onBack={() => navigate(result ? 'results' : 'onboarding_review')}
          onToast={(msg) => setToast(msg)}
        />
      )}
      {view === 'skill_games' && (
        <SkillGames
          onBack={() => navigate(result ? 'results' : 'onboarding_review')}
          onToast={(msg) => setToast(msg)}
        />
      )}
      {(view === 'skill_assessment' || view === 'skill_assessment_domains' || view === 'skill_assessment_agent') && (
        <SkillAssessment
          initialTab={view === 'skill_assessment_agent' ? 'agent' : 'domains'}
          onBack={() => navigate(result ? 'results' : 'onboarding_review')}
          onToast={(msg) => setToast(msg)}
        />
      )}

      {view === 'intake' && (
        <Intake
          initial={profile}
          onRun={run}
          onRunIntelligence={(req) => {
            setCareerOverrides(req.formOverrides || {})
            if (!student) {
              setAuthMode('register')
              setShowAuth(true)
              navigate('register')
            } else {
              handleSubmitOnboardingSources(req.payload)
            }
          }}
          onBack={() => navigate('landing')}
          onDemo={loadDemo}
          busy={running}
          student={student}
          existingProfileId={activeProfileId}
          onOpenExistingProfile={(pid) => { setActiveProfileId(pid); navigate('onboarding_review') }}
        />
      )}

      {view === 'run' && (
        <AgentRun steps={steps} running={running} error={error} onCancel={cancel} profile={profile} intelStatus={intelStatus} />
      )}

      {view === 'results' && result && (
        <Results
          data={result}
          profile={profile}
          onReplan={(p) => run(p)}
          onStartOver={startOver}
          onProgress={progressId ? () => navigate('progress') : null}
        />
      )}

      {view === 'results' && !result && (
        <div className="run"><div className="run-box center">
          <h1>No plan yet</h1>
          <p className="muted" style={{ margin: '12px 0 22px' }}>Complete your student profile or load a sample to view your dashboard.</p>
          <button className="btn btn-primary" onClick={() => navigate(student ? stageForStudent(student) : 'intake')}>
            {student ? 'Continue onboarding' : 'Start intake'}
          </button>
        </div></div>
      )}

      {view === 'progress' && progressId && (
        <Progress id={progressId} profile={profile} onBack={() => navigate(result ? 'results' : 'intake')} />
      )}

      {view === 'progress' && !progressId && (
        <div className="run"><div className="run-box center">
          <h1>No progress to track yet</h1>
          <p className="muted" style={{ margin: '12px 0 22px' }}>Add a GitHub or LinkedIn link during intake so the agent can follow your work.</p>
          <button className="btn btn-primary" onClick={() => navigate('intake')}>Go to intake</button>
        </div></div>
      )}

      {view === 'developer' && <DeveloperIntelligence onBack={() => navigate('landing')} />}

      {showAuth && (
        <AuthModal
          initialMode={authMode}
          onClose={() => {
            setShowAuth(false)
            if (view === 'login' || view === 'register') navigate('landing', true)
          }}
          onSuccess={(me, modeUsed) => handleAuthSuccess(me, modeUsed || authMode)}
        />
      )}

      {toast && <div className="toast"><Icon name="check" size={15} /> {toast}</div>}
    </>
  )
}

import React from 'react'
import { Icon, Badge } from '../components/ui.jsx'
import {
  getAssessmentDomains,
  startDomainAssessment,
  submitDomainAssessment,
  getDomainAssessmentHistory,
  runAiInterviewStep,
  analyzeTechnicalWork,
  getAiAssessmentHistory,
} from '../api.js'

export default function SkillAssessment({ initialTab = 'domains', onBack, onToast }) {
  const [tab, setTab] = React.useState(initialTab) // domains | agent
  const [domains, setDomains] = React.useState([])
  const [domainHistory, setDomainHistory] = React.useState([])
  const [aiHistory, setAiHistory] = React.useState([])
  const [loading, setLoading] = React.useState(true)
  const [err, setErr] = React.useState('')

  // Domain Test flow: select -> overview -> running -> results
  const [domainStage, setDomainStage] = React.useState('select')
  const [selectedDomain, setSelectedDomain] = React.useState(null)
  const [scope, setScope] = React.useState('balanced')
  const [feedbackMode, setFeedbackMode] = React.useState('exam')
  const [timed, setTimed] = React.useState(true)

  const [activeTest, setActiveTest] = React.useState(null)
  const [qIndex, setQIndex] = React.useState(0)
  const [answers, setAnswers] = React.useState({})
  const [elapsedSec, setElapsedSec] = React.useState(0)
  const [submittingTest, setSubmittingTest] = React.useState(false)
  const [testResult, setTestResult] = React.useState(null)

  // AI Agent flow: interview | analyze | history
  const [agentMode, setAgentMode] = React.useState('interview')
  const [interviewScopeType, setInterviewScopeType] = React.useState('domain') // skill | domain | role
  const [agentDomainId, setAgentDomainId] = React.useState('programming')
  const [agentSkillId, setAgentSkillId] = React.useState('')
  const [agentRoleFocus, setAgentRoleFocus] = React.useState('')
  const [agentExp, setAgentExp] = React.useState('Student / Entry-Level')
  const [interviewHistory, setInterviewHistory] = React.useState([])
  const [currentQuestion, setCurrentQuestion] = React.useState(null)
  const [currentDifficulty, setCurrentDifficulty] = React.useState('l2')
  const [estimatedTier, setEstimatedTier] = React.useState('l2')
  const [turnFeedback, setTurnFeedback] = React.useState('')
  const [answerInput, setAnswerInput] = React.useState('')
  const [agentBusy, setAgentBusy] = React.useState(false)
  const [activeReport, setActiveReport] = React.useState(null)

  // Analyze Work state
  const [workMode, setWorkMode] = React.useState('code') // code | profile | transcript
  const [workTargetRole, setWorkTargetRole] = React.useState('')
  const [workText, setWorkText] = React.useState('')

  React.useEffect(() => {
    if (initialTab) setTab(initialTab)
  }, [initialTab])

  const loadData = React.useCallback(async () => {
    setLoading(true)
    setErr('')
    try {
      const [domRes, dhRes, ahRes] = await Promise.all([
        getAssessmentDomains(),
        getDomainAssessmentHistory().catch(() => ({ attempts: [] })),
        getAiAssessmentHistory().catch(() => ({ reports: [] })),
      ])
      setDomains(domRes.domains || [])
      setDomainHistory(dhRes.attempts || [])
      setAiHistory(ahRes.reports || [])
    } catch (e) {
      setErr(e.message || 'Failed to load Skill Assessment data.')
    } finally {
      setLoading(false)
    }
  }, [])

  React.useEffect(() => {
    loadData()
  }, [loadData])

  // Timer for active timed domain test
  React.useEffect(() => {
    if (domainStage !== 'running') return
    const timer = setInterval(() => setElapsedSec((s) => s + 1), 1000)
    return () => clearInterval(timer)
  }, [domainStage])

  const openDomainOverview = (dom) => {
    setSelectedDomain(dom)
    setDomainStage('overview')
    setTestResult(null)
    setErr('')
  }

  const handleStartTest = async () => {
    if (!selectedDomain) return
    setErr('')
    try {
      const test = await startDomainAssessment(selectedDomain.id, {
        scope,
        feedback_mode: feedbackMode,
        timed,
      })
      setActiveTest(test)
      setQIndex(0)
      setAnswers({})
      setElapsedSec(0)
      setDomainStage('running')
    } catch (e) {
      setErr(e.message || 'Failed to start domain test.')
    }
  }

  const handleSubmitTest = async () => {
    if (!activeTest || submittingTest) return
    setSubmittingTest(true)
    setErr('')
    try {
      const res = await submitDomainAssessment(activeTest.domainId, {
        scope: activeTest.scope,
        feedback_mode: activeTest.feedbackMode,
        timed: activeTest.timed,
        duration_seconds: elapsedSec,
        question_ids: activeTest.questions.map((q) => q.id),
        answers,
      })
      setTestResult(res)
      setDomainStage('results')
      onToast?.(`Assessment scored: ${res.scorePct}% (${res.proficiencyEstimate})`)
      await loadData()
    } catch (e) {
      setErr(e.message || 'Failed to submit assessment.')
    } finally {
      setSubmittingTest(false)
    }
  }

  const handleStartInterview = async () => {
    setAgentBusy(true)
    setErr('')
    setActiveReport(null)
    setTurnFeedback('')
    setInterviewHistory([])
    try {
      const res = await runAiInterviewStep({
        skill_id: interviewScopeType === 'skill' ? agentSkillId || undefined : undefined,
        domain_id: interviewScopeType === 'domain' ? agentDomainId : undefined,
        role_focus: agentRoleFocus.trim() || undefined,
        experience_level: agentExp,
        history: [],
      })
      const q = res.nextQuestion || 'Explain a core technical concept in your chosen area.'
      const diff = res.nextDifficulty || 'l2'
      setCurrentQuestion(q)
      setCurrentDifficulty(diff)
      setEstimatedTier(res.estimatedTier || diff)
      setInterviewHistory([{ role: 'agent', text: q, difficulty: diff }])
    } catch (e) {
      setErr(e.message || 'Could not start AI interview.')
    } finally {
      setAgentBusy(false)
    }
  }

  const handleSendAnswer = async (forceFinalize = false) => {
    if ((!answerInput.trim() && !forceFinalize) || agentBusy) return
    const nextHistory = answerInput.trim()
      ? [...interviewHistory, { role: 'user', text: answerInput.trim(), difficulty: currentDifficulty }]
      : [...interviewHistory]
    setAnswerInput('')
    setAgentBusy(true)
    setErr('')
    try {
      const res = await runAiInterviewStep({
        skill_id: interviewScopeType === 'skill' ? agentSkillId || undefined : undefined,
        domain_id: interviewScopeType === 'domain' ? agentDomainId : undefined,
        role_focus: agentRoleFocus.trim() || undefined,
        experience_level: agentExp,
        force_finalize: forceFinalize,
        history: nextHistory,
      })
      if (res.turnFeedback) setTurnFeedback(res.turnFeedback)
      if (res.estimatedTier) setEstimatedTier(res.estimatedTier)
      if (res.status === 'final' && res.report) {
        setActiveReport({
          targetLabel: agentRoleFocus || agentSkillId || agentDomainId,
          placedTier: res.report.placedTier || res.estimatedTier || 'l2',
          industryLevel: res.report.industryLevel,
          sfiaLevel: res.report.sfiaLevel,
          readinessScore: res.report.readinessScore,
          confidencePct: res.report.confidencePct,
          report: res.report,
        })
        setCurrentQuestion(null)
        onToast?.('AI Adaptive Assessment report generated and saved.')
        await loadData()
      } else if (res.nextQuestion) {
        const diff = res.nextDifficulty || currentDifficulty
        setCurrentQuestion(res.nextQuestion)
        setCurrentDifficulty(diff)
        setInterviewHistory([...nextHistory, { role: 'agent', text: res.nextQuestion, difficulty: diff }])
      }
    } catch (e) {
      setErr(e.message || 'AI interview step failed.')
    } finally {
      setAgentBusy(false)
    }
  }

  const handleAnalyzeWork = async (e) => {
    e.preventDefault()
    if (workText.trim().length < 20) {
      setErr('Please provide at least 20 characters of code, explanation, or project work.')
      return
    }
    setAgentBusy(true)
    setErr('')
    try {
      const rep = await analyzeTechnicalWork({
        mode: workMode,
        text: workText.trim(),
        target_role: workTargetRole.trim() || undefined,
      })
      setActiveReport(rep)
      onToast?.('Work analysis complete and saved to Assessment History.')
      await loadData()
    } catch (e2) {
      setErr(e2.message || 'Failed to analyze submitted work.')
    } finally {
      setAgentBusy(false)
    }
  }

  const selectedAgentDomain = domains.find((d) => d.id === agentDomainId) || domains[0]

  if (loading && domains.length === 0) {
    return (
      <section className="page">
        <div className="card pad-24 row gap-12">
          <Icon name="clock" size={18} />
          <span>Loading Caliber Skill Assessment &amp; AI Adaptive Agent…</span>
        </div>
      </section>
    )
  }

  return (
    <section className="page">
      {/* Header + 2 Main Tabs */}
      <div className="card pad-24" style={{ marginBottom: 18 }}>
        <div className="row between wrap-flex gap-12">
          <div>
            <Badge tone="accent">Caliber Assessment Engine · 10 Domains</Badge>
            <h1 style={{ marginTop: 8, marginBottom: 4 }}>Skill Assessment</h1>
            <p className="muted" style={{ margin: 0 }}>
              Measure independent proficiency through standardized Domain Tests and AI Adaptive Assessment interviews saved directly to your SkillForge account.
            </p>
          </div>
          {onBack && (
            <button type="button" className="btn btn-ghost btn-sm" onClick={onBack}>
              <Icon name="arrowLeft" size={14} /> Back
            </button>
          )}
        </div>

        <div className="row gap-8 wrap-flex" style={{ marginTop: 16 }}>
          <button
            type="button"
            className={`btn btn-sm ${tab === 'domains' ? 'btn-primary' : 'btn-ghost'}`}
            onClick={() => setTab('domains')}
          >
            <Icon name="shield" size={14} /> Domain Tests
          </button>
          <button
            type="button"
            className={`btn btn-sm ${tab === 'agent' ? 'btn-primary' : 'btn-ghost'}`}
            onClick={() => setTab('agent')}
          >
            <Icon name="brain" size={14} /> AI Assessment Agent
          </button>
        </div>
      </div>

      {err && (
        <div className="card pad-16" style={{ marginBottom: 16, borderColor: 'var(--danger, #ef4444)' }}>
          <div className="row gap-8" style={{ color: 'var(--danger, #ef4444)' }}>
            <Icon name="alert" size={16} />
            <span>{err}</span>
          </div>
        </div>
      )}

      {/* TAB 1: DOMAIN TESTS */}
      {tab === 'domains' && (
        <>
          {domainStage === 'select' && (
            <>
              <div
                style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))',
                  gap: 14,
                  marginBottom: 20,
                }}
              >
                {domains.map((dom) => (
                  <div key={dom.id} className="card pad-16" style={{ display: 'grid', gap: 8 }}>
                    <div className="row between gap-8">
                      <strong>{dom.name}</strong>
                      <Badge tone={dom.lastScorePct !== null ? 'success' : 'neutral'}>
                        {dom.lastScorePct !== null ? `Last: ${dom.lastScorePct}%` : 'Not Attempted'}
                      </Badge>
                    </div>
                    <p className="tiny muted" style={{ margin: 0 }}>{dom.description}</p>
                    <div className="tiny">
                      <span>{dom.skillCount} skills</span> · <span>{dom.questionCount} questions</span>
                      {dom.previousStatus !== 'Not Attempted' && ` · ${dom.previousStatus}`}
                    </div>
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={() => openDomainOverview(dom)}
                    >
                      <Icon name="play" size={14} /> Start Domain Test
                    </button>
                  </div>
                ))}
              </div>

              {domainHistory.length > 0 && (
                <div className="card pad-24">
                  <h3 style={{ marginTop: 0 }}>Previous Domain Test Results</h3>
                  <div style={{ display: 'grid', gap: 10 }}>
                    {domainHistory.map((att) => (
                      <div key={att.id} className="card pad-16 row between wrap-flex gap-12">
                        <div>
                          <strong>{att.domainName}</strong>{' '}
                          <Badge tone="accent">{att.scorePct}%</Badge>{' '}
                          <Badge tone="neutral">{att.proficiencyEstimate}</Badge>
                          <div className="tiny muted" style={{ marginTop: 4 }}>
                            Scope: {att.scope} · {att.correctCount}/{att.totalQuestions} correct ·{' '}
                            {att.createdAt ? new Date(att.createdAt).toLocaleString() : ''}
                          </div>
                        </div>
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          onClick={() => {
                            setTestResult(att)
                            setDomainStage('results')
                          }}
                        >
                          Review Answers
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}

          {domainStage === 'overview' && selectedDomain && (
            <div className="card pad-24">
              <div className="row between wrap-flex gap-8" style={{ marginBottom: 12 }}>
                <div>
                  <Badge tone="accent">{selectedDomain.standardFramework}</Badge>
                  <h2 style={{ margin: '6px 0 4px' }}>{selectedDomain.name} — Domain Assessment</h2>
                  <p className="muted" style={{ margin: 0 }}>{selectedDomain.description}</p>
                </div>
                <button type="button" className="btn btn-ghost btn-sm" onClick={() => setDomainStage('select')}>
                  <Icon name="arrowLeft" size={14} /> All Domains
                </button>
              </div>

              <div style={{ marginBottom: 16 }}>
                <div className="tiny muted" style={{ marginBottom: 6 }}>
                  Skills covered in this assessment ({selectedDomain.skillCount}):
                </div>
                <div className="row gap-6 wrap-flex">
                  {(selectedDomain.skills || []).map((s) => (
                    <Badge key={s.id} tone="neutral">{s.name}</Badge>
                  ))}
                </div>
              </div>

              <div className="grid-3" style={{ gap: 12, marginBottom: 16 }}>
                <div className="field">
                  <label className="tiny muted">Assessment Scope</label>
                  <select className="input" value={scope} onChange={(e) => setScope(e.target.value)}>
                    <option value="balanced">Balanced (Beginner + Intermediate + Advanced)</option>
                    <option value="full">Full Bank ({selectedDomain.questionCount} questions)</option>
                    <option value="beginner">Beginner Only</option>
                    <option value="intermediate">Intermediate Only</option>
                    <option value="advanced">Advanced Only</option>
                  </select>
                </div>
                <div className="field">
                  <label className="tiny muted">Feedback Mode</label>
                  <select className="input" value={feedbackMode} onChange={(e) => setFeedbackMode(e.target.value)}>
                    <option value="exam">Exam Mode (results &amp; explanations after submission)</option>
                    <option value="instant">Instant Feedback (explain each answer immediately)</option>
                  </select>
                </div>
                <div className="field">
                  <label className="tiny muted">Time Settings</label>
                  <select className="input" value={timed ? 'timed' : 'untimed'} onChange={(e) => setTimed(e.target.value === 'timed')}>
                    <option value="timed">Timed Assessment</option>
                    <option value="untimed">Untimed Assessment</option>
                  </select>
                </div>
              </div>

              <button type="button" className="btn btn-primary" onClick={handleStartTest}>
                <Icon name="play" size={15} /> Start Test
              </button>
            </div>
          )}

          {domainStage === 'running' && activeTest && activeTest.questions[qIndex] && (
            <div className="card pad-24">
              {(() => {
                const q = activeTest.questions[qIndex]
                const chosen = answers[q.id]
                return (
                  <>
                    <div className="row between wrap-flex gap-8" style={{ marginBottom: 12 }}>
                      <div className="row gap-8 wrap-flex">
                        <Badge tone="accent">Question {qIndex + 1} of {activeTest.totalQuestions}</Badge>
                        <Badge tone="neutral">{q.skillName}</Badge>
                        <Badge tone="neutral">{q.level.toUpperCase()}</Badge>
                      </div>
                      {activeTest.timed && (
                        <div className="tiny">
                          <Icon name="clock" size={14} /> {Math.floor(elapsedSec / 60)}m {elapsedSec % 60}s / {activeTest.targetMinutes}m
                        </div>
                      )}
                    </div>

                    <div style={{ height: 6, borderRadius: 4, background: 'rgba(148,163,184,0.2)', marginBottom: 16 }}>
                      <div
                        style={{
                          height: '100%',
                          borderRadius: 4,
                          width: `${Math.round(((qIndex + 1) / activeTest.totalQuestions) * 100)}%`,
                          background: 'var(--accent, #6366f1)',
                        }}
                      />
                    </div>

                    <h3 style={{ marginTop: 0 }}>{q.prompt}</h3>
                    {q.snippet && (
                      <pre style={{ padding: 12, borderRadius: 8, background: 'rgba(0,0,0,0.35)', fontSize: 12.5, overflowX: 'auto' }}>
                        {q.snippet}
                      </pre>
                    )}

                    <div style={{ display: 'grid', gap: 8, margin: '14px 0' }}>
                      {q.options.map((opt, idx) => (
                        <button
                          key={idx}
                          type="button"
                          className={`btn ${chosen === idx ? 'btn-primary' : 'btn-ghost'}`}
                          style={{ justifyContent: 'flex-start', textAlign: 'left', height: 'auto', padding: '10px 14px' }}
                          onClick={() => setAnswers((prev) => ({ ...prev, [q.id]: idx }))}
                        >
                          {String.fromCharCode(65 + idx)}. {opt}
                        </button>
                      ))}
                    </div>

                    {activeTest.feedbackMode === 'instant' && chosen !== undefined && q.explanation && (
                      <div className="card pad-16" style={{ marginBottom: 14, background: 'rgba(99,102,241,0.08)' }}>
                        <strong>{chosen === q.correctIndex ? '✓ Correct' : `✗ Correct option: ${String.fromCharCode(65 + q.correctIndex)}`}</strong>
                        <div className="tiny" style={{ marginTop: 4 }}>{q.explanation}</div>
                      </div>
                    )}

                    <div className="row between wrap-flex gap-8">
                      <div className="row gap-8">
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          disabled={qIndex === 0}
                          onClick={() => setQIndex((i) => Math.max(0, i - 1))}
                        >
                          ← Previous
                        </button>
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          disabled={qIndex >= activeTest.totalQuestions - 1}
                          onClick={() => setQIndex((i) => Math.min(activeTest.totalQuestions - 1, i + 1))}
                        >
                          Next →
                        </button>
                      </div>
                      <button
                        type="button"
                        className="btn btn-primary"
                        disabled={submittingTest}
                        onClick={handleSubmitTest}
                      >
                        {submittingTest ? 'Submitting…' : `Submit Assessment (${Object.keys(answers).length}/${activeTest.totalQuestions} answered)`}
                      </button>
                    </div>
                  </>
                )
              })()}
            </div>
          )}

          {domainStage === 'results' && testResult && (
            <div className="card pad-24">
              <div className="row between wrap-flex gap-12" style={{ marginBottom: 16 }}>
                <div>
                  <Badge tone="success">{testResult.proficiencyEstimate} · {testResult.sfiaLevel}</Badge>
                  <h2 style={{ margin: '6px 0 2px' }}>{testResult.domainName} — Results</h2>
                  <div className="tiny muted">
                    {testResult.correctCount} correct · {testResult.incorrectCount} incorrect · {testResult.totalQuestions} total · {testResult.durationSeconds}s
                  </div>
                </div>
                <div className="row gap-8">
                  <Badge tone="accent" style={{ fontSize: 18 }}>{testResult.scorePct}%</Badge>
                  <button type="button" className="btn btn-ghost btn-sm" onClick={() => setDomainStage('select')}>
                    Back to Domains
                  </button>
                </div>
              </div>

              <div className="grid-2" style={{ gap: 14, marginBottom: 16 }}>
                <div className="card pad-16">
                  <h4 style={{ marginTop: 0 }}>Performance by Difficulty</h4>
                  {Object.entries(testResult.difficultyBreakdown || {}).map(([lvl, info]) => (
                    <div key={lvl} className="row between tiny" style={{ marginBottom: 4 }}>
                      <strong style={{ textTransform: 'capitalize' }}>{lvl}</strong>
                      <span>{info.correct}/{info.total} ({info.pct}%)</span>
                    </div>
                  ))}
                  <div className="tiny" style={{ marginTop: 10 }}>
                    <strong>Strengths:</strong> {(testResult.strengths || []).join(', ') || 'None yet'}
                  </div>
                  <div className="tiny" style={{ marginTop: 4 }}>
                    <strong>Weak areas:</strong> {(testResult.weakAreas || []).join(', ') || 'None'}
                  </div>
                </div>

                <div className="card pad-16">
                  <h4 style={{ marginTop: 0 }}>Performance by Skill</h4>
                  <div style={{ display: 'grid', gap: 6 }}>
                    {(testResult.skillBreakdown || []).map((sb) => (
                      <div key={sb.skillId} className="row between tiny">
                        <span>{sb.skillName}</span>
                        <span>{sb.correct}/{sb.total} ({sb.pct}%) · <strong>{sb.placedLabel}</strong></span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              <h4>Detailed Answer Review</h4>
              <div style={{ display: 'grid', gap: 10 }}>
                {(testResult.answerReview || []).map((ar, idx) => (
                  <div
                    key={idx}
                    className="card pad-16 tiny"
                    style={{ borderColor: ar.isCorrect ? 'rgba(16,185,129,0.4)' : 'rgba(239,68,68,0.4)' }}
                  >
                    <div>
                      <strong>{ar.isCorrect ? '✓' : '✗'} Q{idx + 1} ({ar.skillName} · {ar.level}):</strong> {ar.prompt}
                    </div>
                    <div style={{ marginTop: 4 }}>
                      <strong>Your answer:</strong>{' '}
                      {ar.selectedIndex !== null && ar.selectedIndex !== undefined
                        ? ar.options[ar.selectedIndex]
                        : 'Unanswered'}
                    </div>
                    {!ar.isCorrect && (
                      <div style={{ marginTop: 2, color: '#10b981' }}>
                        <strong>Correct answer:</strong> {ar.options[ar.correctIndex]}
                      </div>
                    )}
                    <div className="muted" style={{ marginTop: 4 }}>{ar.explanation}</div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}

      {/* TAB 2: AI ASSESSMENT AGENT */}
      {tab === 'agent' && (
        <>
          <div className="card pad-16 row gap-8 wrap-flex" style={{ marginBottom: 16 }}>
            <button
              type="button"
              className={`btn btn-sm ${agentMode === 'interview' ? 'btn-primary' : 'btn-ghost'}`}
              onClick={() => setAgentMode('interview')}
            >
              Adaptive Interview
            </button>
            <button
              type="button"
              className={`btn btn-sm ${agentMode === 'analyze' ? 'btn-primary' : 'btn-ghost'}`}
              onClick={() => setAgentMode('analyze')}
            >
              Analyze Work
            </button>
            <button
              type="button"
              className={`btn btn-sm ${agentMode === 'history' ? 'btn-primary' : 'btn-ghost'}`}
              onClick={() => setAgentMode('history')}
            >
              Assessment History ({aiHistory.length})
            </button>
          </div>

          {agentMode === 'interview' && (
            <div className="card pad-24" style={{ marginBottom: 18 }}>
              <h3 style={{ marginTop: 0 }}>AI Adaptive Technical Interview (L1–L4 Calibration)</h3>
              <div className="grid-3" style={{ gap: 12, marginBottom: 14 }}>
                <div className="field">
                  <label className="tiny muted">Assessment Type</label>
                  <select className="input" value={interviewScopeType} onChange={(e) => setInterviewScopeType(e.target.value)}>
                    <option value="domain">Complete Domain Assessment</option>
                    <option value="skill">Individual Skill Assessment</option>
                    <option value="role">Custom Target Role Assessment</option>
                  </select>
                </div>

                {interviewScopeType !== 'role' && (
                  <div className="field">
                    <label className="tiny muted">Domain</label>
                    <select className="input" value={agentDomainId} onChange={(e) => { setAgentDomainId(e.target.value); setAgentSkillId('') }}>
                      {domains.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                    </select>
                  </div>
                )}

                {interviewScopeType === 'skill' && selectedAgentDomain && (
                  <div className="field">
                    <label className="tiny muted">Skill</label>
                    <select className="input" value={agentSkillId} onChange={(e) => setAgentSkillId(e.target.value)}>
                      <option value="">-- Select skill --</option>
                      {(selectedAgentDomain.skills || []).map((s) => (
                        <option key={s.id} value={s.id}>{s.name}</option>
                      ))}
                    </select>
                  </div>
                )}

                <div className="field">
                  <label className="tiny muted">Target Role (Optional)</label>
                  <input className="input" placeholder="e.g., Full Stack Engineer" value={agentRoleFocus} onChange={(e) => setAgentRoleFocus(e.target.value)} />
                </div>

                <div className="field">
                  <label className="tiny muted">Experience Level</label>
                  <select className="input" value={agentExp} onChange={(e) => setAgentExp(e.target.value)}>
                    <option value="Student / Entry-Level">Student / Entry-Level</option>
                    <option value="Internship Candidate">Internship Candidate</option>
                    <option value="1-3 Years Industry">1-3 Years Industry</option>
                  </select>
                </div>
              </div>

              <button type="button" className="btn btn-primary btn-sm" disabled={agentBusy} onClick={handleStartInterview}>
                <Icon name="brain" size={14} /> {agentBusy ? 'Connecting…' : 'Start Adaptive Interview'}
              </button>

              {currentQuestion && (
                <div className="card pad-16" style={{ marginTop: 16 }}>
                  <div className="row between wrap-flex gap-8" style={{ marginBottom: 8 }}>
                    <Badge tone="accent">Question Calibration: {currentDifficulty.toUpperCase()}</Badge>
                    <Badge tone="neutral">Running Proficiency Estimate: {estimatedTier.toUpperCase()}</Badge>
                  </div>
                  {turnFeedback && (
                    <div className="tiny muted" style={{ marginBottom: 8 }}>
                      <strong>Previous Answer Feedback:</strong> {turnFeedback}
                    </div>
                  )}
                  <p style={{ fontWeight: 600 }}>{currentQuestion}</p>
                  <textarea
                    className="input"
                    rows={4}
                    placeholder="Write your technical reasoning, trade-offs, or code fix…"
                    value={answerInput}
                    onChange={(e) => setAnswerInput(e.target.value)}
                  />
                  <div className="row gap-8 wrap-flex" style={{ marginTop: 10 }}>
                    <button type="button" className="btn btn-primary btn-sm" disabled={agentBusy || !answerInput.trim()} onClick={() => handleSendAnswer(false)}>
                      {agentBusy ? 'Evaluating…' : 'Submit Answer'}
                    </button>
                    {interviewHistory.filter((t) => t.role === 'user').length >= 1 && (
                      <button type="button" className="btn btn-ghost btn-sm" disabled={agentBusy} onClick={() => handleSendAnswer(true)}>
                        Finish &amp; Generate Report
                      </button>
                    )}
                  </div>
                </div>
              )}
            </div>
          )}

          {agentMode === 'analyze' && (
            <form className="card pad-24" style={{ marginBottom: 18 }} onSubmit={handleAnalyzeWork}>
              <h3 style={{ marginTop: 0 }}>Analyze Technical Work</h3>
              <div className="grid-2" style={{ gap: 12, marginBottom: 12 }}>
                <div className="field">
                  <label className="tiny muted">Submission Type</label>
                  <select className="input" value={workMode} onChange={(e) => setWorkMode(e.target.value)}>
                    <option value="code">Code Snippet / Architecture</option>
                    <option value="profile">Project Description / Technical Explanation</option>
                    <option value="transcript">Technical Transcript</option>
                  </select>
                </div>
                <div className="field">
                  <label className="tiny muted">Target Role (Optional)</label>
                  <input className="input" placeholder="e.g., Backend Engineer" value={workTargetRole} onChange={(e) => setWorkTargetRole(e.target.value)} />
                </div>
              </div>
              <textarea
                className="input"
                rows={6}
                placeholder="Paste your code snippet, technical explanation, or project implementation details (20+ chars)…"
                value={workText}
                onChange={(e) => setWorkText(e.target.value)}
              />
              <button type="submit" className="btn btn-primary btn-sm" style={{ marginTop: 12 }} disabled={agentBusy}>
                {agentBusy ? 'Analyzing…' : 'Evaluate Work'}
              </button>
            </form>
          )}

          {agentMode === 'history' && (
            <div className="card pad-24" style={{ marginBottom: 18 }}>
              <h3 style={{ marginTop: 0 }}>Saved AI Assessment History</h3>
              {aiHistory.length === 0 ? (
                <p className="muted">No AI assessments recorded yet.</p>
              ) : (
                <div style={{ display: 'grid', gap: 10 }}>
                  {aiHistory.map((item) => (
                    <div key={item.id} className="card pad-16 row between wrap-flex gap-12">
                      <div>
                        <strong>{item.targetLabel}</strong>{' '}
                        <Badge tone="accent">{item.placedTier?.toUpperCase()}</Badge>{' '}
                        <Badge tone="neutral">Readiness: {item.readinessScore}% · Confidence: {item.confidencePct}%</Badge>
                        <div className="tiny muted" style={{ marginTop: 4 }}>
                          {item.targetRole || item.mode} · {item.createdAt ? new Date(item.createdAt).toLocaleString() : ''}
                        </div>
                      </div>
                      <button type="button" className="btn btn-ghost btn-sm" onClick={() => setActiveReport(item)}>
                        Open Report
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {activeReport && activeReport.report && (
            <div className="card pad-24">
              <div className="row between wrap-flex gap-12" style={{ marginBottom: 12 }}>
                <div>
                  <Badge tone="success">{activeReport.industryLevel || activeReport.placedTier?.toUpperCase()} · {activeReport.sfiaLevel}</Badge>
                  <h2 style={{ margin: '6px 0 2px' }}>AI Assessment Final Report — {activeReport.targetLabel}</h2>
                </div>
                <Badge tone="accent">
                  Readiness: {activeReport.readinessScore}% · Confidence: {activeReport.confidencePct}%
                </Badge>
              </div>
              <p>{activeReport.report.executiveSummary}</p>
              <div className="grid-2" style={{ gap: 12, marginTop: 12 }}>
                <div className="card pad-16 tiny">
                  <div><strong>Target Role Fit:</strong> {activeReport.report.targetRoleFit}</div>
                  <div style={{ marginTop: 6 }}><strong>Strengths:</strong> {(activeReport.report.strengths || []).join('; ')}</div>
                  <div style={{ marginTop: 6 }}><strong>Priority Skill Gaps:</strong> {(activeReport.report.priorityGaps || []).join('; ')}</div>
                </div>
                <div className="card pad-16 tiny">
                  <div><strong>Market Comparison:</strong> {activeReport.report.marketComparison}</div>
                  <div style={{ marginTop: 6 }}><strong>Recommended Next Action:</strong> {activeReport.report.recommendedNextAction}</div>
                  <div className="muted" style={{ marginTop: 8 }}>{activeReport.report.disclaimer}</div>
                </div>
              </div>
              {Array.isArray(activeReport.report.detectedSkills) && activeReport.report.detectedSkills.length > 0 && (
                <div style={{ marginTop: 14 }}>
                  <h4>Skill-by-Skill Proficiency Breakdown</h4>
                  <div style={{ display: 'grid', gap: 6 }}>
                    {activeReport.report.detectedSkills.map((ds, i) => (
                      <div key={i} className="card pad-12 tiny">
                        <strong>{ds.name} ({String(ds.tier || '').toUpperCase()}):</strong> {ds.evidence}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </>
      )}
    </section>
  )
}

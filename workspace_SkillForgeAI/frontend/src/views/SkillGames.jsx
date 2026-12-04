import React from 'react'
import { Icon, Badge } from '../components/ui.jsx'
import {
  getSkillGamesCatalog,
  getSkillGamesRecommendations,
  getSkillGamesMastery,
  saveGameMissionCode,
  submitGameMission,
  submitGameDrill,
  migrateLocalNightgridProgress,
} from '../api.js'
import { evalNightgridChecks, playNightgridFx } from '../utils/nightgridEngine.js'
import '../styles/nightgrid.css'

const DIFFICULTIES = ['Beginner', 'Intermediate', 'Advanced']

const CHALLENGE_LABELS = {
  'coding-arena': 'Live Coding Arena',
  'code-debug': 'Code & Debugging Challenge',
  'architecture-decision': 'Architecture & System Design',
  'data-query': 'Data & Query Analysis',
  'ml-pipeline': 'ML Pipeline & Modeling',
  'cli-command': 'Cloud & CLI Operations',
  'security-analysis': 'Security & Threat Analysis',
  'product-strategy': 'Product Strategy Scenario',
  'ux-audit': 'UI/UX & Accessibility Audit',
  'scenario-simulation': 'Professional Scenario',
}

export default function SkillGames({ onBack, onToast }) {
  const [catalog, setCatalog] = React.useState(null)
  const [recs, setRecs] = React.useState(null)
  const [mastery, setMastery] = React.useState(null)
  const [loading, setLoading] = React.useState(true)
  const [err, setErr] = React.useState('')

  // Filters
  const [search, setSearch] = React.useState('')
  const [domainFilter, setDomainFilter] = React.useState('all')
  const [diffFilter, setDiffFilter] = React.useState('all')
  const [statusFilter, setStatusFilter] = React.useState('all')

  // Active Game Arena state
  const [activeSkillId, setActiveSkillId] = React.useState(null)
  const [activeDiff, setActiveDiff] = React.useState('Beginner')
  const [soundOn, setSoundOn] = React.useState(true)
  const [busy, setBusy] = React.useState(false)

  // Coding mission state
  const [codeDraft, setCodeDraft] = React.useState('')
  const [showHint, setShowHint] = React.useState(false)
  const [showSolution, setShowSolution] = React.useState(false)
  const [missionResult, setMissionResult] = React.useState(null)

  // Drill state
  const [selectedOption, setSelectedOption] = React.useState(null)
  const [drillResult, setDrillResult] = React.useState(null)

  const loadAll = React.useCallback(async () => {
    setLoading(true)
    setErr('')
    try {
      // One-time migration of Nightgrid standalone localStorage if present
      try {
        const raw = window.localStorage.getItem('nightgrid_standalone_v1')
        if (raw && !window.localStorage.getItem('nightgrid_migrated_v1')) {
          const parsed = JSON.parse(raw)
          if (Array.isArray(parsed?.completed) && parsed.completed.length > 0) {
            await migrateLocalNightgridProgress({
              completedMissionIds: parsed.completed,
              savedCode: parsed.code || {},
            })
            window.localStorage.setItem('nightgrid_migrated_v1', '1')
          }
        }
      } catch {
        /* ignore localStorage parse errors */
      }

      const [catRes, recRes, masRes] = await Promise.all([
        getSkillGamesCatalog(),
        getSkillGamesRecommendations().catch(() => null),
        getSkillGamesMastery().catch(() => null),
      ])
      setCatalog(catRes)
      setRecs(recRes)
      setMastery(masRes)
    } catch (e) {
      setErr(e.message || 'Failed to load Skill Games catalog.')
    } finally {
      setLoading(false)
    }
  }, [])

  React.useEffect(() => {
    loadAll()
  }, [loadAll])

  const allSkills = React.useMemo(() => {
    if (!catalog?.domains) return []
    return catalog.domains.flatMap((d) => d.skills || [])
  }, [catalog])

  const activeSkill = React.useMemo(
    () => allSkills.find((s) => s.id === activeSkillId) || null,
    [allSkills, activeSkillId]
  )

  const openSkillGame = (skill, preferredDiff = null) => {
    const unlocked = skill.progress?.unlocked_difficulties || ['Beginner']
    const nextDiff =
      preferredDiff && unlocked.includes(preferredDiff)
        ? preferredDiff
        : skill.progress?.current_unlocked_level || 'Beginner'
    setActiveSkillId(skill.id)
    setActiveDiff(nextDiff)
    setShowHint(false)
    setShowSolution(false)
    setMissionResult(null)
    setSelectedOption(null)
    setDrillResult(null)
    if (skill.hasCodingCampaign) {
      const m = (skill.codingMissions || []).find((x) => x.difficulty === nextDiff)
      setCodeDraft(m?.saved_code || m?.starterCode || '')
    }
    playNightgridFx('click', soundOn)
  }

  const switchStage = (diff) => {
    if (!activeSkill) return
    const unlocked = activeSkill.progress?.unlocked_difficulties || ['Beginner']
    if (!unlocked.includes(diff)) {
      onToast?.(
        diff === 'Intermediate'
          ? 'Complete Beginner first to unlock Intermediate.'
          : 'Complete Intermediate first to unlock Advanced.'
      )
      return
    }
    setActiveDiff(diff)
    setShowHint(false)
    setShowSolution(false)
    setMissionResult(null)
    setSelectedOption(null)
    setDrillResult(null)
    if (activeSkill.hasCodingCampaign) {
      const m = (activeSkill.codingMissions || []).find((x) => x.difficulty === diff)
      setCodeDraft(m?.saved_code || m?.starterCode || '')
    }
  }

  const activeMission = React.useMemo(() => {
    if (!activeSkill?.hasCodingCampaign) return null
    return (activeSkill.codingMissions || []).find((m) => m.difficulty === activeDiff) || null
  }, [activeSkill, activeDiff])

  const activeDrill = React.useMemo(() => {
    if (!activeSkill) return null
    return (activeSkill.drills || []).find((d) => d.difficulty === activeDiff) || null
  }, [activeSkill, activeDiff])

  const liveChecks = React.useMemo(() => {
    if (!activeMission) return []
    return evalNightgridChecks(codeDraft, activeMission.checks || [])
  }, [activeMission, codeDraft])

  const handleRunMission = async () => {
    if (!activeMission) return
    setBusy(true)
    try {
      const res = await submitGameMission(activeMission.id, codeDraft, showHint)
      setMissionResult(res)
      if (res.passed) {
        playNightgridFx('pass', soundOn)
        onToast?.(
          res.xp_awarded_now > 0
            ? `Mission cleared! +${res.xp_awarded_now} XP`
            : 'Mission verified (replay — no duplicate XP).'
        )
        await loadAll()
      } else {
        playNightgridFx('fail', soundOn)
      }
    } catch (e) {
      onToast?.(e.message || 'Verification failed')
    } finally {
      setBusy(false)
    }
  }

  const handleSaveCode = async () => {
    if (!activeMission) return
    try {
      await saveGameMissionCode(activeMission.id, codeDraft, false)
      onToast?.('Code progress saved to your account.')
    } catch (e) {
      onToast?.(e.message || 'Could not save code')
    }
  }

  const handleSubmitDrill = async () => {
    if (!activeSkill || selectedOption === null) return
    setBusy(true)
    try {
      const res = await submitGameDrill(activeSkill.id, activeDiff, selectedOption, showHint)
      setDrillResult(res)
      if (res.passed) {
        playNightgridFx('pass', soundOn)
        onToast?.(
          res.xp_awarded_now > 0
            ? `${activeDiff} cleared! +${res.xp_awarded_now} XP`
            : `${activeDiff} verified (replay — no duplicate XP).`
        )
        await loadAll()
      } else {
        playNightgridFx('fail', soundOn)
      }
    } catch (e) {
      onToast?.(e.message || 'Failed to submit challenge')
    } finally {
      setBusy(false)
    }
  }

  const filteredSkills = React.useMemo(() => {
    const q = search.trim().toLowerCase()
    return allSkills.filter((sk) => {
      if (domainFilter !== 'all' && sk.domainId !== domainFilter) return false
      if (diffFilter !== 'all') {
        const unlocked = sk.progress?.unlocked_difficulties || ['Beginner']
        if (!unlocked.includes(diffFilter)) return false
      }
      if (statusFilter === 'completed' && !sk.progress?.fully_completed) return false
      if (
        statusFilter === 'in_progress' &&
        ((sk.progress?.completed_difficulties?.length || 0) === 0 || sk.progress?.fully_completed)
      ) {
        return false
      }
      if (statusFilter === 'unstarted' && (sk.progress?.completed_difficulties?.length || 0) > 0) {
        return false
      }
      if (q) {
        const hay = `${sk.skillName} ${sk.gameTitle} ${sk.domainName} ${sk.mechanic}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })
  }, [allSkills, domainFilter, diffFilter, statusFilter, search])

  if (loading && !catalog) {
    return (
      <section className="page">
        <div className="card pad-24 row gap-12">
          <Icon name="clock" size={18} />
          <span>Loading Nightgrid Skill Games (10 domains · 68 skills)…</span>
        </div>
      </section>
    )
  }

  const stats = catalog?.stats || {}

  return (
    <section className="page">
      {/* Header & Overall Stats */}
      <div className="card pad-24" style={{ marginBottom: 18 }}>
        <div className="row between wrap-flex gap-12">
          <div>
            <Badge tone="accent">Nightgrid Mastery Engine · 10 Domains · 68 Skills</Badge>
            <h1 style={{ marginTop: 8, marginBottom: 4 }}>Skill Games &amp; Developer Mastery</h1>
            <p className="muted" style={{ margin: 0 }}>
              Master all 68 industry skills across Beginner, Intermediate, and Advanced stages. Verified Intermediate &amp; Advanced completions feed directly into your SkillForge readiness evidence.
            </p>
          </div>
          <div className="row gap-8">
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => setSoundOn((s) => !s)}
            >
              {soundOn ? 'Sound FX: On' : 'Sound FX: Off'}
            </button>
            {onBack && (
              <button type="button" className="btn btn-ghost btn-sm" onClick={onBack}>
                <Icon name="arrowLeft" size={14} /> Back
              </button>
            )}
          </div>
        </div>

        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(145px, 1fr))',
            gap: 12,
            marginTop: 18,
          }}
        >
          <div className="card pad-16">
            <div className="tiny muted">Total Skills / Games</div>
            <div style={{ fontSize: 22, fontWeight: 700 }}>{stats.total_skills ?? 68}</div>
          </div>
          <div className="card pad-16">
            <div className="tiny muted">Completed Games</div>
            <div style={{ fontSize: 22, fontWeight: 700 }}>{stats.completed_games ?? 0} / 68</div>
          </div>
          <div className="card pad-16">
            <div className="tiny muted">Total XP · Level</div>
            <div style={{ fontSize: 22, fontWeight: 700 }}>
              {stats.total_xp ?? 0} XP <span className="tiny muted">Lv.{stats.level ?? 1}</span>
            </div>
          </div>
          <div className="card pad-16">
            <div className="tiny muted">Learning Streak</div>
            <div style={{ fontSize: 22, fontWeight: 700 }}>{stats.streak_days ?? 0} day(s)</div>
          </div>
          <div className="card pad-16">
            <div className="tiny muted">Overall Mastery</div>
            <div style={{ fontSize: 22, fontWeight: 700 }}>{stats.overall_mastery_pct ?? 0}%</div>
          </div>
        </div>

        <div className="grid-3" style={{ gap: 12, marginTop: 14 }}>
          {[
            ['Level 1 · Beginner', stats.beginner_progress],
            ['Level 2 · Intermediate', stats.intermediate_progress],
            ['Level 3 · Advanced', stats.advanced_progress],
          ].map(([label, prog]) => (
            <div key={label} className="card pad-12">
              <div className="row between tiny">
                <strong>{label}</strong>
                <span>{prog?.completed ?? 0} / {prog?.total ?? 68}</span>
              </div>
              <div style={{ height: 6, borderRadius: 4, background: 'rgba(148,163,184,0.2)', marginTop: 6 }}>
                <div
                  style={{
                    height: '100%',
                    borderRadius: 4,
                    width: `${Math.round(((prog?.completed ?? 0) / (prog?.total || 68)) * 100)}%`,
                    background: 'var(--accent, #6366f1)',
                  }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      {err && (
        <div className="card pad-16" style={{ marginBottom: 16, borderColor: 'var(--danger, #ef4444)' }}>
          <span>{err}</span>
        </div>
      )}

      {/* Active Nightgrid Mission Arena */}
      {activeSkill && (
        <div className="ng-arena" style={{ marginBottom: 20 }}>
          <div className="ng-arena-header">
            <div>
              <div className="row gap-8 wrap-flex">
                <span className="ng-badge-cyan">{activeSkill.domainName}</span>
                <span className="ng-badge-amber">
                  {activeSkill.hasCodingCampaign
                    ? '21-Mission Coding Campaign'
                    : CHALLENGE_LABELS[activeSkill.challengeType] || 'Interactive Challenge'}
                </span>
                <span className="ng-badge-cyan">{activeSkill.industryStandards}</span>
              </div>
              <h2 style={{ margin: '8px 0 2px', color: '#f8fafc' }}>
                {activeSkill.skillName} — {activeSkill.gameTitle}
              </h2>
              <p style={{ margin: 0, fontSize: 13, color: '#94a3b8' }}>{activeSkill.mechanic}</p>
            </div>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              onClick={() => setActiveSkillId(null)}
            >
              <Icon name="close" size={14} /> Close Arena
            </button>
          </div>

          {/* 3-Stage Progression Selector */}
          <div className="ng-stage-tabs">
            {DIFFICULTIES.map((diff, idx) => {
              const unlocked = (activeSkill.progress?.unlocked_difficulties || ['Beginner']).includes(diff)
              const done = (activeSkill.progress?.completed_difficulties || []).includes(diff)
              return (
                <button
                  key={diff}
                  type="button"
                  className={`ng-stage-btn ${activeDiff === diff ? 'active' : ''} ${!unlocked ? 'locked' : ''}`}
                  onClick={() => switchStage(diff)}
                  title={!unlocked ? `Complete ${DIFFICULTIES[idx - 1]} to unlock` : ''}
                >
                  {done ? '✓ ' : !unlocked ? '🔒 ' : ''}Level {idx + 1}: {diff}
                </button>
              )
            })}
          </div>

          {/* Coding Mission Arena (21 original Nightgrid missions) */}
          {activeSkill.hasCodingCampaign && activeMission ? (
            <div>
              <div style={{ marginBottom: 14 }}>
                <div className="row between wrap-flex gap-8">
                  <h3 style={{ margin: 0, color: '#22d3ee' }}>{activeMission.title}</h3>
                  <span className="ng-badge-amber">+{activeMission.xpReward} XP</span>
                </div>
                <p style={{ fontSize: 13.5, color: '#cbd5e1', marginTop: 6 }}>{activeMission.briefing}</p>
                <div style={{ fontSize: 12, color: '#94a3b8' }}>
                  Standard: {activeMission.standardRef}
                </div>
              </div>

              <div className="ng-workspace-grid">
                <div>
                  <textarea
                    className="ng-editor"
                    value={codeDraft}
                    onChange={(e) => setCodeDraft(e.target.value)}
                    spellCheck={false}
                  />
                  <div className="row gap-8 wrap-flex" style={{ marginTop: 10 }}>
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      disabled={busy}
                      onClick={handleRunMission}
                    >
                      <Icon name="play" size={14} /> {busy ? 'Verifying…' : 'Run Verification & Submit'}
                    </button>
                    <button type="button" className="btn btn-ghost btn-sm" onClick={handleSaveCode}>
                      Save Code
                    </button>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      onClick={() => setShowHint((h) => !h)}
                    >
                      {showHint ? 'Hide Hint' : 'Hint'}
                    </button>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      onClick={() => setShowSolution((s) => !s)}
                    >
                      {showSolution ? 'Hide Solution' : 'View Solution'}
                    </button>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      onClick={() => {
                        setCodeDraft(activeMission.starterCode || '')
                        setMissionResult(null)
                      }}
                    >
                      Reset
                    </button>
                  </div>

                  {showHint && activeMission.hint && (
                    <div className="ng-check-item" style={{ marginTop: 10, borderColor: '#22d3ee' }}>
                      <strong>Hint:</strong> {activeMission.hint}
                    </div>
                  )}
                  {showSolution && activeMission.solutionCode && (
                    <pre
                      style={{
                        marginTop: 10,
                        padding: 10,
                        borderRadius: 8,
                        background: '#020617',
                        fontSize: 12,
                        overflowX: 'auto',
                      }}
                    >
                      {activeMission.solutionCode}
                    </pre>
                  )}
                </div>

                <div>
                  <h4 style={{ marginTop: 0, color: '#f8fafc' }}>Live Verification Checklist</h4>
                  <div className="ng-checklist">
                    {liveChecks.map((item) => (
                      <div
                        key={item.check.id}
                        className={`ng-check-item ${item.passed ? 'pass' : 'fail'}`}
                      >
                        {item.passed ? '✓ ' : '○ '}
                        {item.check.label}
                      </div>
                    ))}
                  </div>

                  {missionResult && (
                    <div
                      className={`ng-check-item ${missionResult.passed ? 'pass' : 'fail'}`}
                      style={{ marginTop: 12 }}
                    >
                      <strong>
                        {missionResult.passed
                          ? `Mission Verified! (${missionResult.score}%)`
                          : `Needs Attention (${missionResult.score}%)`}
                      </strong>
                      {missionResult.passed && activeDiff !== 'Advanced' && (
                        <div style={{ marginTop: 8 }}>
                          <button
                            type="button"
                            className="btn btn-primary btn-sm"
                            onClick={() =>
                              switchStage(activeDiff === 'Beginner' ? 'Intermediate' : 'Advanced')
                            }
                          >
                            Continue to {activeDiff === 'Beginner' ? 'Intermediate' : 'Advanced'} →
                          </button>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>
            </div>
          ) : activeDrill ? (
            /* Blueprint Interactive Stage Challenge (Remaining 61 skills) */
            <div>
              <div style={{ marginBottom: 12 }}>
                <div className="row between wrap-flex gap-8">
                  <h3 style={{ margin: 0, color: '#22d3ee' }}>
                    {activeDiff} Challenge · {activeSkill.gameTitle}
                  </h3>
                  <span className="ng-badge-amber">+{activeDrill.xpReward} XP</span>
                </div>
                <div style={{ fontSize: 12.5, color: '#94a3b8', marginTop: 4 }}>
                  <strong>Learning Objective:</strong>{' '}
                  {activeDiff === 'Beginner'
                    ? activeSkill.beginnerGoal
                    : activeDiff === 'Intermediate'
                      ? activeSkill.intermediateGoal
                      : activeSkill.advancedGoal}
                </div>
              </div>

              <div className="ng-check-item" style={{ marginBottom: 12 }}>
                <div style={{ fontSize: 12, color: '#22d3ee', marginBottom: 4 }}>SCENARIO</div>
                <div>{activeDrill.scenario}</div>
              </div>

              <h4 style={{ margin: '0 0 10px', color: '#f8fafc' }}>{activeDrill.prompt}</h4>

              <div style={{ display: 'grid', gap: 8, marginBottom: 14 }}>
                {(activeDrill.options || []).map((opt, idx) => {
                  let cls = 'ng-option-btn'
                  if (selectedOption === idx) cls += ' selected'
                  if (drillResult) {
                    if (idx === drillResult.correct_index) cls += ' correct'
                    else if (selectedOption === idx && !drillResult.passed) cls += ' wrong'
                  }
                  return (
                    <button
                      key={idx}
                      type="button"
                      className={cls}
                      onClick={() => {
                        setSelectedOption(idx)
                        setDrillResult(null)
                      }}
                    >
                      {String.fromCharCode(65 + idx)}. {opt}
                    </button>
                  )
                })}
              </div>

              <div className="row gap-8 wrap-flex">
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  disabled={busy || selectedOption === null}
                  onClick={handleSubmitDrill}
                >
                  <Icon name="check" size={14} /> {busy ? 'Checking…' : 'Submit Answer'}
                </button>
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={() => setShowHint((h) => !h)}
                >
                  {showHint ? 'Hide Hint' : 'Hint'}
                </button>
              </div>

              {showHint && (
                <div className="ng-check-item" style={{ marginTop: 10, borderColor: '#22d3ee' }}>
                  <strong>Hint:</strong> Focus on {activeDiff === 'Beginner' ? activeSkill.beginnerGoal : activeDiff === 'Intermediate' ? activeSkill.intermediateGoal : activeSkill.advancedGoal} ({activeDrill.standard}).
                </div>
              )}

              {drillResult && (
                <div
                  className={`ng-check-item ${drillResult.passed ? 'pass' : 'fail'}`}
                  style={{ marginTop: 12 }}
                >
                  <div>
                    <strong>{drillResult.passed ? '✓ Correct!' : '✗ Incorrect — try again'}</strong>
                  </div>
                  <div style={{ marginTop: 4 }}>{drillResult.explanation}</div>
                  {drillResult.passed && activeDiff !== 'Advanced' && (
                    <div style={{ marginTop: 8 }}>
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() =>
                          switchStage(activeDiff === 'Beginner' ? 'Intermediate' : 'Advanced')
                        }
                      >
                        Continue to {activeDiff === 'Beginner' ? 'Intermediate' : 'Advanced'} →
                      </button>
                    </div>
                  )}
                </div>
              )}
            </div>
          ) : null}
        </div>
      )}

      {/* Recommended for Your Career Goal */}
      {recs?.recommendations?.length > 0 && (
        <div className="card pad-24" style={{ marginBottom: 18 }}>
          <div className="row between wrap-flex gap-8" style={{ marginBottom: 12 }}>
            <div>
              <h2 style={{ margin: 0 }}>Recommended for Your Career Goal</h2>
              <div className="tiny muted">
                Aligned with your Student Intelligence profile &amp; SkillForge Skill Gap Analysis ({recs.career_goal})
              </div>
            </div>
          </div>
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))',
              gap: 12,
            }}
          >
            {recs.recommendations.map((r) => {
              const sk = allSkills.find((s) => s.id === r.skill_id)
              return (
                <div key={r.skill_id} className="card pad-16" style={{ display: 'grid', gap: 6 }}>
                  <div className="row between gap-8">
                    <strong>{r.skill_name}</strong>
                    <Badge tone="accent">{r.suggested_difficulty}</Badge>
                  </div>
                  <div className="tiny muted">{r.game_title} · {r.domain_name}</div>
                  <div className="tiny">{r.why_recommended}</div>
                  <div className="tiny muted">
                    Status: {r.current_skill_status} · {r.estimated_effort}
                  </div>
                  {sk && (
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      style={{ marginTop: 4 }}
                      onClick={() => openSkillGame(sk, r.suggested_difficulty)}
                    >
                      <Icon name="play" size={14} /> Start Game
                    </button>
                  )}
                </div>
              )
            })}
          </div>
        </div>
      )}

      {/* Badges & Mastery Evidence Distinction */}
      <div className="grid-2" style={{ gap: 16, marginBottom: 18 }}>
        <div className="card pad-16">
          <h3 style={{ marginTop: 0, marginBottom: 8 }}>Achievements &amp; Badges</h3>
          {stats.badges?.length ? (
            <div className="row gap-8 wrap-flex">
              {stats.badges.map((b) => (
                <Badge key={b.id} tone="success" title={b.description}>
                  ★ {b.name}
                </Badge>
              ))}
            </div>
          ) : (
            <p className="tiny muted">Complete your first mission or drill to unlock your first badge.</p>
          )}
        </div>
        <div className="card pad-16">
          <h3 style={{ marginTop: 0, marginBottom: 8 }}>SkillForge Readiness Evidence Sync</h3>
          <div className="tiny">
            <div>
              <strong>Game Learning (Beginner):</strong> {mastery?.game_learning_beginner?.length ?? 0} stage(s) practiced
            </div>
            <div style={{ marginTop: 4 }}>
              <strong>Demonstrated Mastery (Intermediate/Advanced):</strong>{' '}
              {mastery?.demonstrated_mastery_verified?.length ?? 0} verified stage(s) synced to SkillForge readiness
            </div>
          </div>
        </div>
      </div>

      {/* 10 Domains & 68 Skills Explorer */}
      <div className="card pad-24">
        <div className="row between wrap-flex gap-12" style={{ marginBottom: 14 }}>
          <h2 style={{ margin: 0 }}>Explore All 10 Domains &amp; 68 Skills</h2>
          <div className="row gap-8 wrap-flex">
            <input
              className="input"
              style={{ width: 220 }}
              placeholder="Search skills or games…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <select
              className="input"
              value={diffFilter}
              onChange={(e) => setDiffFilter(e.target.value)}
            >
              <option value="all">All Difficulties</option>
              <option value="Beginner">Beginner Unlocked</option>
              <option value="Intermediate">Intermediate Unlocked</option>
              <option value="Advanced">Advanced Unlocked</option>
            </select>
            <select
              className="input"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="all">All Statuses</option>
              <option value="completed">Completed</option>
              <option value="in_progress">In Progress</option>
              <option value="unstarted">Not Started</option>
            </select>
          </div>
        </div>

        {/* Domain Filter Pills */}
        <div className="row gap-8 wrap-flex" style={{ marginBottom: 16 }}>
          <button
            type="button"
            className={`btn btn-sm ${domainFilter === 'all' ? 'btn-primary' : 'btn-ghost'}`}
            onClick={() => setDomainFilter('all')}
          >
            All Domains ({allSkills.length})
          </button>
          {(catalog?.domains || []).map((dom) => (
            <button
              key={dom.id}
              type="button"
              className={`btn btn-sm ${domainFilter === dom.id ? 'btn-primary' : 'btn-ghost'}`}
              onClick={() => setDomainFilter(dom.id)}
            >
              {dom.name} ({dom.skillCount})
            </button>
          ))}
        </div>

        {/* Skills Grid */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(290px, 1fr))',
            gap: 12,
          }}
        >
          {filteredSkills.map((sk) => {
            const doneList = sk.progress?.completed_difficulties || []
            const unlockedList = sk.progress?.unlocked_difficulties || ['Beginner']
            return (
              <div key={sk.id} className="card pad-16" style={{ display: 'grid', gap: 8 }}>
                <div className="row between gap-8">
                  <Badge tone={sk.hasCodingCampaign ? 'accent' : 'neutral'}>
                    {sk.domainName}
                  </Badge>
                  {sk.progress?.fully_completed ? (
                    <Badge tone="success">Mastered (3/3)</Badge>
                  ) : (
                    <span className="tiny muted">{doneList.length}/3 stages</span>
                  )}
                </div>
                <div>
                  <strong style={{ fontSize: 15 }}>{sk.skillName}</strong>
                  <div className="tiny muted">{sk.gameTitle}</div>
                </div>
                <p className="tiny" style={{ margin: 0, lineHeight: 1.45 }}>{sk.mechanic}</p>
                <div className="row gap-6 wrap-flex tiny">
                  {DIFFICULTIES.map((d) => {
                    const isDone = doneList.includes(d)
                    const isOpen = unlockedList.includes(d)
                    return (
                      <span
                        key={d}
                        style={{
                          padding: '2px 7px',
                          borderRadius: 6,
                          background: isDone
                            ? 'rgba(16,185,129,0.15)'
                            : isOpen
                              ? 'rgba(99,102,241,0.12)'
                              : 'rgba(148,163,184,0.12)',
                          opacity: isOpen ? 1 : 0.6,
                        }}
                      >
                        {isDone ? '✓ ' : !isOpen ? '🔒 ' : ''}{d}
                      </span>
                    )
                  })}
                </div>
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={() => openSkillGame(sk)}
                >
                  <Icon name="play" size={14} />{' '}
                  {sk.progress?.fully_completed
                    ? 'Replay Game'
                    : doneList.length > 0
                      ? 'Resume Game'
                      : 'Start Game'}
                </button>
              </div>
            )
          })}
        </div>
      </div>
    </section>
  )
}

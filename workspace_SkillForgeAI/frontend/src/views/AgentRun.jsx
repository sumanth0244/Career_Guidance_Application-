import React from 'react'
import { Icon } from '../components/ui.jsx'

const TOOL_LABEL = {
  profile_parser: 'profile_parser',
  role_retriever: 'role_retriever',
  gap_scorer: 'gap_scorer',
  roadmap_scheduler: 'roadmap_scheduler',
  video_generator: 'video_generator',
  plan_critic: 'plan_critic',
  supervisor: 'Supervisor Agent',
  planner: 'Planner Agent',
  linkedin_research: 'LinkedIn Research Agent',
  github_research: 'GitHub Research Agent',
  resume_analysis: 'Resume Analysis Agent',
  verification: 'Verification & Gap Agent',
  conversational: 'Conversational Agent',
}

export default function AgentRun({ steps, running, error, onCancel, profile, intelStatus }) {
  const isIntel = Boolean(intelStatus)
  const agents = intelStatus?.agents || []
  const total = isIntel ? Math.max(agents.length, 6) : (steps[0]?.total || 10)
  const completedCount = isIntel
    ? agents.filter((a) => a.status === 'completed' || a.status === 'skipped').length
    : steps.length
  const failedCount = isIntel ? agents.filter((a) => a.status === 'failed').length : 0
  const pct = isIntel
    ? Math.min(100, intelStatus?.overall_progress ?? Math.round((completedCount / total) * 100))
    : Math.min(100, Math.round((steps.length / total) * 100))
  const [elapsed, setElapsed] = React.useState(0)

  React.useEffect(() => {
    if (!running) return
    const start = Date.now()
    const t = setInterval(() => setElapsed((Date.now() - start) / 1000), 100)
    return () => clearInterval(t)
  }, [running])

  return (
    <main className="run">
      <div className="wrap run-box">
        <div className="run-head">
          <div className="eyebrow">{isIntel ? 'Multi-Agent Student Intelligence' : 'Agent run'}</div>
          <h1>{running ? 'Working through your profile' : 'Run complete'}</h1>
          <p>
            {profile?.name ? <><b style={{ color: 'var(--text-soft)' }}>{profile.name}</b> · </> : null}
            {isIntel
              ? `Stage: ${intelStatus?.current_step || 'initializing'} · ${completedCount} completed · ${failedCount} failed`
              : `${steps.length} of ${total} steps · every decision is logged below`}
          </p>
        </div>

        <div className="trace-list">
          {isIntel ? (
            <>
              {agents.map((a, i) => {
                const active = a.status === 'running'
                const done = a.status === 'completed'
                const failed = a.status === 'failed'
                return (
                  <div key={a.agent_name || i} className={`trace-item ${active ? 'active' : done ? 'done' : ''}`}>
                    <div className="trace-dot">
                      {active ? (
                        <span className="loading-dots"><i /><i /><i /></span>
                      ) : failed ? (
                        <Icon name="alert" size={11} />
                      ) : (
                        <Icon name="check" size={11} strokeWidth={3} />
                      )}
                    </div>
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div className="trace-title">
                        {TOOL_LABEL[a.agent_name] || a.agent_name}
                        <span className="trace-tool">{a.status}</span>
                        <span className="badge badge-cyan" style={{ fontSize: 10 }}>{a.progress ?? 0}%</span>
                      </div>
                      <div className="trace-detail">
                        {a.error ? <span style={{ color: '#f87171' }}>{a.error}</span> : (a.message || 'Queued')}
                      </div>
                    </div>
                  </div>
                )
              })}
              {agents.length === 0 && !error && (
                <div className="trace-item active">
                  <div className="trace-dot"><span className="loading-dots"><i /><i /><i /></span></div>
                  <div>
                    <div className="trace-title">Connecting to Supervisor &amp; Planner…</div>
                    <div className="trace-detail">Dispatching LinkedIn, GitHub, and Resume extraction tasks.</div>
                  </div>
                </div>
              )}
              {intelStatus && (intelStatus.missing_fields_count > 0 || intelStatus.conflicting_fields_count > 0) && (
                <div className="trace-item done">
                  <div className="trace-dot"><Icon name="check" size={11} strokeWidth={3} /></div>
                  <div style={{ flex: 1 }}>
                    <div className="trace-title">Verification &amp; Gap Analysis</div>
                    <div className="trace-detail">
                      {intelStatus.missing_fields_count} missing fields · {intelStatus.conflicting_fields_count} conflicts ready for review
                    </div>
                  </div>
                </div>
              )}
            </>
          ) : (
            <>
              {steps.map((s, i) => (
                <div key={i} className={`trace-item ${i === steps.length - 1 && running ? 'active' : 'done'}`}>
                  <div className="trace-dot">
                    {i === steps.length - 1 && running
                      ? <span className="loading-dots"><i /><i /><i /></span>
                      : <Icon name="check" size={11} strokeWidth={3} />}
                  </div>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div className="trace-title">
                      {s.title}
                      {s.tool && <span className="trace-tool">{TOOL_LABEL[s.tool] || s.tool}</span>}
                      {s.type === 'reflection' && <span className="badge badge-cyan" style={{ fontSize: 10 }}>critic</span>}
                    </div>
                    <div className="trace-detail">{s.detail}</div>
                  </div>
                  {s.duration != null && <div className="trace-ms">{s.duration} ms</div>}
                </div>
              ))}
              {steps.length === 0 && !error && (
                <div className="trace-item active">
                  <div className="trace-dot"><span className="loading-dots"><i /><i /><i /></span></div>
                  <div>
                    <div className="trace-title">Connecting to the agent…</div>
                    <div className="trace-detail">Sending your profile to the planner.</div>
                  </div>
                </div>
              )}
            </>
          )}
        </div>

        {error && (
          <div className="error-box" style={{ marginTop: 18 }}>
            <Icon name="alert" size={16} />
            <div>
              <b>The run failed.</b> {error}
              <div style={{ marginTop: 8 }}>
                <button className="btn btn-ghost btn-sm" onClick={onCancel}>Back to intake</button>
              </div>
            </div>
          </div>
        )}

        <div className="run-bar">
          <div className="run-bar-meta">
            <span>{running ? (isIntel ? 'Running multi-agent pipeline…' : 'Streaming trace…') : 'Finalising dashboard'}</span>
            <span>{elapsed > 0 ? `${elapsed.toFixed(1)}s` : ''} · {pct}%</span>
          </div>
          <div className="progress-track"><div className="progress-fill" style={{ width: `${pct}%` }} /></div>
          {running && (
            <div style={{ marginTop: 16, textAlign: 'center' }}>
              <button className="btn btn-ghost btn-sm" onClick={onCancel}>Cancel run</button>
            </div>
          )}
        </div>
      </div>
    </main>
  )
}

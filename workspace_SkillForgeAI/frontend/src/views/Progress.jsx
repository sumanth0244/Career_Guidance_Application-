import React from 'react'
import { getProgress, refreshProgress, setProgressTracking } from '../api.js'
import { Icon, ScoreRing, Badge, LevelBar, Stat } from '../components/ui.jsx'

const EVENT_ICON = {
  baseline: 'target',
  commits: 'code',
  repo: 'github',
  stars: 'star',
  streak: 'activity',
  skill: 'sparkles',
  milestone: 'check',
  score: 'trendUp',
}

function fmt(n) {
  if (n === null || n === undefined) return '—'
  if (n >= 1000000) return (n / 1000000).toFixed(1) + 'M'
  if (n >= 1000) return (n / 1000).toFixed(n >= 10000 ? 0 : 1) + 'k'
  return String(n)
}

function timeAgo(iso) {
  if (!iso) return 'never'
  const then = new Date(iso).getTime()
  if (Number.isNaN(then)) return '—'
  const secs = Math.max(0, Math.round((Date.now() - then) / 1000))
  if (secs < 10) return 'just now'
  if (secs < 60) return `${secs}s ago`
  const mins = Math.round(secs / 60)
  if (mins < 60) return `${mins}m ago`
  const hrs = Math.round(mins / 60)
  if (hrs < 24) return `${hrs}h ago`
  return `${Math.round(hrs / 24)}d ago`
}

function until(iso) {
  if (!iso) return 'soon'
  const secs = Math.round((new Date(iso).getTime() - Date.now()) / 1000)
  if (secs <= 0) return 'due now'
  if (secs < 60) return `in ${secs}s`
  return `in ${Math.round(secs / 60)}m`
}

function Sparkline({ history, width = 320, height = 64 }) {
  if (!history || history.length < 2) {
    return <div className="spark-empty">History builds as the monitor checks your profile.</div>
  }
  const values = history.map((h) => h.overall)
  const min = Math.min(...values)
  const max = Math.max(...values)
  const span = Math.max(1, max - min)
  const step = width / (values.length - 1)
  const pts = values.map((v, i) => [i * step, height - ((v - min) / span) * (height - 12) - 6])
  const line = pts.map((p, i) => `${i ? 'L' : 'M'}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(' ')
  const area = `${line} L${width},${height} L0,${height} Z`
  return (
    <svg className="spark" viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" role="img" aria-label="Progress history">
      <defs>
        <linearGradient id="spark-fill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#7c5cff" stopOpacity="0.35" />
          <stop offset="100%" stopColor="#7c5cff" stopOpacity="0" />
        </linearGradient>
      </defs>
      <path d={area} fill="url(#spark-fill)" />
      <path d={line} fill="none" stroke="#a78bfa" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      {pts.slice(-1).map((p, i) => <circle key={i} cx={p[0]} cy={p[1]} r="3.2" fill="#22d3ee" />)}
    </svg>
  )
}

function ActivityChart({ activity }) {
  const max = Math.max(1, ...activity.map((a) => a.commits))
  return (
    <div className="activity-chart">
      {activity.map((a, i) => (
        <div className="activity-col" key={a.start || i} title={`${a.commits} commits · week of ${a.start}`}>
          <div className="activity-bar-wrap">
            <div className={`activity-bar ${a.commits ? '' : 'zero'}`} style={{ height: `${Math.max(4, (a.commits / max) * 100)}%` }} />
          </div>
          <div className="activity-label">{a.label}</div>
          <div className="activity-count">{a.commits}</div>
        </div>
      ))}
    </div>
  )
}

export default function Progress({ id, profile, onBack }) {
  const [data, setData] = React.useState(null)
  const [loading, setLoading] = React.useState(true)
  const [busy, setBusy] = React.useState('')
  const [error, setError] = React.useState('')
  const [auto, setAuto] = React.useState(true)

  const load = React.useCallback(async () => {
    try {
      const d = await getProgress(id)
      setData(d)
      setError('')
    } catch (e) {
      setError(e.message || 'Could not load progress.')
    } finally {
      setLoading(false)
    }
  }, [id])

  React.useEffect(() => {
    setLoading(true)
    load()
  }, [load])

  // Live polling — the monitor writes new snapshots; this keeps the UI in sync.
  React.useEffect(() => {
    if (!auto) return
    const t = setInterval(load, 15000)
    return () => clearInterval(t)
  }, [auto, load])

  const latest = data?.latest
  const gh = latest?.github || {}
  const li = latest?.linkedin || {}
  const prog = latest?.progress || {}
  const metrics = gh.metrics || {}
  const coverage = prog.evidenceCoverage || {}
  const skills = latest?.skills || []
  const milestones = prog.milestones || []
  const events = data?.events || []
  const history = data?.history || []
  const activity = gh.activity || []

  const doRefresh = async () => {
    setBusy('refresh')
    try {
      const d = await refreshProgress(id, true)
      setData(d)
      setError('')
    } catch (e) {
      setError(e.message || 'Refresh failed.')
    } finally {
      setBusy('')
    }
  }

  const toggleTracking = async () => {
    setBusy('tracking')
    try {
      const d = await setProgressTracking(id, !data.tracking)
      setData(d)
    } catch (e) {
      setError(e.message || 'Could not change tracking.')
    } finally {
      setBusy('')
    }
  }

  if (loading && !data) {
    return (
      <main className="dash progress-dash">
        <div className="wrap" style={{ paddingTop: 80 }}>
          <div className="collecting">
            <div className="pulse-ring"><Icon name="activity" size={26} /></div>
            <h2>Connecting the progress agent…</h2>
            <p>Reading your GitHub and LinkedIn signals. The first snapshot takes a few seconds.</p>
          </div>
        </div>
      </main>
    )
  }

  if (error && !data) {
    return (
      <main className="dash progress-dash">
        <div className="wrap" style={{ paddingTop: 80 }}>
          <div className="run-box center">
            <h1>Progress unavailable</h1>
            <p className="muted" style={{ margin: '12px 0 22px' }}>{error}</p>
            <button className="btn btn-primary" onClick={onBack}>Back</button>
          </div>
        </div>
      </main>
    )
  }

  const tracking = data?.tracking
  const deltaTone = (prog.delta || 0) > 0 ? 'good' : (prog.delta || 0) < 0 ? 'bad' : 'neutral'

  return (
    <main className="dash progress-dash">
      <div className="wrap">
        {/* header */}
        <div className="progress-head">
          <button className="btn btn-ghost btn-sm" onClick={onBack} style={{ marginBottom: 16 }}>
            <Icon name="arrowLeft" size={14} /> Back
          </button>
          <div className="progress-head-row">
            <div>
              <div className="eyebrow"><span className={`live-dot ${tracking ? '' : 'off'}`} /> Continuous progress agent</div>
              <h1>{data?.name || profile?.name || 'Student'}<span className="grad-text"> · live</span></h1>
              <p>
                {gh.connected
                  ? <>Watching <a className="inline-link" href={gh.profileUrl} target="_blank" rel="noreferrer">@{gh.handle}</a> on GitHub</>
                  : 'No GitHub profile connected'}
                {li.connected ? <> and <a className="inline-link" href={li.url} target="_blank" rel="noreferrer">LinkedIn</a></> : ''}.
                {' '}The monitor re-checks every {Math.round((data?.pollSeconds || 300) / 60)} min and updates this page automatically.
              </p>
            </div>
            <div className="progress-actions">
              <div className="live-meta">
                <span className={`live-dot ${tracking ? '' : 'off'}`} />
                <span>{tracking ? 'Tracking' : 'Paused'}</span>
                <span className="dot-sep">·</span>
                <span>checked {timeAgo(data?.lastChecked)}</span>
                <span className="dot-sep">·</span>
                <span>next {until(data?.nextCheckAt)}</span>
              </div>
              <div className="row gap-8 wrap-flex">
                <button className="btn btn-ghost btn-sm" onClick={() => setAuto((a) => !a)}>
                  <Icon name={auto ? 'pause' : 'play'} size={13} /> {auto ? 'Auto-sync on' : 'Auto-sync off'}
                </button>
                <button className="btn btn-ghost btn-sm" onClick={toggleTracking} disabled={busy === 'tracking'}>
                  <Icon name={tracking ? 'pause' : 'play'} size={13} /> {tracking ? 'Pause' : 'Resume'}
                </button>
                <button className="btn btn-primary btn-sm" onClick={doRefresh} disabled={busy === 'refresh'}>
                  <Icon name="refresh" size={14} /> {busy === 'refresh' ? 'Checking…' : 'Refresh now'}
                </button>
              </div>
            </div>
          </div>
          {error && <div className="error-box" style={{ marginTop: 14 }}><Icon name="alert" size={15} /> {error}</div>}
        </div>

        {!latest ? (
          <div className="collecting card" style={{ marginTop: 28 }}>
            <div className="pulse-ring"><Icon name="activity" size={26} /></div>
            <h2>First snapshot in progress</h2>
            <p>The agent registered your links and is collecting public data. This page will update automatically.</p>
            <button className="btn btn-ghost" onClick={doRefresh}>Check now</button>
          </div>
        ) : (
          <>
            {/* hero */}
            <section className="progress-hero">
              <div className="card score-card">
                <ScoreRing value={prog.overall || 0} size={176} label="progress" />
                <div className="score-card-copy">
                  <div className="row gap-8 wrap-flex" style={{ marginBottom: 10 }}>
                    <Badge tone={deltaTone}>
                      {prog.delta > 0 ? '+' : ''}{prog.delta || 0} since baseline
                    </Badge>
                    <Badge tone={prog.trend === 'up' ? 'good' : prog.trend === 'down' ? 'bad' : 'neutral'}>
                      <Icon name="trendUp" size={11} /> {prog.trend === 'up' ? 'trending up' : prog.trend === 'down' ? 'slipping' : 'steady'}
                    </Badge>
                  </div>
                  <h2>{prog.overall >= 70 ? 'Portfolio is compounding' : prog.overall >= 40 ? 'Momentum is building' : 'Early signal — keep shipping'}</h2>
                  <p>
                    {prog.milestonesDone}/{prog.milestonesTotal} milestones reached · GitHub evidence covers{' '}
                    <strong>{coverage.evidenced}/{coverage.required}</strong> core skills for this role.
                  </p>
                  <div className="score-mini">
                    <div><span>GitHub</span><strong>{prog.githubScore}/100</strong></div>
                    <div><span>LinkedIn</span><strong>{prog.linkedinScore}/100</strong></div>
                    <div><span>Checks</span><strong>{data.checks}</strong></div>
                  </div>
                </div>
              </div>

              <div className="source-stack">
                <div className={`source-card ${gh.connected ? 'on' : ''}`}>
                  <div className="source-top">
                    {gh.avatar
                      ? <img className="avatar" src={gh.avatar} alt="" />
                      : <div className="avatar placeholder"><Icon name="github" size={20} /></div>}
                    <div style={{ minWidth: 0 }}>
                      <div className="source-name">{gh.connected ? (gh.name || gh.handle) : 'GitHub not connected'}</div>
                      <div className="source-sub">{gh.connected ? `@${gh.handle}` : 'Add a profile link'}</div>
                    </div>
                    <Badge tone={gh.connected ? (gh.stale ? 'warn' : 'good') : gh.rateLimited ? 'warn' : 'neutral'}>
                      {gh.stale ? 'cached' : gh.connected ? 'verified' : gh.rateLimited ? 'rate-limited' : 'missing'}
                    </Badge>
                  </div>
                  {gh.connected ? (
                    <>
                      <div className="source-metrics">
                        <span><strong>{fmt(metrics.repos)}</strong> repos</span>
                        <span><strong>{fmt(metrics.stars)}</strong> stars</span>
                        <span><strong>{fmt(metrics.followers)}</strong> followers</span>
                      </div>
                      {gh.bio && <p className="source-bio">{gh.bio}</p>}
                      <a className="source-link" href={gh.profileUrl} target="_blank" rel="noreferrer">Open GitHub <Icon name="arrowRight" size={12} /></a>
                      {gh.stale && <p className="source-bio">{gh.message}</p>}
                    </>
                  ) : (
                    <p className="source-bio">{gh.message || gh.error || 'No public GitHub data.'}</p>
                  )}
                </div>

                <div className={`source-card ${li.connected ? 'on' : ''}`}>
                  <div className="source-top">
                    <div className="avatar placeholder li"><Icon name="linkedin" size={20} /></div>
                    <div style={{ minWidth: 0 }}>
                      <div className="source-name">{li.headline || 'LinkedIn profile'}</div>
                      <div className="source-sub">{li.connected ? `linkedin.com/in/${li.slug}` : 'Not connected'}</div>
                    </div>
                    <Badge tone={li.verified ? 'good' : li.connected ? 'warn' : 'neutral'}>
                      {li.verified ? 'verified' : li.connected ? 'restricted' : 'missing'}
                    </Badge>
                  </div>
                  {li.connected ? (
                    <>
                      <div className="source-metrics">
                        <span><strong>{fmt(li.connections)}</strong> connections</span>
                        <span><strong>{fmt(li.posts)}</strong> posts</span>
                        <span><strong>{li.score}</strong> signal</span>
                      </div>
                      <p className="source-bio">{li.message}</p>
                      <a className="source-link" href={li.url} target="_blank" rel="noreferrer">Open LinkedIn <Icon name="arrowRight" size={12} /></a>
                    </>
                  ) : (
                    <p className="source-bio">{li.message || 'No LinkedIn URL supplied.'}</p>
                  )}
                </div>
              </div>
            </section>

            {/* stats */}
            <section className="stat-grid" style={{ marginTop: 16 }}>
              <Stat icon="code" label="Commits · 30 days" value={fmt(metrics.commits30)} sub={`${metrics.activeDays30 || 0} active days`} tone={(metrics.commits30 || 0) > 0 ? 'good' : 'warn'} />
              <Stat icon="github" label="Public repositories" value={fmt(metrics.repos)} sub={`${metrics.describedRepos || 0} with descriptions`} />
              <Stat icon="star" label="Stars earned" value={fmt(metrics.stars)} sub={`${fmt(metrics.forks)} forks`} />
              <Stat icon="activity" label="Coding streak" value={`${metrics.streak || 0}d`} sub={`${metrics.activeDays90 || 0} active days / 90`} tone={(metrics.streak || 0) >= 3 ? 'good' : ''} />
              <Stat icon="layers" label="Languages" value={fmt(metrics.languages)} sub={(gh.languages || []).slice(0, 2).map((l) => l.name).join(', ') || '—'} />
              <Stat icon="link" label="Collaboration" value={fmt((metrics.pullRequests || 0) + (metrics.issues || 0))} sub={`${metrics.pullRequests || 0} PRs · ${metrics.issues || 0} issues`} />
              <Stat icon="clock" label="Last push" value={metrics.daysSincePush === null || metrics.daysSincePush === undefined ? '—' : `${metrics.daysSincePush}d`} sub="days since latest push" tone={(metrics.daysSincePush ?? 99) <= 7 ? 'good' : 'warn'} />
              <Stat icon="target" label="Skill coverage" value={`${coverage.pct || 0}%`} sub={`${coverage.evidenced || 0}/${coverage.required || 0} role skills evidenced`} tone={(coverage.pct || 0) >= 50 ? 'good' : ''} />
            </section>

            {/* activity + insights */}
            <section className="progress-two">
              <div className="card">
                <div className="card-head-row">
                  <div>
                    <div className="eyebrow">Activity</div>
                    <h3>Public commits, last 8 weeks</h3>
                  </div>
                  <Badge tone="cyan">{metrics.commits90 || 0} in 90 days</Badge>
                </div>
                <ActivityChart activity={activity} />
                <div className="card-foot">
                  <span>Source: GitHub public events</span>
                  <span>Updated {timeAgo(gh.fetchedAt)}</span>
                </div>
              </div>

              <div className="card">
                <div className="card-head-row">
                  <div>
                    <div className="eyebrow">Agent read-out</div>
                    <h3>What changed &amp; what to do</h3>
                  </div>
                  <span className="live-dot" />
                </div>
                <ul className="insight-list">
                  {(prog.insights || []).map((text, i) => (
                    <li key={i}><Icon name="sparkles" size={14} /><span>{text}</span></li>
                  ))}
                </ul>
                <div className="history-box">
                  <div className="row-between" style={{ marginBottom: 6 }}>
                    <span className="tiny muted">Progress history</span>
                    <span className="tiny muted">{history.length} snapshot{history.length === 1 ? '' : 's'}</span>
                  </div>
                  <Sparkline history={history} />
                </div>
              </div>
            </section>

            {/* skills */}
            <section className="progress-block">
              <div className="block-head">
                <div>
                  <div className="eyebrow">Verified evidence</div>
                  <h2>Skills detected from your repositories</h2>
                  <p>Each level is inferred from languages, topics and commit activity — not self-reported.</p>
                </div>
                <Badge tone="violet">{skills.length} skills</Badge>
              </div>
              {skills.length === 0 ? (
                <div className="empty-dashed">No skill evidence yet. Push a repository with a README and a language to start.</div>
              ) : (
                <div className="skill-evidence-grid">
                  {skills.map((s) => (
                    <div className="skill-evidence" key={s.id}>
                      <div className="skill-evidence-top">
                        <div>
                          <div className="skill-evidence-name">{s.name}</div>
                          <div className="skill-evidence-meta">{s.repoCount} repo{s.repoCount === 1 ? '' : 's'} · {s.sources.slice(0, 2).join(' · ')}</div>
                        </div>
                        <Badge tone={s.confidence === 'high' ? 'good' : s.confidence === 'medium' ? 'warn' : 'neutral'}>{s.confidence}</Badge>
                      </div>
                      <LevelBar current={s.strength} required={0.65} />
                      <div className="skill-evidence-foot">
                        <span>{s.levelLabel}</span>
                        <span>{Math.round(s.strength * 100)}% strength</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* milestones */}
            <section className="progress-block">
              <div className="block-head">
                <div>
                  <div className="eyebrow">Milestones</div>
                  <h2>Portfolio checkpoints</h2>
                  <p>Reached {prog.milestonesDone} of {prog.milestonesTotal}. The monitor flips these automatically.</p>
                </div>
                <div className="milestone-progress">
                  <div className="progress-track" style={{ width: 160 }}>
                    <div className="progress-fill" style={{ width: `${((prog.milestonesDone || 0) / (prog.milestonesTotal || 1)) * 100}%` }} />
                  </div>
                  <span>{Math.round(((prog.milestonesDone || 0) / (prog.milestonesTotal || 1)) * 100)}%</span>
                </div>
              </div>
              <div className="milestone-grid">
                {milestones.map((m) => (
                  <div className={`milestone ${m.done ? 'done' : ''}`} key={m.id}>
                    <div className="milestone-check">{m.done ? <Icon name="check" size={13} /> : <span />}</div>
                    <div>
                      <div className="milestone-label">{m.label}</div>
                      <div className="milestone-detail">{m.detail}</div>
                    </div>
                  </div>
                ))}
              </div>
            </section>

            {/* timeline + repos */}
            <section className="progress-two">
              <div className="card">
                <div className="card-head-row">
                  <div>
                    <div className="eyebrow">Detected changes</div>
                    <h3>Progress timeline</h3>
                  </div>
                  <Badge tone="neutral">{events.length} events</Badge>
                </div>
                {events.length === 0 ? (
                  <div className="empty-dashed" style={{ marginTop: 12 }}>No changes detected yet. The agent keeps checking.</div>
                ) : (
                  <div className="event-timeline">
                    {events.map((e, i) => (
                      <div className="event" key={`${e.at}-${i}`}>
                        <div className={`event-icon ${e.type}`}><Icon name={EVENT_ICON[e.type] || 'activity'} size={14} /></div>
                        <div className="event-body">
                          <div className="event-label">{e.label}</div>
                          <div className="event-detail">{e.detail}</div>
                          <div className="event-time">{timeAgo(e.at)}</div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="card">
                <div className="card-head-row">
                  <div>
                    <div className="eyebrow">Portfolio</div>
                    <h3>Recently updated repositories</h3>
                  </div>
                  <Icon name="github" size={18} />
                </div>
                <div className="repo-list">
                  {(gh.recentRepos || []).slice(0, 6).map((r) => (
                    <a className="repo" key={r.fullName} href={r.url} target="_blank" rel="noreferrer">
                      <div className="repo-main">
                        <div className="repo-name">{r.name}</div>
                        <div className="repo-desc">{r.description || 'No description yet'}</div>
                      </div>
                      <div className="repo-side">
                        {r.language && <span className="repo-lang">{r.language}</span>}
                        <span className="repo-star"><Icon name="star" size={11} /> {fmt(r.stars)}</span>
                      </div>
                    </a>
                  ))}
                  {(!gh.recentRepos || gh.recentRepos.length === 0) && (
                    <div className="empty-dashed">No public repositories found.</div>
                  )}
                </div>
              </div>
            </section>

            <div className="progress-foot">
              <div>
                <Icon name="info" size={13} />
                <span>
                  Progress is computed from public signals only. GitHub uses the public REST API
                  {data?.latest?.github?.rateLimited ? ' and is currently rate-limited' : ''}. LinkedIn blocks bots,
                  so its signal is shown as restricted unless public metadata is readable.
                </span>
              </div>
              <span className="tiny muted">snapshot v{data.version} · {data.checks} checks</span>
            </div>
          </>
        )}
      </div>
    </main>
  )
}

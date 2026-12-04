import React from 'react'
import { Icon, ScoreRing, Radar, Badge, DemandDots, LevelBar, Stat, SectionHead, Confidence } from '../components/ui.jsx'
import VideoPlayer from '../components/VideoPlayer.jsx'
import Chat from '../components/Chat.jsx'

const TABS = [
  { id: 'overview', label: 'Overview', icon: 'gauge' },
  { id: 'gaps', label: 'Skill gaps', icon: 'target' },
  { id: 'roadmap', label: 'Roadmap', icon: 'route' },
  { id: 'video', label: 'AI video', icon: 'video' },
  { id: 'explain', label: 'Explainability', icon: 'shield' },
  { id: 'ask', label: 'Ask the agent', icon: 'message' },
]

const FEAS = {
  comfortable: { tone: 'good', label: 'comfortable' },
  tight: { tone: 'warn', label: 'tight' },
  stretch: { tone: 'bad', label: 'a stretch' },
}

function Section({ id, children, active }) {
  return <section id={id} className="dash-section" data-active={active}>{children}</section>
}

export default function Results({ data, profile, onReplan, onStartOver, onProgress }) {
  const { analysis, roadmap, video, explainability, role, profile: p } = data
  const [tab, setTab] = React.useState('overview')
  const [hours, setHours] = React.useState(profile.hoursPerWeek)
  const [weeks, setWeeks] = React.useState(profile.weeks)
  const [gapFilter, setGapFilter] = React.useState('all')

  const feas = FEAS[analysis.feasibility] || FEAS.tight

  const go = (id) => {
    setTab(id)
    const el = document.getElementById(id)
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  const exportJson = () => {
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `skillforge-plan-${(p.name || 'learner').toLowerCase().replace(/\s+/g, '-')}.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  const rows = gapFilter === 'all' ? analysis.rows : analysis.gaps
  const sorted = [...rows].sort((a, b) => b.priority - a.priority)

  return (
    <main className="dash">
      <div className="dash-top">
        <div className="wrap dash-top-inner">
          <div className="dash-title">
            <div className="eyebrow" style={{ marginBottom: 8 }}>Your plan · {data.generatedAt}</div>
            <h1>{p.name}, you are <span className="grad-text">{analysis.readiness}/100</span> of the way to {role.title}</h1>
            <p>{role.summary} · {analysis.gaps.length} gaps · {roadmap.totalHours} focused hours · {roadmap.totalWeeks}-week plan</p>
          </div>
          <div className="row gap-8 wrap-flex">
            {onProgress && (
              <button className="btn btn-ghost btn-sm" onClick={onProgress}><span className="live-dot" /> Track progress</button>
            )}
            <button className="btn btn-ghost btn-sm" onClick={exportJson}><Icon name="download" size={14} /> Export JSON</button>
            <button className="btn btn-ghost btn-sm" onClick={() => window.print()}><Icon name="book" size={14} /> Print / PDF</button>
            <button className="btn btn-primary btn-sm" onClick={onStartOver}><Icon name="refresh" size={14} /> New plan</button>
          </div>
        </div>
      </div>

      <div className="subnav">
        <div className="wrap subnav-inner">
          {TABS.map((t) => (
            <button key={t.id} className={`subnav-btn ${tab === t.id ? 'on' : ''}`} onClick={() => go(t.id)}>
              <Icon name={t.icon} size={14} /> {t.label}
              {t.id === 'gaps' && <span className="badge badge-violet" style={{ fontSize: 10, padding: '1px 6px' }}>{analysis.gaps.length}</span>}
            </button>
          ))}
        </div>
      </div>

      <div className="wrap">
        {/* ------------------------------------------------------------ overview */}
        <Section id="overview">
          <div className="score-panel">
            <ScoreRing value={analysis.readiness} size={186} stroke={14} />
            <div className="score-copy">
              <div className="row gap-8 wrap-flex" style={{ marginBottom: 10 }}>
                <Badge tone={feas.tone}><Icon name="clock" size={11} /> timeline {feas.label}</Badge>
                <Confidence level={analysis.confidence} />
                <Badge tone="cyan"><Icon name="bar" size={11} /> market {analysis.marketSignal}/5</Badge>
              </div>
              <h2>{analysis.readinessLabel}</h2>
              <p>
                Weighted across {analysis.rows.length} role requirements. After the plan you reach{' '}
                <b style={{ color: 'var(--lime)' }}>{analysis.projectedReadiness}/100</b>. {analysis.feasibilityNote}
              </p>
              <div className="score-meta">
                <span className="badge badge-neutral"><Icon name="route" size={11} /> {roadmap.phases.length} phases</span>
                <span className="badge badge-neutral"><Icon name="clock" size={11} /> {analysis.requiredWeeks} weeks needed</span>
                <span className="badge badge-neutral"><Icon name="star" size={11} /> {analysis.strengths.length} strengths</span>
              </div>
            </div>
          </div>

          <div className="stat-grid" style={{ marginTop: 14 }}>
            <Stat icon="clock" label="Focused hours" value={`${analysis.totalHours}h`} sub={`${analysis.learningHours}h learning · ${analysis.portfolioHours}h building`} />
            <Stat icon="target" label="Real gaps" value={analysis.gaps.length} sub={`${analysis.near.length} nearly there`} tone="bad" />
            <Stat icon="calendar" label="Your budget" value={`${p.hoursPerWeek * p.weeks}h`} sub={`${p.hoursPerWeek} h/week × ${p.weeks} weeks`} tone="warn" />
            <Stat icon="check" label="Evidence-backed" value={`${analysis.evidenceCount}`} sub={`of ${p.skills.length} skills`} tone="good" />
          </div>

          <div className="grid-2" style={{ marginTop: 18 }}>
            <div className="card">
              <div className="row-between" style={{ marginBottom: 4 }}>
                <div>
                  <div className="eyebrow" style={{ marginBottom: 4 }}>Coverage map</div>
                  <h3 style={{ fontSize: 17 }}>Where you are vs the bar</h3>
                </div>
              </div>
              <Radar rows={analysis.rows} size={300} />
              <div className="radar-legend">
                <span><i style={{ background: '#a78bfa' }} /> your level</span>
                <span><i style={{ background: 'rgba(34,211,238,.7)' }} /> role requirement</span>
              </div>
            </div>

            <div className="col gap-16">
              <div className="card">
                <div className="row-between" style={{ marginBottom: 14 }}>
                  <div>
                    <div className="eyebrow" style={{ marginBottom: 4 }}>Highest leverage</div>
                    <h3 style={{ fontSize: 17 }}>Fix these three first</h3>
                  </div>
                  <button className="btn btn-ghost btn-sm" onClick={() => go('gaps')}>All gaps <Icon name="arrowRight" size={13} /></button>
                </div>
                <div className="col gap-12">
                  {analysis.gaps.slice(0, 3).map((g, i) => (
                    <div key={g.id}>
                      <div className="row-between" style={{ marginBottom: 6 }}>
                        <div className="row gap-8">
                          <span className="gap-rank">{i + 1}</span>
                          <span style={{ fontSize: 13.5, fontWeight: 600 }}>{g.name}</span>
                        </div>
                        <span className="tiny mono" style={{ color: 'var(--violet-soft)' }}>priority {g.priority.toFixed(2)}</span>
                      </div>
                      <LevelBar current={g.current} required={g.required} />
                      <div className="row-between" style={{ marginTop: 5 }}>
                        <span className="tiny muted">{g.currentLabel} → {g.requiredLabel}</span>
                        <span className="tiny muted">{g.hours}h · {g.resources.length} resources</span>
                      </div>
                    </div>
                  ))}
                  {analysis.gaps.length === 0 && <div className="empty-dashed">No blocking gaps — move to proof work.</div>}
                </div>
              </div>

              <div className="card">
                <div className="eyebrow" style={{ marginBottom: 10 }}>What already works</div>
                <div className="row gap-6 wrap-flex">
                  {analysis.strengths.length ? analysis.strengths.map((s) => (
                    <span key={s.id} className="badge badge-good"><Icon name="check" size={11} /> {s.name}</span>
                  )) : <span className="small muted">No requirement is fully met yet — that is normal at the start.</span>}
                </div>
                {analysis.near.length > 0 && (
                  <>
                    <div className="divider" />
                    <div className="tiny muted" style={{ marginBottom: 8 }}>Nearly there — small push closes these</div>
                    <div className="row gap-6 wrap-flex">
                      {analysis.near.map((s) => <span key={s.id} className="badge badge-warn">{s.name} · {s.gapLabel}</span>)}
                    </div>
                  </>
                )}
                {analysis.transferable.length > 0 && (
                  <>
                    <div className="divider" />
                    <div className="tiny muted" style={{ marginBottom: 8 }}>Transferable from outside this rubric</div>
                    <div className="row gap-6 wrap-flex">
                      {analysis.transferable.slice(0, 6).map((s) => <span key={s.id} className="badge badge-neutral">{s.name}</span>)}
                    </div>
                  </>
                )}
              </div>
            </div>
          </div>

          {/* replan */}
          <div className="card" style={{ marginTop: 18 }}>
            <div className="row-between" style={{ marginBottom: 16, flexWrap: 'wrap', gap: 12 }}>
              <div>
                <div className="eyebrow" style={{ marginBottom: 4 }}>What-if</div>
                <h3 style={{ fontSize: 17 }}>Change your constraints and re-run the agent</h3>
              </div>
              <button className="btn btn-lime btn-sm" disabled={hours === profile.hoursPerWeek && weeks === profile.weeks}
                onClick={() => onReplan({ ...profile, hoursPerWeek: hours, weeks })}>
                <Icon name="refresh" size={14} /> Re-plan with these
              </button>
            </div>
            <div className="grid-2" style={{ gap: 24 }}>
              <div>
                <div className="row-between"><span className="label" style={{ marginBottom: 0 }}>Hours per week</span><span className="slider-val">{hours} h</span></div>
                <div className="slider-row" style={{ marginTop: 10 }}>
                  <input type="range" min="2" max="40" value={hours} style={{ '--pct': `${((hours - 2) / 38) * 100}%` }}
                    onChange={(e) => setHours(Number(e.target.value))} />
                </div>
              </div>
              <div>
                <div className="row-between"><span className="label" style={{ marginBottom: 0 }}>Timeline</span><span className="slider-val">{weeks} weeks</span></div>
                <div className="slider-row" style={{ marginTop: 10 }}>
                  <input type="range" min="2" max="52" value={weeks} style={{ '--pct': `${((weeks - 2) / 50) * 100}%` }}
                    onChange={(e) => setWeeks(Number(e.target.value))} />
                </div>
              </div>
            </div>
          </div>
        </Section>

        {/* ---------------------------------------------------------------- gaps */}
        <Section id="gaps">
          <SectionHead
            eyebrow="Skill gap analysis"
            title={`${analysis.gaps.length} gaps, ranked by leverage`}
            sub="Priority = gap size × role weight × market demand. Nothing is hidden: every row shows its level, the bar, the evidence and the reason."
            right={
              <div className="row gap-6">
                <button className={`btn btn-sm ${gapFilter === 'all' ? 'btn-primary' : 'btn-ghost'}`} onClick={() => setGapFilter('all')}>All {analysis.rows.length}</button>
                <button className={`btn btn-sm ${gapFilter === 'gaps' ? 'btn-primary' : 'btn-ghost'}`} onClick={() => setGapFilter('gaps')}>Gaps only {analysis.gaps.length}</button>
              </div>
            }
          />
          <div className="gap-list">
            {sorted.map((g, i) => (
              <div className="gap-card" key={g.id}>
                <div className="gap-head">
                  <span className="gap-rank">{gapFilter === 'gaps' ? i + 1 : (analysis.gaps.findIndex((x) => x.id === g.id) + 1) || '✓'}</span>
                  <div style={{ minWidth: 160 }}>
                    <div className="gap-name">{g.name}</div>
                    <div className="gap-cat">{g.category} · stage {g.stage}</div>
                  </div>
                  <div className="row gap-6 wrap-flex" style={{ marginLeft: 'auto' }}>
                    <span className="badge badge-neutral">demand <DemandDots value={g.demand} /></span>
                    <Badge tone={g.status === 'gap' ? 'bad' : g.status === 'near' ? 'warn' : 'good'}>
                      {g.status === 'gap' ? 'gap' : g.status === 'near' ? 'nearly there' : 'strength'}
                    </Badge>
                    <Badge tone={g.confidence === 'high' ? 'good' : g.confidence === 'medium' ? 'warn' : 'bad'}>
                      {g.evidence}
                    </Badge>
                  </div>
                </div>
                <div className="gap-body">
                  <div className="row-between" style={{ marginBottom: 6 }}>
                    <span className="tiny muted">{g.currentLabel} → {g.requiredLabel}</span>
                    <span className="tiny mono" style={{ color: 'var(--violet-soft)' }}>
                      weight {g.weight.toFixed(1)} · gap {g.gapLabel} · {g.hours}h
                    </span>
                  </div>
                  <LevelBar current={g.current} required={g.required} height={8} />
                  <p className="gap-reason">{g.reason}</p>
                  <div className="gap-res">
                    {g.resources.map((r) => (
                      <a key={r.title} className="res-link" href={r.url} target="_blank" rel="noreferrer">
                        <Icon name="book" size={11} /> {r.title}
                        <span className="muted" style={{ fontSize: 10.5 }}>{r.hours}h</span>
                        {r.free && <span className="free">free</span>}
                      </a>
                    ))}
                  </div>
                </div>
              </div>
            ))}
            {sorted.length === 0 && <div className="empty-dashed">No gaps in this filter.</div>}
          </div>
        </Section>

        {/* ------------------------------------------------------------- roadmap */}
        <Section id="roadmap">
          <SectionHead
            eyebrow="Week-by-week roadmap"
            title={`${roadmap.totalWeeks} weeks, ${roadmap.phases.length} phases, ${roadmap.totalHours} hours`}
            sub={`Allocated proportionally to gap effort and fitted to your ${p.hoursPerWeek} h/week. Prerequisites are ordered before the things that depend on them.`}
            right={<Badge tone={feas.tone}><Icon name="clock" size={11} /> {analysis.requiredWeeks} weeks of work vs {p.weeks} available</Badge>}
          />

          <div className="card" style={{ marginBottom: 20 }}>
            <div className="row-between" style={{ flexWrap: 'wrap', gap: 16 }}>
              <div>
                <div className="eyebrow" style={{ marginBottom: 4 }}>Cadence</div>
                <h3 style={{ fontSize: 17 }}>{roadmap.cadence.sessionsPerWeek} sessions × {roadmap.cadence.sessionLength}h per week</h3>
              </div>
              <div className="row gap-6 wrap-flex">
                {roadmap.cadence.split.map((s, i) => (
                  <span key={s.activity} className="badge badge-neutral">{s.activity} · {s.hours}h</span>
                ))}
              </div>
            </div>
            <div className="split-bar" style={{ marginTop: 16 }}>
              {roadmap.cadence.split.map((s, i) => {
                const total = roadmap.cadence.split.reduce((a, x) => a + x.hours, 0) || 1
                const colors = ['#7c5cff', '#22d3ee', '#a3e635', '#f472b6']
                return <i key={s.activity} style={{ width: `${(s.hours / total) * 100}%`, background: colors[i % colors.length] }} />
              })}
            </div>
            <div className="note info" style={{ marginTop: 14 }}>
              <Icon name="info" size={14} /> {roadmap.cadence.rule}
            </div>
          </div>

          <div className="grid-2" style={{ alignItems: 'start', gap: 24 }}>
            <div className="timeline">
              {roadmap.phases.map((ph) => (
                <div className="phase" key={ph.id}>
                  <div className="phase-card">
                    <div className="phase-top">
                      <div>
                        <div className="phase-title">
                          {ph.title}
                          <span className="badge badge-violet" style={{ fontSize: 10 }}>phase {ph.index + 1}</span>
                        </div>
                        <div className="phase-sub">{ph.subtitle}</div>
                      </div>
                      <div className="phase-weeks">wk {ph.startWeek}–{ph.endWeek} · {ph.hours}h</div>
                    </div>

                    <div className="phase-skills">
                      {ph.skills.map((s) => (
                        <div className="phase-skill" key={s.id}>
                          <span className="nm">{s.name}</span>
                          <span className="arrow">·</span>
                          <span className="muted" style={{ fontSize: 11.5 }}>{s.from} → {s.to}</span>
                          <span className="hrs">{s.hours}h</span>
                        </div>
                      ))}
                    </div>

                    {ph.objectives?.length > 0 && (
                      <ul className="objectives">
                        {ph.objectives.map((o, i) => <li key={i}>{o}</li>)}
                      </ul>
                    )}

                    <div className="project-box">
                      <div className="k">Portfolio artefact</div>
                      <div className="t">{ph.project?.title}</div>
                    </div>

                    <div className="row-between" style={{ marginTop: 12, flexWrap: 'wrap', gap: 8 }}>
                      <span className="tiny muted"><Icon name="target" size={11} /> {ph.milestone}</span>
                      <span className="tiny muted">{ph.startDate} → {ph.endDate}</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            <div className="col gap-16">
              <div className="card">
                <div className="eyebrow" style={{ marginBottom: 10 }}>Start this week</div>
                <div className="checklist">
                  {roadmap.firstWeek.map((a, i) => (
                    <div className="check-item" key={i}>
                      <span className="box"><Icon name="check" size={10} strokeWidth={3} /></span>
                      <span>{a}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="card">
                <div className="eyebrow" style={{ marginBottom: 10 }}>Proof plan</div>
                <div className="col gap-12">
                  {roadmap.proofPlan.map((x, i) => (
                    <div key={i}>
                      <div className="row gap-8" style={{ alignItems: 'flex-start' }}>
                        <span className="gap-rank" style={{ flexShrink: 0 }}>{i + 1}</span>
                        <div>
                          <div style={{ fontSize: 12.5, color: 'var(--text-soft)', lineHeight: 1.5 }}>{x.artifact}</div>
                          <div className="tiny muted" style={{ marginTop: 3 }}>{x.signal} · {x.when}</div>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="card">
                <div className="eyebrow" style={{ marginBottom: 10 }}>Interview drills</div>
                {['technical', 'portfolio', 'behavioural'].map((k) => (
                  <div key={k} style={{ marginBottom: 12 }}>
                    <div className="tiny" style={{ textTransform: 'uppercase', letterSpacing: '.1em', color: 'var(--violet-soft)', fontWeight: 600, marginBottom: 4 }}>{k}</div>
                    {roadmap.interviewPlan[k].map((q, i) => (
                      <div key={i} className="note"><Icon name="arrowRight" size={12} /> {q}</div>
                    ))}
                  </div>
                ))}
                <div className="divider" />
                <div className="tiny muted" style={{ marginBottom: 6 }}>Ask them</div>
                {roadmap.interviewPlan.questionsToAsk.map((q, i) => (
                  <div key={i} className="note"><Icon name="message" size={12} /> {q}</div>
                ))}
              </div>
            </div>
          </div>
        </Section>

        {/* --------------------------------------------------------------- video */}
        <Section id="video">
          <SectionHead
            eyebrow="AI video brief"
            title="Your plan, narrated"
            sub="Generated from your own numbers. Play it with browser narration, read the captions, or export the script. No paid video API is required."
            right={<Badge tone="violet"><Icon name="video" size={11} /> {video.scenes.length} scenes · {video.totalDuration}s</Badge>}
          />
          <VideoPlayer video={video} profile={p} />
        </Section>

        {/* --------------------------------------------------------- explainability */}
        <Section id="explain">
          <SectionHead
            eyebrow="Explainability"
            title="The arithmetic behind every number"
            sub="If you disagree with the plan, this is where you find the assumption to challenge."
            right={<Confidence level={explainability.confidence} />}
          />

          <div className="card" style={{ marginBottom: 16 }}>
            <div className="eyebrow" style={{ marginBottom: 8 }}>The formula</div>
            <div className="formula">{explainability.formula}</div>
            <p className="small soft" style={{ marginTop: 12, lineHeight: 1.65 }}>{explainability.plainEnglish}</p>
          </div>

          <div className="grid-2" style={{ alignItems: 'start' }}>
            <div className="card">
              <div className="eyebrow" style={{ marginBottom: 12 }}>Weight table</div>
              <div style={{ overflowX: 'auto' }}>
                <table className="weights">
                  <thead>
                    <tr><th>Skill</th><th>Weight</th><th>You</th><th>Bar</th><th>Attainment</th></tr>
                  </thead>
                  <tbody>
                    {explainability.weights.map((w) => (
                      <tr key={w.skill}>
                        <td style={{ fontWeight: 500 }}>{w.skill}</td>
                        <td className="num">{w.weight.toFixed(1)}</td>
                        <td className="muted">{w.current}</td>
                        <td className="muted">{w.required}</td>
                        <td>
                          <div className="row gap-8">
                            <div className="mini-bar" style={{ flex: 1 }}><i style={{ width: `${w.attainment}%` }} /></div>
                            <span className="num" style={{ color: 'var(--muted)' }}>{w.attainment}%</span>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="col gap-16">
              <div className="card">
                <div className="eyebrow" style={{ marginBottom: 10 }}>Evidence used</div>
                {explainability.evidence.map((e, i) => (
                  <div key={i} style={{ marginBottom: 10 }}>
                    <div style={{ fontSize: 12.5, fontWeight: 600 }}>{e.source}</div>
                    <div className="tiny muted">{e.usedFor} · {e.reliability}</div>
                  </div>
                ))}
              </div>

              <div className="card">
                <div className="eyebrow" style={{ marginBottom: 10 }}>Assumptions</div>
                <div className="note-list">
                  {explainability.assumptions.map((a, i) => <div className="note" key={i}><Icon name="info" size={13} /> {a}</div>)}
                </div>
              </div>
            </div>
          </div>

          <div className="grid-2" style={{ marginTop: 16, alignItems: 'start' }}>
            <div className="card">
              <div className="eyebrow" style={{ marginBottom: 10 }}>Limitations</div>
              <div className="note-list">
                {explainability.limitations.map((a, i) => <div className="note warn" key={i}><Icon name="alert" size={13} /> {a}</div>)}
              </div>
            </div>
            <div className="card">
              <div className="eyebrow" style={{ marginBottom: 10 }}>Responsible guidance</div>
              <div className="note-list">
                {explainability.responsible.map((a, i) => <div className="note good" key={i}><Icon name="shield" size={13} /> {a}</div>)}
              </div>
              <div className="divider" />
              <div className="tiny muted" style={{ lineHeight: 1.6 }}>{explainability.confidenceNote}</div>
            </div>
          </div>
        </Section>

        {/* ----------------------------------------------------------------- ask */}
        <Section id="ask">
          <SectionHead
            eyebrow="Ask the agent"
            title="Interrogate the plan"
            sub="Answers are routed over your own analysis and roadmap, with citations. It will refuse questions it cannot ground — including salary predictions."
          />
          <Chat profile={p} data={data} />
        </Section>

        <div className="card" style={{ marginTop: 8, textAlign: 'center' }}>
          <div className="eyebrow">End of plan</div>
          <h3 style={{ fontSize: 20, marginBottom: 8 }}>Change one input, get a different plan</h3>
          <p className="small muted" style={{ maxWidth: 520, margin: '0 auto 18px' }}>
            The engine is deterministic: same inputs, same output. Add a project, raise a level or cut
            your hours and watch the score, phases and video change.
          </p>
          <div className="row gap-10" style={{ justifyContent: 'center', flexWrap: 'wrap' }}>
            <button className="btn btn-primary" onClick={onStartOver}><Icon name="refresh" size={15} /> Edit my profile</button>
            <button className="btn btn-ghost" onClick={exportJson}><Icon name="download" size={15} /> Export plan JSON</button>
          </div>
        </div>
      </div>
    </main>
  )
}

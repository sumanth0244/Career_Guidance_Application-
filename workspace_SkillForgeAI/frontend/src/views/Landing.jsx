import React from 'react'
import { Icon, Logo, ScoreRing, Radar, Badge } from '../components/ui.jsx'

const PREVIEW_ROWS = [
  { id: 'sql', name: 'SQL', current: 0.35, required: 0.9, weight: 1 },
  { id: 'stats', name: 'Statistics', current: 0.0, required: 0.9, weight: 1 },
  { id: 'python', name: 'Python', current: 0.65, required: 0.9, weight: 1 },
  { id: 'pandas', name: 'pandas', current: 0.65, required: 0.9, weight: 0.9 },
  { id: 'ml', name: 'Classical ML', current: 0.2, required: 0.9, weight: 0.9 },
  { id: 'viz', name: 'Visualisation', current: 0.8, required: 0.65, weight: 0.6 },
  { id: 'comms', name: 'Communication', current: 0.9, required: 0.65, weight: 0.5 },
  { id: 'mlops', name: 'MLOps', current: 0.0, required: 0.65, weight: 0.6 },
]

const STEPS = [
  {
    icon: 'user',
    title: 'You describe your evidence',
    body: 'Skills with honest levels, certifications, projects, target role and the hours you can actually give. Two minutes, no CV upload.',
  },
  {
    icon: 'cpu',
    title: 'The agent plans and scores',
    body: 'It retrieves the role rubric, weights each requirement, caps attainment at the bar, and ranks gaps by leverage — not by vibes.',
  },
  {
    icon: 'video',
    title: 'You get a video brief',
    body: 'A seven-scene AI video with narration and captions explains where you stand, what to fix first and why. Watch it, export the script.',
  },
  {
    icon: 'route',
    title: 'You follow a dated roadmap',
    body: 'Phases, weekly hours, real free resources, portfolio artefacts and interview drills — with a critic pass that flags an unrealistic timeline.',
  },
]

const FEATURES = [
  { icon: 'gauge', title: 'Weighted readiness, not a quiz score', body: 'Every requirement carries a weight. Your attainment is capped at the required level, so hoarding beginner skills cannot inflate the number.' },
  { icon: 'target', title: 'Gap priority with a formula', body: 'priority = gap × weight × (0.6 + 0.08 × demand). You can see the arithmetic behind every ranking.' },
  { icon: 'shield', title: 'Evidence-based confidence', body: 'Self-reported skills, certifications, projects and work experience are tracked separately. Low evidence lowers confidence, not your score.' },
  { icon: 'calendar', title: 'Feasibility critic', body: 'If your timeline cannot hold the work, the agent says so and reprioritises instead of pretending 40 hours fit into 8.' },
  { icon: 'lock', title: 'Local-first and private', body: 'No account, no database. Your profile is processed in memory and never persisted by the server.' },
  { icon: 'message', title: 'Grounded chat, with refusals', body: 'Ask why a skill is ranked first and get an answer citing your own data. Ask for a salary prediction and it declines.' },
]

const JUDGE = [
  { title: 'Personalisation', body: 'The plan is generated from your exact skill vector, certifications, weekly hours and target role. Change one input and every score, phase and video line changes.' },
  { title: 'Practical value', body: 'Real dated weeks, named free resources, portfolio artefacts and interview drills. The output is a plan you can start on Monday, not a mood board.' },
  { title: 'Responsible & explainable', body: 'A visible formula, a weights table, stated assumptions, limitations and a confidence level. The agent refuses salary guarantees and flags thin evidence.' },
]

export default function Landing({ onStart, onDemo }) {
  return (
    <main>
      <section className="hero">
        <div className="wrap hero-grid">
          <div>
            <div className="hero-pill">
              <b>TECHSEIGE</b> Explainable career agent · 24h build
            </div>
            <h1>
              Your skills in.<br />
              <span className="grad-text">A plan you can defend.</span>
            </h1>
            <p className="hero-sub">
              SkillForge AI reads your skills, certifications and constraints, then produces a weighted
              skill-gap analysis, a week-by-week roadmap and a narrated AI video brief — with every
              number traceable to a formula you can inspect.
            </p>
            <div className="hero-cta">
              <button className="btn btn-primary btn-lg" onClick={onStart}>
                <Icon name="spark" size={17} /> Build my roadmap
              </button>
              <button className="btn btn-ghost btn-lg" onClick={onDemo}>
                <Icon name="play" size={16} /> Run the sample profile
              </button>
            </div>
            <div className="hero-note">
              <Icon name="lock" size={13} /> No sign-up · runs locally · your data is never stored
            </div>
          </div>

          <div className="hero-visual">
            <div className="hero-card">
              <div className="row-between" style={{ marginBottom: 18 }}>
                <div className="row gap-8">
                  <span className="badge badge-violet"><Icon name="user" size={11} /> Aarav M.</span>
                  <span className="badge badge-neutral">Data Scientist</span>
                </div>
                <Badge tone="good"><Icon name="check" size={11} /> analysed</Badge>
              </div>
              <div className="row gap-16" style={{ alignItems: 'center' }}>
                <ScoreRing value={46} size={132} stroke={11} />
                <div style={{ flex: 1 }}>
                  <div className="tiny muted" style={{ textTransform: 'uppercase', letterSpacing: '.12em', marginBottom: 8 }}>Projected after plan</div>
                  <div style={{ fontFamily: 'var(--display)', fontSize: 30, fontWeight: 700, letterSpacing: '-.03em' }}>92<span style={{ fontSize: 14, color: 'var(--muted)' }}>/100</span></div>
                  <div className="row gap-6" style={{ marginTop: 10, flexWrap: 'wrap' }}>
                    <span className="badge badge-cyan">8 gaps</span>
                    <span className="badge badge-lime">325 h</span>
                    <span className="badge badge-warn">12 weeks</span>
                  </div>
                </div>
              </div>
              <div style={{ marginTop: 14 }}>
                <Radar rows={PREVIEW_ROWS} size={250} />
              </div>
              <div className="row-between" style={{ marginTop: 6, paddingTop: 14, borderTop: '1px solid var(--line)' }}>
                <div className="tiny muted">Top gap · Classical ML</div>
                <div className="tiny" style={{ color: 'var(--violet-soft)', fontWeight: 600 }}>priority 0.81</div>
              </div>
            </div>
            <div className="hero-float a">
              <div className="row gap-8"><Icon name="video" size={14} /><span style={{ fontWeight: 600 }}>AI video brief</span></div>
              <div className="tiny muted" style={{ marginTop: 3 }}>7 scenes · 2 min · narrated</div>
            </div>
            <div className="hero-float b">
              <div className="row gap-8"><Icon name="shield" size={14} /><span style={{ fontWeight: 600 }}>Explainable</span></div>
              <div className="tiny muted" style={{ marginTop: 3 }}>formula + weights shown</div>
            </div>
          </div>
        </div>

        <div className="wrap trust">
          <span>Built for</span>
          <span style={{ color: 'var(--text-soft)' }}>TECHSEIGE · 24-hour hackathon</span>
          <span style={{ color: 'var(--text-soft)' }}>React + FastAPI</span>
          <span style={{ color: 'var(--text-soft)' }}>Deterministic engine</span>
          <span style={{ color: 'var(--text-soft)' }}>Zero API keys required</span>
        </div>
      </section>

      <section className="section" id="how">
        <div className="wrap">
          <div className="section-head">
            <div>
              <div className="eyebrow">How it works</div>
              <h2>An agent loop, not a prompt wrapper</h2>
              <p>
                The run is decomposed into explicit steps — parse, retrieve, score, schedule, generate,
                critique — and you watch each one happen. That trace is the product.
              </p>
            </div>
          </div>
          <div className="grid-4">
            {STEPS.map((s, i) => (
              <div className="step-card" key={s.title}>
                <div className="step-num">STEP {String(i + 1).padStart(2, '0')}</div>
                <div className="step-icon"><Icon name={s.icon} size={19} /></div>
                <h3>{s.title}</h3>
                <p>{s.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="section" id="features" style={{ paddingTop: 0 }}>
        <div className="wrap">
          <div className="section-head">
            <div>
              <div className="eyebrow">Capabilities</div>
              <h2>What makes the guidance trustworthy</h2>
              <p>Six design decisions that separate a career agent from a horoscope generator.</p>
            </div>
          </div>
          <div className="grid-3">
            {FEATURES.map((f) => (
              <div className="feature" key={f.title}>
                <div className="feature-icon"><Icon name={f.icon} size={20} /></div>
                <h3>{f.title}</h3>
                <p>{f.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="section" id="responsible" style={{ paddingTop: 0 }}>
        <div className="wrap">
          <div className="card" style={{ padding: 34 }}>
            <div className="row-between" style={{ alignItems: 'flex-start', flexWrap: 'wrap', gap: 30 }}>
              <div style={{ maxWidth: 380 }}>
                <div className="eyebrow">Judging criteria</div>
                <h2 style={{ fontSize: 30 }}>Mapped to what TECHSEIGE scores</h2>
                <p className="muted" style={{ marginTop: 12, fontSize: 14 }}>
                  The brief asked for personalisation, practical value, and responsible, explainable
                  guidance. Each one is a visible surface in the product, not a claim in a slide.
                </p>
                <button className="btn btn-primary" style={{ marginTop: 22 }} onClick={onStart}>
                  Try it with your own profile <Icon name="arrowRight" size={15} />
                </button>
              </div>
              <div style={{ flex: 1, minWidth: 300, display: 'flex', flexDirection: 'column', gap: 20 }}>
                {JUDGE.map((j) => (
                  <div className="judge-card" key={j.title}>
                    <h3>{j.title}</h3>
                    <p>{j.body}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="section" style={{ paddingTop: 0 }}>
        <div className="wrap">
          <div className="cta-band">
            <div className="eyebrow">Two minutes</div>
            <h2>Find out what is actually between you and the role</h2>
            <p>No account. No upload. Just your skills, your target and the hours you can give.</p>
            <div className="row gap-12" style={{ justifyContent: 'center', flexWrap: 'wrap' }}>
              <button className="btn btn-primary btn-lg" onClick={onStart}>
                <Icon name="spark" size={17} /> Build my roadmap
              </button>
              <button className="btn btn-ghost btn-lg" onClick={onDemo}>
                <Icon name="play" size={16} /> See the sample
              </button>
            </div>
          </div>
        </div>
      </section>

      <footer className="footer">
        <div className="wrap footer-inner">
          <Logo />
          <span>SkillForge AI · TECHSEIGE 24h build · deterministic engine v1</span>
          <span className="row gap-6"><Icon name="lock" size={12} /> local-first</span>
        </div>
      </footer>
    </main>
  )
}

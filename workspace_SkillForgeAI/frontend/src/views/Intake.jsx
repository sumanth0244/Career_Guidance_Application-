import React from 'react'
import { getRoles, getSkills } from '../api.js'
import { Icon, Badge } from '../components/ui.jsx'

const LEVELS = [
  { id: 'none', label: 'Not yet' },
  { id: 'beginner', label: 'Beginner' },
  { id: 'intermediate', label: 'Intermediate' },
  { id: 'advanced', label: 'Advanced' },
  { id: 'expert', label: 'Expert' },
]

const EXPERIENCE = [
  { id: 'student', label: 'Student' },
  { id: '0-1', label: '0–1 years' },
  { id: '1-3', label: '1–3 years' },
  { id: '3-5', label: '3–5 years' },
  { id: '5+', label: '5+ years' },
]

const STYLES = [
  { id: 'video', label: 'Video-first' },
  { id: 'reading', label: 'Reading & docs' },
  { id: 'projects', label: 'Project-first' },
  { id: 'mixed', label: 'Mixed' },
]

const CERT_SUGGESTIONS = [
  'Google Data Analytics',
  'Google Advanced Data Analytics',
  'AWS Certified Cloud Practitioner',
  'AWS Certified Solutions Architect',
  'Microsoft Azure Fundamentals',
  'Azure AI Engineer Associate',
  'Meta Front-End Developer',
  'Meta Back-End Developer',
  'IBM Data Science',
  'CompTIA Security+',
  'Certified Ethical Hacker (CEH)',
  'Cisco CCNA',
  'Certified Scrum Product Owner',
  'Google UX Design',
  'TensorFlow Developer Certificate',
  'Databricks Certified Associate',
]

export default function Intake({ initial, onRun, onRunIntelligence, onBack, onDemo, busy, student, existingProfileId, onOpenExistingProfile }) {
  const [roles, setRoles] = React.useState([])
  const [skills, setSkills] = React.useState([])
  const [form, setForm] = React.useState(initial)
  const [query, setQuery] = React.useState('')
  const [focus, setFocus] = React.useState(false)
  const [active, setActive] = React.useState(0)
  const [certInput, setCertInput] = React.useState('')
  const [resumeFile, setResumeFile] = React.useState(null)
  const [linkedinFile, setLinkedinFile] = React.useState(null)
  const [linkedinDataText, setLinkedinDataText] = React.useState('')
  const [err, setErr] = React.useState('')

  const readFileBase64 = (file) =>
    new Promise((resolve, reject) => {
      const reader = new FileReader()
      reader.onload = () => resolve(String(reader.result || '').split(',')[1] || '')
      reader.onerror = reject
      reader.readAsDataURL(file)
    })

  const handleResumeUpload = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setErr('Resume must be a PDF file.')
      return
    }
    const base64 = await readFileBase64(file)
    setResumeFile({ name: file.name, base64 })
    setErr('')
  }

  const handleLinkedInFileUpload = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    if (!/\.(json|csv|zip)$/i.test(file.name)) {
      setErr('LinkedIn export must be .json, .csv, or .zip.')
      return
    }
    const base64 = await readFileBase64(file)
    setLinkedinFile({ name: file.name, base64 })
    setErr('')
  }

  const runIntelligence = () => {
    const hasGithub = Boolean((form.github || '').trim())
    const hasLinkedin = Boolean((form.linkedin || '').trim() || linkedinFile || linkedinDataText.trim())
    const hasResume = Boolean(resumeFile)
    if (!hasGithub && !hasLinkedin && !hasResume) {
      setErr('Provide a Resume PDF, GitHub username/URL, or LinkedIn URL/export to run Multi-Agent Student Intelligence.')
      return
    }
    setErr('')
    const ghRaw = (form.github || '').trim()
    const ghUrl = ghRaw
      ? (ghRaw.startsWith('http') ? ghRaw : `https://github.com/${ghRaw.replace(/^@/, '')}`)
      : undefined
    const liRaw = (form.linkedin || '').trim()
    const liUrl = liRaw
      ? (liRaw.startsWith('http') ? liRaw : `https://www.linkedin.com/in/${liRaw}`)
      : undefined
    onRunIntelligence({
      formOverrides: {
        role: form.role,
        hoursPerWeek: form.hoursPerWeek,
        weeks: form.weeks,
        learningStyle: form.learningStyle,
        goal: form.goal,
      },
      payload: {
        github_username: githubHandle || undefined,
        github_url: ghUrl,
        linkedin_url: liUrl,
        linkedin_data: linkedinDataText.trim() || undefined,
        linkedin_file_base64: linkedinFile?.base64,
        linkedin_file_name: linkedinFile?.name,
        resume_file_base64: resumeFile?.base64,
        resume_file_name: resumeFile?.name,
      },
    })
  }

  React.useEffect(() => { getRoles().then(setRoles).catch(() => {}) }, [])
  React.useEffect(() => { getSkills().then(setSkills).catch(() => {}) }, [])

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }))

  const roleMeta = roles.find((r) => r.id === form.role)

  const suggestions = React.useMemo(() => {
    const q = query.trim().toLowerCase()
    const chosen = new Set(form.skills.map((s) => s.id))
    let pool = skills.filter((s) => !chosen.has(s.id))
    if (roleMeta) {
      const core = new Set(roleMeta.skills.map((s) => s.id))
      pool = [...pool].sort((a, b) => (core.has(b.id) ? 1 : 0) - (core.has(a.id) ? 1 : 0))
    }
    if (!q) return pool.slice(0, 8)
    return pool.filter((s) =>
      s.name.toLowerCase().includes(q) || (s.aliases || []).some((a) => a.toLowerCase().includes(q)),
    ).slice(0, 8)
  }, [query, skills, form.skills, roleMeta])

  const addSkill = (s) => {
    if (form.skills.some((x) => x.id === s.id)) return
    set('skills', [...form.skills, { id: s.id, name: s.name, level: 'beginner', evidence: 'self-reported' }])
    setQuery('')
    setActive(0)
  }

  const addTypedSkill = () => {
    const q = query.trim()
    if (!q) return
    if (suggestions[active]) { addSkill(suggestions[active]); return }
    const exact = skills.find((s) => s.name.toLowerCase() === q.toLowerCase())
    if (exact) { addSkill(exact); return }
    set('skills', [...form.skills, { name: q, level: 'beginner', evidence: 'self-reported' }])
    setQuery('')
  }

  const removeSkill = (i) => set('skills', form.skills.filter((_, idx) => idx !== i))
  const setLevel = (i, level) => set('skills', form.skills.map((s, idx) => (idx === i ? { ...s, level } : s)))

  const addCert = (c) => {
    const v = (c || certInput).trim()
    if (!v) return
    if (!form.certifications.includes(v)) set('certifications', [...form.certifications, v])
    setCertInput('')
  }
  const removeCert = (c) => set('certifications', form.certifications.filter((x) => x !== c))

  const completeness = React.useMemo(() => {
    let n = 0
    if (form.name.trim()) n += 1
    if (form.role) n += 1
    if (form.skills.length >= 3) n += 1
    if (form.skills.length >= 6) n += 1
    if (form.certifications.length) n += 1
    if (form.goal.trim()) n += 1
    if ((form.github || '').trim() || (form.linkedin || '').trim()) n += 1
    return Math.round((n / 7) * 100)
  }, [form])

  const githubHandle = React.useMemo(() => {
    const v = (form.github || '').trim()
    if (!v) return ''
    const m = v.replace(/^https?:\/\//i, '').replace(/^www\./i, '')
    if (/github\.com/i.test(m)) return m.split(/github\.com/i)[1].replace(/^\/+/, '').split(/[/?#]/)[0]
    return m.split('/')[0]
  }, [form.github])

  const linkedinHandle = React.useMemo(() => {
    const v = (form.linkedin || '').trim()
    if (!v) return ''
    const m = v.split(/linkedin\.com/i)[1]
    if (m) {
      const parts = m.replace(/^\/+/, '').split(/[/?#]/)
      return parts[0] === 'in' ? parts[1] || '' : parts[0] || ''
    }
    return v
  }, [form.linkedin])

  const submit = () => {
    if (!form.name.trim()) { setErr('Add a name so the video brief can address you.'); return }
    if (form.skills.length < 1) { setErr('Add at least one skill — even “not yet” counts as evidence of where you are.'); return }
    setErr('')
    onRun({
      ...form,
      name: form.name.trim(),
      linkedinConnections: form.linkedinConnections === '' || form.linkedinConnections === null ? null : Number(form.linkedinConnections),
      linkedinPosts: form.linkedinPosts === '' || form.linkedinPosts === null ? null : Number(form.linkedinPosts),
      skills: form.skills.map((s) => ({ id: s.id, name: s.name, level: s.level, evidence: s.evidence || 'self-reported' })),
    })
  }

  return (
    <main className="intake">
      <div className="wrap">
        <div className="intake-head">
          <button className="btn btn-ghost btn-sm" onClick={onBack} style={{ marginBottom: 18 }}>
            <Icon name="arrowLeft" size={14} /> Back
          </button>
          <div className="eyebrow">Intake</div>
          <h1>Tell the agent what you can actually evidence</h1>
          <p>
            Be honest about levels — the plan is only as useful as the input. Certifications count as
            coverage, not proof of depth, and the agent will say so.
          </p>
        </div>

        <div className="intake-grid">
          <div>
            {/* 1 — target */}
            <section className="form-section">
              <div className="form-section-head">
                <div className="form-step">1</div>
                <div>
                  <h3>Who you are and where you are going</h3>
                  <p>The target role sets the rubric every skill is measured against.</p>
                </div>
              </div>
              <div className="grid-2" style={{ gap: 12 }}>
                <div className="field">
                  <label className="label" htmlFor="name">Your name</label>
                  <input id="name" className="input" placeholder="e.g. Aarav Mehta" value={form.name}
                    onChange={(e) => set('name', e.target.value)} />
                </div>
                <div className="field">
                  <label className="label" htmlFor="exp">Experience</label>
                  <select id="exp" className="select" value={form.experience} onChange={(e) => set('experience', e.target.value)}>
                    {EXPERIENCE.map((x) => <option key={x.id} value={x.id}>{x.label}</option>)}
                  </select>
                </div>
              </div>
              <div className="field">
                <span className="label">Target role</span>
                <div className="role-grid">
                  {(roles.length ? roles : FALLBACK_ROLES).map((r) => (
                    <button key={r.id} type="button"
                      className={`role-opt ${form.role === r.id ? 'on' : ''}`}
                      onClick={() => set('role', r.id)}>
                      <span className="role-opt-icon"><Icon name={r.icon || 'briefcase'} size={17} /></span>
                      <span>
                        <span className="role-opt-title" style={{ display: 'block' }}>{r.title}</span>
                        <span className="role-opt-sub" style={{ display: 'block' }}>{r.summary}</span>
                      </span>
                    </button>
                  ))}
                </div>
              </div>
              <div className="field" style={{ marginTop: 14 }}>
                <label className="label" htmlFor="goal">What does success look like in 3 months? <span className="muted" style={{ fontWeight: 400 }}>(optional)</span></label>
                <input id="goal" className="input" placeholder="e.g. land a junior data-science internship with a portfolio of 2 projects"
                  value={form.goal} onChange={(e) => set('goal', e.target.value)} />
              </div>
            </section>

            {/* 2 — skills */}
            <section className="form-section">
              <div className="form-section-head">
                <div className="form-step">2</div>
                <div>
                  <h3>Your skills</h3>
                  <p>Add what you have touched. “Not yet” is a valid level and helps the agent prioritise.</p>
                </div>
              </div>
              <div className="skill-picker">
                <label className="label" htmlFor="skillq">Add a skill</label>
                <input
                  id="skillq" className="input" autoComplete="off"
                  placeholder="Search 70+ skills — e.g. SQL, React, statistics…"
                  value={query}
                  onChange={(e) => { setQuery(e.target.value); setActive(0) }}
                  onFocus={() => setFocus(true)}
                  onBlur={() => setTimeout(() => setFocus(false), 130)}
                  onKeyDown={(e) => {
                    if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => Math.min(a + 1, suggestions.length - 1)) }
                    if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)) }
                    if (e.key === 'Enter') { e.preventDefault(); addTypedSkill() }
                    if (e.key === 'Escape') setFocus(false)
                  }}
                />
                {focus && suggestions.length > 0 && (
                  <div className="suggest">
                    {suggestions.map((s, i) => (
                      <div key={s.id} className={`suggest-item ${i === active ? 'active' : ''}`}
                        onMouseDown={(e) => { e.preventDefault(); addSkill(s) }}
                        onMouseEnter={() => setActive(i)}>
                        <Icon name="plus" size={13} />
                        <span>{s.name}</span>
                        <span className="cat">{s.category}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {form.skills.length === 0 ? (
                <div className="empty-dashed" style={{ marginTop: 12 }}>
                  No skills yet. Add three or four to get a meaningful gap analysis.
                </div>
              ) : (
                <div className="skill-chips">
                  {form.skills.map((s, i) => (
                    <span className="skill-chip" key={(s.id || s.name) + i}>
                      <span>{s.name}</span>
                      <select value={s.level} onChange={(e) => setLevel(i, e.target.value)} aria-label={`${s.name} level`}>
                        {LEVELS.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
                      </select>
                      <button className="rm" onClick={() => removeSkill(i)} aria-label={`Remove ${s.name}`}>
                        <Icon name="close" size={12} />
                      </button>
                    </span>
                  ))}
                </div>
              )}
              {roleMeta && (
                <div style={{ marginTop: 14 }}>
                  <div className="tiny muted" style={{ marginBottom: 7 }}>Core requirements for {roleMeta.title}</div>
                  <div className="row gap-6 wrap-flex">
                    {roleMeta.skills.slice(0, 8).map((s) => {
                      const has = form.skills.some((x) => x.id === s.id)
                      return (
                        <button key={s.id} className={`badge ${has ? 'badge-violet' : 'badge-neutral'}`}
                          style={{ cursor: has ? 'default' : 'pointer' }}
                          onClick={() => !has && addSkill({ id: s.id, name: s.name })}>
                          {has ? <Icon name="check" size={10} /> : <Icon name="plus" size={10} />} {s.name}
                        </button>
                      )
                    })}
                  </div>
                </div>
              )}
            </section>

            {/* 3 — certs */}
            <section className="form-section">
              <div className="form-section-head">
                <div className="form-step">3</div>
                <div>
                  <h3>Certifications</h3>
                  <p>These raise the floor for matching skills, but are treated as coverage — not depth.</p>
                </div>
              </div>
              <div className="row gap-8" style={{ alignItems: 'flex-start' }}>
                <input className="input" list="cert-list" placeholder="e.g. Google Data Analytics"
                  value={certInput} onChange={(e) => setCertInput(e.target.value)}
                  onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); addCert() } }} />
                <datalist id="cert-list">
                  {CERT_SUGGESTIONS.map((c) => <option key={c} value={c} />)}
                </datalist>
                <button className="btn btn-ghost" onClick={() => addCert()} style={{ flexShrink: 0 }}>
                  <Icon name="plus" size={15} /> Add
                </button>
              </div>
              {form.certifications.length > 0 && (
                <div className="skill-chips">
                  {form.certifications.map((c) => (
                    <span className="skill-chip" key={c}>
                      <Icon name="check" size={12} />
                      <span>{c}</span>
                      <button className="rm" onClick={() => removeCert(c)} aria-label={`Remove ${c}`}>
                        <Icon name="close" size={12} />
                      </button>
                    </span>
                  ))}
                </div>
              )}
              <div className="hint">Suggested: {CERT_SUGGESTIONS.slice(0, 3).join(' · ')}</div>
            </section>

            {/* 4 — constraints */}
            <section className="form-section">
              <div className="form-section-head">
                <div className="form-step">4</div>
                <div>
                  <h3>Time and learning constraints</h3>
                  <p>The critic uses these to test whether the plan is realistic.</p>
                </div>
              </div>
              <div className="field">
                <div className="row-between">
                  <label className="label" htmlFor="hours">Hours per week</label>
                  <span className="slider-val">{form.hoursPerWeek} h</span>
                </div>
                <div className="slider-row">
                  <input id="hours" type="range" min="2" max="40" step="1" value={form.hoursPerWeek}
                    style={{ '--pct': `${((form.hoursPerWeek - 2) / 38) * 100}%` }}
                    onChange={(e) => set('hoursPerWeek', Number(e.target.value))} />
                </div>
                <div className="hint">Be realistic — a plan you cannot follow is worse than a longer one you can.</div>
              </div>
              <div className="field">
                <div className="row-between">
                  <label className="label" htmlFor="weeks">Timeline</label>
                  <span className="slider-val">{form.weeks} weeks</span>
                </div>
                <div className="slider-row">
                  <input id="weeks" type="range" min="2" max="52" step="1" value={form.weeks}
                    style={{ '--pct': `${((form.weeks - 2) / 50) * 100}%` }}
                    onChange={(e) => set('weeks', Number(e.target.value))} />
                </div>
              </div>
              <div className="grid-2" style={{ gap: 12 }}>
                <div className="field">
                  <label className="label" htmlFor="style">Learning style</label>
                  <select id="style" className="select" value={form.learningStyle} onChange={(e) => set('learningStyle', e.target.value)}>
                    {STYLES.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
                  </select>
                </div>
                <div className="field">
                  <label className="label" htmlFor="projects">Portfolio projects completed</label>
                  <input id="projects" className="input" type="number" min="0" max="20" value={form.projects}
                    onChange={(e) => set('projects', Math.max(0, Number(e.target.value)))} />
                </div>
              </div>
            </section>

            {/* 5 — proof of work */}
            <section className="form-section proof-section">
              <div className="form-section-head">
                <div className="form-step">5</div>
                <div>
                  <h3>Proof of work — LinkedIn &amp; GitHub</h3>
                  <p>
                    These links let the progress agent verify your work continuously. It re-checks
                    public commits, repositories and profile signals, then updates your progress and
                    timeline automatically.
                  </p>
                </div>
              </div>

              <div className="grid-2" style={{ gap: 12 }}>
                <div className="field">
                  <label className="label" htmlFor="github">
                    <Icon name="github" size={13} /> GitHub profile or repository
                  </label>
                  <div className={`link-input ${githubHandle ? 'ok' : ''}`}>
                    <span className="link-prefix">github.com/</span>
                    <input id="github" className="input" placeholder="your-username or repo URL"
                      value={form.github} onChange={(e) => set('github', e.target.value)} />
                  </div>
                  <div className="hint">
                    {githubHandle
                      ? <>Tracking <strong>{githubHandle}</strong> — public repos, commits, languages and streaks.</>
                      : 'Paste a profile URL or a single repo URL. Public data only.'}
                  </div>
                </div>

                <div className="field">
                  <label className="label" htmlFor="linkedin">
                    <Icon name="linkedin" size={13} /> LinkedIn profile
                  </label>
                  <div className={`link-input ${linkedinHandle ? 'ok' : ''}`}>
                    <span className="link-prefix">linkedin.com/in/</span>
                    <input id="linkedin" className="input" placeholder="your-name"
                      value={form.linkedin} onChange={(e) => set('linkedin', e.target.value)} />
                  </div>
                  <div className="hint">
                    {linkedinHandle
                      ? <>Saving <strong>{linkedinHandle}</strong>. LinkedIn blocks bots, so add a headline below for a stronger signal.</>
                      : 'Optional but recommended — the agent records the profile and verifies what it can.'}
                  </div>
                </div>
              </div>

              <div className="grid-3" style={{ gap: 12, marginTop: 4 }}>
                <div className="field">
                  <label className="label" htmlFor="li-headline">LinkedIn headline <span className="muted" style={{ fontWeight: 400 }}>(optional)</span></label>
                  <input id="li-headline" className="input" placeholder="e.g. CS student · aspiring data analyst"
                    value={form.linkedinHeadline || ''} onChange={(e) => set('linkedinHeadline', e.target.value)} />
                </div>
                <div className="field">
                  <label className="label" htmlFor="li-connections">Connections <span className="muted" style={{ fontWeight: 400 }}>(optional)</span></label>
                  <input id="li-connections" className="input" type="number" min="0" placeholder="e.g. 240"
                    value={form.linkedinConnections ?? ''} onChange={(e) => set('linkedinConnections', e.target.value === '' ? '' : Math.max(0, Number(e.target.value)))} />
                </div>
                <div className="field">
                  <label className="label" htmlFor="li-posts">Recent posts <span className="muted" style={{ fontWeight: 400 }}>(optional)</span></label>
                  <input id="li-posts" className="input" type="number" min="0" placeholder="e.g. 4"
                    value={form.linkedinPosts ?? ''} onChange={(e) => set('linkedinPosts', e.target.value === '' ? '' : Math.max(0, Number(e.target.value)))} />
                </div>
              </div>

              <div className="grid-2" style={{ gap: 12, marginTop: 14 }}>
                <div className="field">
                  <label className="label" htmlFor="resume-pdf">
                    <Icon name="book" size={13} /> Resume PDF <span className="muted" style={{ fontWeight: 400 }}>(for multi-agent extraction)</span>
                  </label>
                  <input id="resume-pdf" className="input" type="file" accept=".pdf" onChange={handleResumeUpload} />
                  <div className="hint">
                    {resumeFile ? <>Ready: <strong>{resumeFile.name}</strong></> : 'Upload your resume PDF to auto-extract education, skills, projects, and achievements.'}
                  </div>
                </div>
                <div className="field">
                  <label className="label" htmlFor="linkedin-export">
                    <Icon name="linkedin" size={13} /> LinkedIn Export <span className="muted" style={{ fontWeight: 400 }}>(JSON, CSV, or ZIP)</span>
                  </label>
                  <input id="linkedin-export" className="input" type="file" accept=".json,.csv,.zip" onChange={handleLinkedInFileUpload} />
                  <div className="hint">
                    {linkedinFile ? <>Ready: <strong>{linkedinFile.name}</strong></> : 'Upload your official LinkedIn data archive or paste JSON below.'}
                  </div>
                </div>
              </div>

              <div className="field" style={{ marginTop: 8 }}>
                <label className="label" htmlFor="li-json">LinkedIn JSON / CSV paste <span className="muted" style={{ fontWeight: 400 }}>(optional)</span></label>
                <textarea id="li-json" className="input" rows={2} placeholder='{"firstName": "Aarav", "lastName": "Sharma", ...}'
                  value={linkedinDataText} onChange={(e) => setLinkedinDataText(e.target.value)} />
              </div>

              <div className="proof-note">
                <Icon name="activity" size={15} />
                <div>
                  <strong>Continuous monitoring.</strong> After you run the agent, a background monitor
                  re-checks these sources every few minutes, diffs each snapshot and writes new commits,
                  repos, skills and milestones into a live progress timeline. You can pause or refresh it
                  at any time.
                </div>
              </div>
            </section>

            {err && <div className="error-box" style={{ marginBottom: 16 }}><Icon name="alert" size={16} /> {err}</div>}
          </div>

          {/* summary */}
          <aside className="summary">
            <div className="summary-card">
              <div className="row-between" style={{ marginBottom: 14 }}>
                <div style={{ fontFamily: 'var(--display)', fontSize: 15, fontWeight: 600 }}>Run summary</div>
                <Badge tone={completeness >= 80 ? 'good' : completeness >= 50 ? 'warn' : 'neutral'}>{completeness}% ready</Badge>
              </div>
              <div className="progress-track" style={{ marginBottom: 16 }}>
                <div className="progress-fill" style={{ width: `${completeness}%` }} />
              </div>
              <div className="summary-row"><span className="k">Target role</span><span className="v">{roleMeta?.title || '—'}</span></div>
              <div className="summary-row"><span className="k">Skills</span><span className="v">{form.skills.length}</span></div>
              <div className="summary-row"><span className="k">Certifications</span><span className="v">{form.certifications.length}</span></div>
              <div className="summary-row"><span className="k">Proof links</span><span className="v">{githubHandle ? 'GitHub' : ''}{githubHandle && linkedinHandle ? ' + ' : ''}{linkedinHandle ? 'LinkedIn' : ''}{!githubHandle && !linkedinHandle ? '—' : ''}</span></div>
              <div className="summary-row"><span className="k">Weekly hours</span><span className="v">{form.hoursPerWeek} h</span></div>
              <div className="summary-row"><span className="k">Timeline</span><span className="v">{form.weeks} weeks</span></div>
              <div className="summary-row"><span className="k">Total budget</span><span className="v">{form.hoursPerWeek * form.weeks} h</span></div>

              <button className="btn btn-primary btn-block" style={{ marginTop: 18 }} onClick={submit} disabled={busy}>
                <Icon name="spark" size={16} /> Run the agent
              </button>
              {onRunIntelligence && (
                <button className="btn btn-ghost btn-block" style={{ marginTop: 8, borderColor: 'rgba(139,92,246,0.45)' }} onClick={runIntelligence} disabled={busy}>
                  <Icon name="cpu" size={15} /> Auto-Extract Profile (Multi-Agent)
                </button>
              )}
              {existingProfileId && onOpenExistingProfile && (
                <button className="btn btn-ghost btn-block btn-sm" style={{ marginTop: 8 }} onClick={() => onOpenExistingProfile(existingProfileId)}>
                  <Icon name="user" size={14} /> Review Saved Profile {student ? `(${student.full_name})` : ''}
                </button>
              )}
              <button className="btn btn-ghost btn-block btn-sm" style={{ marginTop: 8 }} onClick={onDemo}>
                <Icon name="refresh" size={14} /> Load sample profile
              </button>
              <div className="tiny muted" style={{ marginTop: 12, lineHeight: 1.5 }}>
                <Icon name="info" size={11} /> The engine is deterministic, so the same inputs always
                produce the same plan. Nothing is stored server-side.
              </div>
            </div>
          </aside>
        </div>
      </div>
    </main>
  )
}

const FALLBACK_ROLES = [
  { id: 'data-scientist', title: 'Data Scientist', summary: 'Models and decisions', icon: 'brain' },
  { id: 'ml-engineer', title: 'ML Engineer', summary: 'Ship models to production', icon: 'cpu' },
  { id: 'frontend-developer', title: 'Frontend Developer', summary: 'Interfaces people trust', icon: 'layout' },
  { id: 'backend-developer', title: 'Backend Developer', summary: 'APIs and data at scale', icon: 'server' },
  { id: 'devops-cloud-engineer', title: 'DevOps / Cloud', summary: 'Reliable infrastructure', icon: 'cloud' },
  { id: 'cybersecurity-analyst', title: 'Cybersecurity Analyst', summary: 'Defend and detect', icon: 'shield' },
]

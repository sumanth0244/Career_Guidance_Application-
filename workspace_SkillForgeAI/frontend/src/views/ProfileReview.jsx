import React from 'react'
import {
  getStudentProfile,
  updateStudentProfile,
  approveStudentProfile,
  syncStudentProfile,
  startConversation,
  sendConversationMessage,
} from '../api.js'
import { Icon, Badge } from '../components/ui.jsx'

const SECTION_CONFIG = [
  { key: 'personal_info', apiKey: 'personal', title: 'Personal Information', fields: ['name', 'email', 'phone', 'location', 'address', 'headline', 'about'] },
  { key: 'academic_info', apiKey: 'academic', title: 'Academic Information', fields: ['college', 'degree', 'branch', 'graduation_year', 'cgpa'] },
  { key: 'technical_skills', apiKey: 'technical_skills', title: 'Technical & Soft Skills', fields: ['programming_languages', 'frameworks', 'tools', 'databases', 'cloud', 'soft_skills'] },
  { key: 'projects', apiKey: 'projects', title: 'Projects', isList: true },
  { key: 'experience', apiKey: 'experience', title: 'Experience', isList: true },
  { key: 'certifications', apiKey: 'certifications', title: 'Certifications', isList: true },
  { key: 'achievements', apiKey: 'achievements', title: 'Achievements', isList: true },
  { key: 'career_preferences', apiKey: 'career_preferences', title: 'Career Preferences', fields: ['preferred_roles', 'interested_domains', 'preferred_locations'] },
  { key: 'additional_info', apiKey: 'additional', title: 'Additional Information', fields: ['positions_of_responsibility', 'extracurricular_activities'] },
]

const ARRAY_DICT_FIELDS = new Set([
  'programming_languages', 'frameworks', 'tools', 'databases', 'cloud', 'soft_skills',
  'preferred_roles', 'interested_domains', 'preferred_locations',
  'positions_of_responsibility', 'extracurricular_activities',
])

export default function ProfileReview({ profileId, onApprovedLaunch, onBack, onOpenResumes, onToast }) {
  const [profile, setProfile] = React.useState(null)
  const [loading, setLoading] = React.useState(true)
  const [err, setErr] = React.useState('')

  // Conversational Agent state
  const [sessionId, setSessionId] = React.useState(null)
  const [messages, setMessages] = React.useState([])
  const [currentField, setCurrentField] = React.useState(null)
  const [chatActive, setChatActive] = React.useState(false)
  const [answerText, setAnswerText] = React.useState('')
  const [chatBusy, setChatBusy] = React.useState(false)

  // Editing & sync state
  const [editingKey, setEditingKey] = React.useState(null)
  const [editDict, setEditDict] = React.useState({})
  const [editList, setEditList] = React.useState([])
  const [saving, setSaving] = React.useState(false)
  const [syncing, setSyncing] = React.useState(false)
  const [syncInfo, setSyncInfo] = React.useState(null)
  const [replaceResumeBase64, setReplaceResumeBase64] = React.useState(null)
  const [replaceResumeName, setReplaceResumeName] = React.useState('')
  const [approving, setApproving] = React.useState(false)

  const loadProfile = React.useCallback(async () => {
    setLoading(true)
    setErr('')
    try {
      const p = await getStudentProfile(profileId)
      setProfile(p)
    } catch (e) {
      setErr(e.message || 'Failed to load profile')
    } finally {
      setLoading(false)
    }
  }, [profileId])

  React.useEffect(() => {
    loadProfile()
  }, [loadProfile])

  React.useEffect(() => {
    if (!profileId) return
    startConversation(profileId)
      .then((res) => {
        setSessionId(res.session_id)
        setCurrentField(res.missing_fields?.[0] || null)
        setChatActive((res.total_missing || 0) > 0)
        setMessages([
          {
            role: 'ai',
            content: res.first_question || 'All core profile fields are populated. Review and approve below.',
          },
        ])
      })
      .catch(() => {})
  }, [profileId])

  const sendAnswer = async (isSkip = false) => {
    if (!sessionId || (!answerText.trim() && !isSkip)) return
    const text = isSkip ? 'skip' : answerText.trim()
    setMessages((prev) => [...prev, { role: 'student', content: text }])
    setAnswerText('')
    setChatBusy(true)
    try {
      const res = await sendConversationMessage({
        session_id: sessionId,
        content: text,
        field_addressed: currentField || undefined,
        is_skip: isSkip,
      })
      setMessages((prev) => [...prev, { role: 'ai', content: res.message, error: res.validation_error }])
      if (!res.validation_error) {
        setCurrentField(res.next_field || null)
        setChatActive(!res.is_complete)
        await loadProfile()
      }
    } catch (e) {
      setMessages((prev) => [...prev, { role: 'ai', content: `Error: ${e.message}` }])
    } finally {
      setChatBusy(false)
    }
  }

  const startEdit = (sec) => {
    if (!profile) return
    if (sec.isList) {
      setEditList(Array.isArray(profile[sec.key]) ? [...profile[sec.key]] : [])
    } else {
      setEditDict({ ...(profile[sec.key] || {}) })
    }
    setEditingKey(sec.key)
  }

  const saveEdit = async (sec) => {
    setSaving(true)
    try {
      const updates = sec.isList ? { items: editList } : editDict
      await updateStudentProfile(profileId, sec.apiKey, updates)
      await loadProfile()
      setEditingKey(null)
      onToast?.(`${sec.title} saved`)
    } catch (e) {
      setErr(e.message || 'Failed to save changes')
    } finally {
      setSaving(false)
    }
  }

  const handleReplaceResumeFile = (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setErr('Replacement resume must be a .pdf file.')
      return
    }
    const reader = new FileReader()
    reader.onload = () => {
      const b64 = String(reader.result || '').split(',')[1] || ''
      setReplaceResumeBase64(b64)
      setReplaceResumeName(file.name)
    }
    reader.readAsDataURL(file)
  }

  const handleSync = async () => {
    setSyncing(true)
    setErr('')
    try {
      const payload = replaceResumeBase64 ? { resume_file_base64: replaceResumeBase64 } : {}
      const res = await syncStudentProfile(profileId, payload)
      setSyncInfo(res)
      setReplaceResumeBase64(null)
      setReplaceResumeName('')
      await loadProfile()
      onToast?.('Profile refreshed with Student Intelligence agents')
    } catch (e) {
      setErr(e.message || 'Refresh failed')
    } finally {
      setSyncing(false)
    }
  }

  const handleApproveAndLaunch = async () => {
    const missingRequired = []
    if (!profile?.personal_info?.name) missingRequired.push('Name')
    if (!profile?.personal_info?.email) missingRequired.push('Email')
    if (missingRequired.length > 0) {
      setErr(`Please provide required fields before approving: ${missingRequired.join(', ')}`)
      return
    }
    setApproving(true)
    setErr('')
    try {
      await approveStudentProfile(profileId, true)
      await onApprovedLaunch(profileId)
    } catch (e) {
      setErr(e.message || 'Failed to approve profile')
      setApproving(false)
    }
  }

  if (loading && !profile) {
    return (
      <main className="run">
        <div className="wrap run-box center">
          <h1>Loading unified student profile…</h1>
          <p className="muted">Fetching extracted fields, source metadata, and verification status.</p>
        </div>
      </main>
    )
  }

  if (!profile) {
    return (
      <main className="run">
        <div className="wrap run-box center">
          <h1>Profile not found</h1>
          <p className="muted" style={{ margin: '12px 0 20px' }}>{err || 'Could not load the student profile.'}</p>
          <button className="btn btn-primary" onClick={onBack}>Back to intake</button>
        </div>
      </main>
    )
  }

  const fieldMetaByPath = {}
  ;(profile.sections || []).forEach((s) => {
    ;(s.fields || []).forEach((f) => {
      fieldMetaByPath[f.field_path] = f
    })
  })

  return (
    <main className="dash">
      <div className="dash-top">
        <div className="wrap dash-top-inner">
          <div className="dash-title">
            <div className="eyebrow" style={{ marginBottom: 8 }}>
              Student Intelligence · Unified Profile · {profile.completion_percentage}% Complete
            </div>
            <h1>
              {profile.personal_info?.name || 'Your Student Profile'}
            </h1>
            <p>
              Review extracted data, complete missing fields with the Conversational Agent, and approve to launch the SkillForge Career Engine.
            </p>
          </div>
          <div className="row gap-8 wrap-flex">
            <button className="btn btn-ghost btn-sm" onClick={onBack}>
              <Icon name="arrowLeft" size={14} /> Sources
            </button>
            <button className="btn btn-ghost btn-sm" onClick={() => setEditingKey(editingKey ? null : 'personal_info')}>
              <Icon name="edit" size={14} /> Edit Profile
            </button>
            <button className="btn btn-ghost btn-sm" onClick={handleSync} disabled={syncing}>
              <Icon name="refresh" size={14} /> {syncing ? 'Refreshing…' : 'Refresh Profile'}
            </button>
            <label className="btn btn-ghost btn-sm" style={{ cursor: 'pointer' }}>
              <Icon name="download" size={14} /> {replaceResumeName ? `New PDF: ${replaceResumeName}` : 'Replace Resume PDF'}
              <input type="file" accept=".pdf" hidden onChange={handleReplaceResumeFile} />
            </label>
            {onOpenResumes && (
              <button className="btn btn-ghost btn-sm" onClick={onOpenResumes}>
                <Icon name="sparkles" size={14} /> Open Resume Builder
              </button>
            )}
            <button className="btn btn-primary btn-sm" onClick={handleApproveAndLaunch} disabled={approving}>
              <Icon name="spark" size={14} /> {approving ? 'Approving…' : 'Approve and Continue'}
            </button>
          </div>
        </div>
      </div>

      <div className="wrap" style={{ paddingTop: 22, paddingBottom: 48 }}>
        {err && (
          <div className="error-box" style={{ marginBottom: 16 }}>
            <Icon name="alert" size={16} /> {err}
          </div>
        )}

        {/* Sources & Sync Status */}
        <div className="card" style={{ marginBottom: 18 }}>
          <div className="row-between wrap-flex" style={{ marginBottom: 10 }}>
            <div>
              <div className="eyebrow" style={{ marginBottom: 4 }}>Connected Data Sources</div>
              <h3 style={{ fontSize: 16 }}>Source attribution &amp; extraction status</h3>
            </div>
            {syncInfo?.last_synced_at && (
              <span className="tiny muted">Last synced: {new Date(syncInfo.last_synced_at).toLocaleString()}</span>
            )}
          </div>
          <div className="row gap-8 wrap-flex">
            {(profile.sources || []).map((s) => (
              <div key={s.id} style={{ padding: '8px 12px', borderRadius: 10, border: '1px solid var(--border)', background: 'rgba(255,255,255,0.02)' }}>
                <div className="row gap-8">
                  <Badge tone={s.extraction_status === 'completed' ? 'good' : s.extraction_status === 'failed' ? 'bad' : 'warn'}>
                    {s.source_type} · {s.extraction_status}
                  </Badge>
                  {s.source_file_name && <span className="tiny muted">{s.source_file_name}</span>}
                </div>
                {s.extraction_error && (
                  <div className="tiny" style={{ color: '#fbbf24', marginTop: 4 }}>{s.extraction_error}</div>
                )}
              </div>
            ))}
          </div>
          {syncInfo?.source_sync_status && (
            <div className="card pad-16 tiny" style={{ marginTop: 12, background: 'rgba(99, 102, 241, 0.05)' }}>
              <div className="row between wrap-flex gap-8">
                <strong>
                  Refresh Status: {syncInfo.overall_status || 'completed'}
                </strong>
                {syncInfo.last_synced_at && (
                  <span className="muted">Last refreshed: {new Date(syncInfo.last_synced_at).toLocaleString()}</span>
                )}
              </div>
              <div className="muted" style={{ marginTop: 6 }}>
                GitHub: <strong>{syncInfo.source_sync_status.github?.status}</strong>
                {' · '}
                LinkedIn: <strong>{syncInfo.source_sync_status.linkedin?.status}</strong>
                {' · '}
                Resume: <strong>{syncInfo.source_sync_status.resume?.status}</strong>
                {syncInfo.source_sync_status.resume?.reused_stored ? ' (reused stored PDF)' : ''}
              </div>
              {syncInfo.source_sync_status.linkedin?.status === 'reconnect_required' && (
                <div style={{ marginTop: 6, color: '#f59e0b' }}>
                  LinkedIn requires authorized access or an updated export zip/csv/json — existing LinkedIn profile data was preserved.
                </div>
              )}
              {syncInfo.added && (
                <div style={{ marginTop: 6 }}>
                  Added: {syncInfo.added.projects || 0} projects, {syncInfo.added.skills || 0} skills, {syncInfo.added.certifications || 0} certifications, {syncInfo.added.achievements || 0} achievements.
                  {Array.isArray(syncInfo.updated) && syncInfo.updated.length > 0 && ` Updated fields: ${syncInfo.updated.join(', ')}.`}
                </div>
              )}
              {Array.isArray(syncInfo.failed_sources) && syncInfo.failed_sources.length > 0 && (
                <div style={{ marginTop: 6, color: 'var(--danger, #ef4444)' }}>
                  Sources needing attention: {syncInfo.failed_sources.map((f) => `${f.source} (${f.reason})`).join('; ')}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Conversational Gap Completion */}
        <div className="card" style={{ marginBottom: 20 }}>
          <div className="row-between" style={{ marginBottom: 12 }}>
            <div>
              <div className="eyebrow" style={{ marginBottom: 4 }}>Conversational Agent</div>
              <h3 style={{ fontSize: 16 }}>Complete missing profile details</h3>
            </div>
            <Badge tone={chatActive ? 'cyan' : 'good'}>{chatActive ? 'Active Q&A' : 'Complete'}</Badge>
          </div>
          <div className="col gap-8" style={{ maxHeight: 220, overflowY: 'auto', marginBottom: 12 }}>
            {messages.map((m, idx) => (
              <div key={idx} style={{
                alignSelf: m.role === 'student' ? 'flex-end' : 'flex-start',
                maxWidth: '85%',
                padding: '9px 13px',
                borderRadius: 12,
                background: m.role === 'student' ? 'rgba(139,92,246,0.22)' : 'rgba(255,255,255,0.04)',
                border: '1px solid var(--border)',
                fontSize: 13.5,
              }}>
                <div className="tiny muted" style={{ marginBottom: 2 }}>{m.role === 'student' ? 'You' : 'AI Agent'}</div>
                <div>{m.content}</div>
              </div>
            ))}
          </div>
          {chatActive && (
            <div className="row gap-8">
              <input
                className="input"
                placeholder="Type your answer…"
                value={answerText}
                disabled={chatBusy}
                onChange={(e) => setAnswerText(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); sendAnswer(false) } }}
              />
              <button className="btn btn-primary btn-sm" onClick={() => sendAnswer(false)} disabled={chatBusy || !answerText.trim()}>
                Send
              </button>
              <button className="btn btn-ghost btn-sm" onClick={() => sendAnswer(true)} disabled={chatBusy}>
                Skip
              </button>
            </div>
          )}
        </div>

        {/* 9 Unified Profile Sections */}
        <div className="grid-2" style={{ gap: 16 }}>
          {SECTION_CONFIG.map((sec) => {
            const backendSec = (profile.sections || []).find((s) => s.section === sec.apiKey)
            const pct = backendSec ? backendSec.completion_percentage : 0
            const isEditing = editingKey === sec.key

            return (
              <div key={sec.key} className="card">
                <div className="row-between" style={{ marginBottom: 12 }}>
                  <div>
                    <h3 style={{ fontSize: 16 }}>{sec.title}</h3>
                    <div className="tiny muted">{pct}% complete</div>
                  </div>
                  <div className="row gap-8">
                    {isEditing ? (
                      <>
                        <button className="btn btn-ghost btn-sm" onClick={() => setEditingKey(null)}>Cancel</button>
                        <button className="btn btn-primary btn-sm" onClick={() => saveEdit(sec)} disabled={saving}>
                          {saving ? 'Saving…' : 'Save'}
                        </button>
                      </>
                    ) : (
                      <button className="btn btn-ghost btn-sm" onClick={() => startEdit(sec)}>Edit</button>
                    )}
                  </div>
                </div>

                <div className="progress-track" style={{ marginBottom: 12 }}>
                  <div className="progress-fill" style={{ width: `${pct}%` }} />
                </div>

                {isEditing ? (
                  sec.isList ? (
                    <div className="col gap-12">
                      {editList.map((item, idx) => (
                        <div key={idx} style={{ padding: 10, borderRadius: 10, border: '1px solid var(--border)' }} className="col gap-8">
                          <div className="row-between">
                            <span className="tiny muted">Item #{idx + 1}</span>
                            <button className="btn btn-ghost btn-sm" onClick={() => setEditList((prev) => prev.filter((_, i) => i !== idx))}>Remove</button>
                          </div>
                          {typeof item === 'string' ? (
                            <input className="input" value={item} onChange={(e) => setEditList((prev) => prev.map((v, i) => (i === idx ? e.target.value : v)))} />
                          ) : (
                            Object.entries(item || {}).map(([k, v]) => (
                              <div key={k} className="field">
                                <label className="label">{k}</label>
                                <input
                                  className="input"
                                  value={Array.isArray(v) ? v.join(', ') : String(v ?? '')}
                                  onChange={(e) => {
                                    const nextVal = k === 'technologies'
                                      ? e.target.value.split(',').map((s) => s.trim()).filter(Boolean)
                                      : e.target.value
                                    setEditList((prev) => prev.map((row, i) => (i === idx ? { ...row, [k]: nextVal } : row)))
                                  }}
                                />
                              </div>
                            ))
                          )}
                        </div>
                      ))}
                      <button
                        className="btn btn-ghost btn-sm"
                        onClick={() => {
                          const tpl = sec.key === 'achievements'
                            ? ''
                            : sec.key === 'projects'
                            ? { title: '', description: '', technologies: [], github_url: '', role: '' }
                            : sec.key === 'certifications'
                            ? { name: '', issuing_organization: '', issue_date: '' }
                            : { company: '', role: '', description: '', start_date: '', end_date: '' }
                          setEditList((prev) => [...prev, tpl])
                        }}
                      >
                        <Icon name="plus" size={14} /> Add {sec.title.replace(/s$/, '')}
                      </button>
                    </div>
                  ) : (
                    <div className="col gap-8">
                      {sec.fields.map((f) => {
                        const raw = editDict[f]
                        const display = Array.isArray(raw) ? raw.join(', ') : String(raw ?? '')
                        return (
                          <div key={f} className="field">
                            <label className="label">{f.replace(/_/g, ' ')}</label>
                            <input
                              className="input"
                              value={display}
                              onChange={(e) => {
                                const v = ARRAY_DICT_FIELDS.has(f)
                                  ? e.target.value.split(',').map((s) => s.trim()).filter(Boolean)
                                  : e.target.value
                                setEditDict((prev) => ({ ...prev, [f]: v }))
                              }}
                            />
                          </div>
                        )
                      })}
                    </div>
                  )
                ) : sec.isList ? (
                  <div className="col gap-8">
                    {Array.isArray(profile[sec.key]) && profile[sec.key].length > 0 ? (
                      profile[sec.key].map((item, idx) => (
                        <div key={idx} style={{ padding: '8px 10px', borderRadius: 8, background: 'rgba(255,255,255,0.03)', border: '1px solid var(--border)', fontSize: 13 }}>
                          {typeof item === 'string' ? (
                            item
                          ) : (
                            <div>
                              <strong>{item.title || item.name || item.role || item.company || `Record ${idx + 1}`}</strong>
                              {item.company && item.role && <span className="muted"> · {item.company}</span>}
                              {item.issuing_organization && <span className="muted"> · {item.issuing_organization}</span>}
                              {item.description && <div className="muted tiny" style={{ marginTop: 3 }}>{item.description}</div>}
                              {Array.isArray(item.technologies) && item.technologies.length > 0 && (
                                <div className="tiny" style={{ color: 'var(--cyan)', marginTop: 3 }}>{item.technologies.join(' · ')}</div>
                              )}
                            </div>
                          )}
                        </div>
                      ))
                    ) : (
                      <div className="tiny muted">Not extracted yet — click Edit to add.</div>
                    )}
                  </div>
                ) : (
                  <div className="col gap-8">
                    {sec.fields.map((f) => {
                      const val = profile[sec.key]?.[f]
                      const meta = fieldMetaByPath[`${sec.key}.${f}`]
                      const hasVal = Array.isArray(val) ? val.length > 0 : Boolean(val)
                      return (
                        <div key={f} className="row-between" style={{ gap: 8, fontSize: 13, padding: '6px 8px', borderRadius: 8, background: 'rgba(255,255,255,0.02)' }}>
                          <span className="muted" style={{ textTransform: 'capitalize' }}>{f.replace(/_/g, ' ')}</span>
                          <div className="row gap-8" style={{ textAlign: 'right' }}>
                            <span>{hasVal ? (Array.isArray(val) ? val.join(', ') : String(val)) : <span className="muted">Missing</span>}</span>
                            {meta && (
                              <Badge tone={meta.verification_status === 'verified' ? 'good' : meta.verification_status === 'conflict' ? 'warn' : 'neutral'}>
                                {meta.source_type} · {meta.verification_status}
                              </Badge>
                            )}
                          </div>
                        </div>
                      )
                    })}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      </div>
    </main>
  )
}

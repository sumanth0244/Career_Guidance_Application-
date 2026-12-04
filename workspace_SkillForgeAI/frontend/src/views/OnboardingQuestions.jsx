import React from 'react'
import { startConversation, sendConversationMessage } from '../api.js'
import { Icon, Badge } from '../components/ui.jsx'

export default function OnboardingQuestions({ profileId, onComplete, onBack }) {
  const [sessionId, setSessionId] = React.useState(null)
  const [messages, setMessages] = React.useState([])
  const [currentField, setCurrentField] = React.useState(null)
  const [skippable, setSkippable] = React.useState(false)
  const [progress, setProgress] = React.useState(0)
  const [remaining, setRemaining] = React.useState(0)
  const [context, setContext] = React.useState({})
  const [answer, setAnswer] = React.useState('')
  const [loading, setLoading] = React.useState(true)
  const [sending, setSending] = React.useState(false)
  const [err, setErr] = React.useState('')
  const endRef = React.useRef(null)

  React.useEffect(() => {
    if (!profileId) return
    setLoading(true)
    startConversation(profileId)
      .then((res) => {
        setSessionId(res.session_id)
        setContext(res.extracted_context || {})
        if (!res.total_missing || res.total_missing === 0) {
          onComplete()
          return
        }
        setCurrentField(res.missing_fields?.[0] || null)
        setSkippable(Boolean(res.skippable))
        setRemaining(res.total_missing || 0)
        setMessages([
          {
            role: 'ai',
            content: res.first_question,
          },
        ])
      })
      .catch((e) => setErr(e.message || 'Could not start conversational clarification'))
      .finally(() => setLoading(false))
  }, [profileId, onComplete])

  React.useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const submitAnswer = async (isSkip = false) => {
    if (!sessionId || (!answer.trim() && !isSkip)) return
    const text = isSkip ? 'skip' : answer.trim()
    setMessages((prev) => [...prev, { role: 'student', content: text }])
    setAnswer('')
    setSending(true)
    setErr('')

    try {
      const res = await sendConversationMessage({
        session_id: sessionId,
        content: text,
        field_addressed: currentField || undefined,
        is_skip: isSkip,
      })
      setMessages((prev) => [...prev, { role: 'ai', content: res.message }])
      if (!res.validation_error) {
        setProgress(res.progress || 0)
        setRemaining(res.missing_remaining ?? 0)
        setCurrentField(res.next_field || null)
        setSkippable(Boolean(res.skippable))
        if (res.is_complete) {
          setTimeout(() => onComplete(), 700)
        }
      }
    } catch (e) {
      setErr(e.message || 'Failed to send response')
    } finally {
      setSending(false)
    }
  }

  if (loading) {
    return (
      <main className="run">
        <div className="wrap run-box center">
          <h1>Analyzing extracted profile…</h1>
          <p className="muted">Determining which required or missing details need clarification.</p>
        </div>
      </main>
    )
  }

  return (
    <main className="run">
      <div className="wrap run-box" style={{ maxWidth: 760 }}>
        <div className="run-head">
          <div className="eyebrow">Step 3 of 4 · Conversational Profile Completion</div>
          <h1>A few quick questions to complete your profile</h1>
          <p>
            The Conversational Agent only asks for missing or conflicting fields — already extracted information is preserved.
          </p>
        </div>

        {/* Extracted context summary */}
        <div className="row gap-8 wrap-flex" style={{ marginBottom: 16 }}>
          {context.name && <Badge tone="good">Name: {context.name}</Badge>}
          {context.college && <Badge tone="good">College: {context.college}</Badge>}
          {context.degree && <Badge tone="good">Degree: {context.degree}</Badge>}
          {typeof context.skills_count === 'number' && context.skills_count > 0 && (
            <Badge tone="cyan">{context.skills_count} skills extracted</Badge>
          )}
          {typeof context.projects_count === 'number' && context.projects_count > 0 && (
            <Badge tone="cyan">{context.projects_count} projects extracted</Badge>
          )}
        </div>

        <div className="card" style={{ padding: 20 }}>
          <div className="row-between" style={{ marginBottom: 12 }}>
            <span className="tiny muted">{remaining} question{remaining === 1 ? '' : 's'} remaining</span>
            <span className="tiny mono">{progress}%</span>
          </div>
          <div className="progress-track" style={{ marginBottom: 16 }}>
            <div className="progress-fill" style={{ width: `${progress}%` }} />
          </div>

          <div className="col gap-10" style={{ maxHeight: 320, overflowY: 'auto', marginBottom: 16 }}>
            {messages.map((m, idx) => (
              <div key={idx} style={{
                alignSelf: m.role === 'student' ? 'flex-end' : 'flex-start',
                maxWidth: '85%',
                padding: '10px 14px',
                borderRadius: 12,
                background: m.role === 'student' ? 'rgba(139,92,246,0.22)' : 'rgba(255,255,255,0.04)',
                border: '1px solid var(--border)',
                fontSize: 14,
              }}>
                <div className="tiny muted" style={{ marginBottom: 3 }}>
                  {m.role === 'student' ? 'You' : 'Conversational Agent'}
                </div>
                <div>{m.content}</div>
              </div>
            ))}
            <div ref={endRef} />
          </div>

          {err && (
            <div className="error-box" style={{ marginBottom: 12 }}>
              <Icon name="alert" size={14} /> {err}
            </div>
          )}

          <div className="row gap-8">
            <input
              className="input"
              placeholder="Type your answer…"
              value={answer}
              disabled={sending}
              onChange={(e) => setAnswer(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); submitAnswer(false) } }}
            />
            <button className="btn btn-primary btn-sm" onClick={() => submitAnswer(false)} disabled={sending || !answer.trim()}>
              {sending ? 'Saving…' : 'Send'}
            </button>
            {skippable && (
              <button className="btn btn-ghost btn-sm" onClick={() => submitAnswer(true)} disabled={sending}>
                Skip
              </button>
            )}
          </div>
        </div>

        <div className="row-between" style={{ marginTop: 14 }}>
          <button className="btn btn-ghost btn-sm" onClick={onBack}>
            <Icon name="arrowLeft" size={14} /> Back to sources
          </button>
          <button className="btn btn-ghost btn-sm" onClick={onComplete}>
            Continue to Profile Review <Icon name="arrowRight" size={14} />
          </button>
        </div>
      </div>
    </main>
  )
}

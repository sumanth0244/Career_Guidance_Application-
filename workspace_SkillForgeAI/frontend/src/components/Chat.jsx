import React from 'react'
import { chatWithAgent } from '../api.js'
import { Icon } from './ui.jsx'

const STARTERS = [
  'What should I do in week one?',
  'Why is my readiness score what it is?',
  'Is my timeline realistic?',
  'Do I need a certification?',
  'What project should I build first?',
  'How is the score calculated?',
]

export default function Chat({ profile, data }) {
  const [messages, setMessages] = React.useState([
    {
      role: 'agent',
      text: `I have your plan loaded, ${profile?.name || 'there'}. Ask me why a gap is ranked where it is, what to do first, whether your timeline holds, or how the score is computed. I will only answer from your own analysis.`,
      followUps: STARTERS.slice(0, 3),
    },
  ])
  const [input, setInput] = React.useState('')
  const [busy, setBusy] = React.useState(false)
  const [err, setErr] = React.useState('')
  const logRef = React.useRef(null)

  React.useEffect(() => {
    if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight
  }, [messages, busy])

  const send = async (text) => {
    const q = (text ?? input).trim()
    if (!q || busy) return
    setInput('')
    setErr('')
    setMessages((m) => [...m, { role: 'user', text: q }])
    setBusy(true)
    try {
      const res = await chatWithAgent(q, profile)
      setMessages((m) => [...m, {
        role: 'agent',
        text: res.answer,
        citations: res.citations || [],
        followUps: res.followUps || [],
      }])
    } catch (e) {
      setErr(e.message || 'The agent could not answer that.')
      setMessages((m) => [...m, { role: 'agent', text: 'I could not reach the analysis service. Check that the backend is running, then try again.', error: true }])
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="chat-shell">
      <div className="chat-box">
        <div className="chat-log" ref={logRef}>
          {messages.map((m, i) => (
            <div key={i} className={`msg ${m.role}`}>
              <div className="msg-avatar">
                <Icon name={m.role === 'user' ? 'user' : 'sparkles'} size={14} />
              </div>
              <div>
                <div className="msg-bubble" style={m.error ? { borderColor: 'rgba(251,113,133,.35)' } : undefined}>
                  {m.text.split('\n').filter(Boolean).map((p, j) => <p key={j}>{p}</p>)}
                  {m.citations?.length > 0 && (
                    <div className="msg-cites">
                      {m.citations.map((c, j) => (
                        <span key={j} title={c.detail}>{c.label}</span>
                      ))}
                    </div>
                  )}
                  {m.followUps?.length > 0 && i === messages.length - 1 && (
                    <div className="msg-follow">
                      {m.followUps.map((f, j) => (
                        <button key={j} onClick={() => send(f)}>{f}</button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          ))}
          {busy && (
            <div className="msg agent">
              <div className="msg-avatar"><Icon name="sparkles" size={14} /></div>
              <div className="msg-bubble"><span className="typing"><i /><i /><i /></span></div>
            </div>
          )}
        </div>
        {err && <div className="error-box" style={{ margin: '0 12px 8px' }}><Icon name="alert" size={15} /> {err}</div>}
        <form className="chat-input" onSubmit={(e) => { e.preventDefault(); send() }}>
          <input className="input" placeholder="Ask about your gaps, timeline, projects or score…"
            value={input} onChange={(e) => setInput(e.target.value)} disabled={busy} />
          <button className="btn btn-primary" type="submit" disabled={busy || !input.trim()} aria-label="Send">
            <Icon name="arrowRight" size={16} />
          </button>
        </form>
      </div>

      <aside>
        <div className="card card-tight">
          <div className="eyebrow">Grounded in</div>
          <div className="summary-row"><span className="k">Readiness</span><span className="v">{data.analysis.readiness}/100</span></div>
          <div className="summary-row"><span className="k">Gaps</span><span className="v">{data.analysis.gaps.length}</span></div>
          <div className="summary-row"><span className="k">Phases</span><span className="v">{data.roadmap.phases.length}</span></div>
          <div className="summary-row"><span className="k">Hours</span><span className="v">{data.roadmap.totalHours}</span></div>
          <div className="summary-row"><span className="k">Timeline</span><span className="v">{data.profile.weeks} weeks</span></div>
        </div>
        <div className="divider" />
        <div className="eyebrow">Try asking</div>
        <div className="suggest-q">
          {STARTERS.map((s) => (
            <button key={s} onClick={() => send(s)}>{s}</button>
          ))}
        </div>
        <div className="hint" style={{ marginTop: 14, lineHeight: 1.55 }}>
          <Icon name="shield" size={11} /> The agent refuses salary predictions and will not invent
          experience you did not provide.
        </div>
      </aside>
    </div>
  )
}

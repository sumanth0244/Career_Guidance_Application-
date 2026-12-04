import React from 'react'
import { Icon, Badge } from './ui.jsx'

const THEME_ICON = {
  intro: 'spark',
  score: 'gauge',
  gaps: 'target',
  roadmap: 'route',
  focus: 'hammer',
  cadence: 'calendar',
  proof: 'rocket',
}

function pickVoice() {
  if (typeof window === 'undefined' || !window.speechSynthesis) return null
  const voices = window.speechSynthesis.getVoices()
  if (!voices.length) return null
  const prefer = [
    /Google UK English Female/i,
    /Samantha/i,
    /Microsoft Aria/i,
    /Google US English/i,
    /en-GB/i,
    /en-US/i,
  ]
  for (const p of prefer) {
    const v = voices.find((x) => p.test(x.name) || p.test(x.lang))
    if (v) return v
  }
  return voices.find((v) => v.lang?.startsWith('en')) || voices[0]
}

export default function VideoPlayer({ video, profile }) {
  const scenes = video.scenes || []
  const [index, setIndex] = React.useState(0)
  const [playing, setPlaying] = React.useState(false)
  const [progress, setProgress] = React.useState(0)
  const [supported, setSupported] = React.useState(true)
  const [muted, setMuted] = React.useState(false)
  const tickRef = React.useRef(null)
  const startedAt = React.useRef(0)

  const scene = scenes[index] || scenes[0]
  const total = video.totalDuration || scenes.reduce((a, s) => a + (s.duration || 0), 0)

  React.useEffect(() => {
    if (typeof window === 'undefined') return
    setSupported('speechSynthesis' in window)
    if (window.speechSynthesis) {
      const warm = () => window.speechSynthesis.getVoices()
      window.speechSynthesis.onvoiceschanged = warm
      warm()
    }
  }, [])

  const stop = React.useCallback(() => {
    if (typeof window !== 'undefined' && window.speechSynthesis) window.speechSynthesis.cancel()
    if (tickRef.current) clearInterval(tickRef.current)
    tickRef.current = null
  }, [])

  React.useEffect(() => () => stop(), [stop])

  const speak = React.useCallback((text) => {
    if (!supported || muted) return
    window.speechSynthesis.cancel()
    const u = new SpeechSynthesisUtterance(text)
    const v = pickVoice()
    if (v) u.voice = v
    u.rate = 1.02
    u.pitch = 1.0
    u.volume = 1
    window.speechSynthesis.speak(u)
  }, [supported, muted])

  const runTimer = React.useCallback((duration) => {
    if (tickRef.current) clearInterval(tickRef.current)
    startedAt.current = Date.now()
    tickRef.current = setInterval(() => {
      const p = Math.min(1, (Date.now() - startedAt.current) / (duration * 1000))
      setProgress(p)
      if (p >= 1) {
        clearInterval(tickRef.current)
        tickRef.current = null
      }
    }, 90)
  }, [])

  const playScene = React.useCallback((i, autoplay = true) => {
    const s = scenes[i]
    if (!s) return
    stop()
    setIndex(i)
    setProgress(0)
    runTimer(s.duration)
    if (autoplay) speak(s.narration)
  }, [scenes, speak, runTimer, stop])

  const play = () => {
    setPlaying(true)
    playScene(index, true)
  }

  const pause = () => {
    setPlaying(false)
    stop()
  }

  React.useEffect(() => {
    if (!playing) return
    if (progress < 1) return
    const t = setTimeout(() => {
      if (index < scenes.length - 1) playScene(index + 1, true)
      else { setPlaying(false); stop() }
    }, 700)
    return () => clearTimeout(t)
  }, [progress, playing, index, scenes.length, playScene, stop])

  const next = () => { const i = Math.min(index + 1, scenes.length - 1); setPlaying(false); stop(); setIndex(i); setProgress(0) }
  const prev = () => { const i = Math.max(index - 1, 0); setPlaying(false); stop(); setIndex(i); setProgress(0) }

  const elapsedBefore = scenes.slice(0, index).reduce((a, s) => a + (s.duration || 0), 0)
  const clock = (sec) => `${Math.floor(sec / 60)}:${String(Math.floor(sec % 60)).padStart(2, '0')}`

  const exportScript = () => {
    const lines = [
      video.title,
      video.subtitle,
      '',
      `Narration script — ${total}s, ${scenes.length} scenes`,
      `Voice: ${video.voice}`,
      '',
    ]
    scenes.forEach((s, i) => {
      lines.push(`[${i + 1}. ${s.title}]  (${s.duration}s)`)
      lines.push(s.narration)
      lines.push('On screen: ' + (s.onScreen || []).join(' · '))
      lines.push('')
    })
    lines.push('—')
    lines.push(video.disclaimer)
    const blob = new Blob([lines.join('\n')], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `skillforge-video-script-${(profile?.name || 'learner').toLowerCase().replace(/\s+/g, '-')}.txt`
    a.click()
    URL.revokeObjectURL(url)
  }

  if (!scene) return null

  return (
    <div>
      <div className="video-shell">
        <div>
          <div className="video-stage">
            <div className={`video-bg ${scene.visual?.theme || 'aurora'}`} />
            <div className="video-grid-lines" />
            <div style={{ position: 'absolute', top: 26, left: 30, right: 30, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div className="row gap-8">
                <span style={{ width: 26, height: 26, borderRadius: 8, display: 'grid', placeItems: 'center', background: 'rgba(255,255,255,.1)', border: '1px solid rgba(255,255,255,.16)' }}>
                  <Icon name={THEME_ICON[scene.type] || 'spark'} size={14} />
                </span>
                <span className="tiny" style={{ letterSpacing: '.14em', textTransform: 'uppercase', color: 'rgba(255,255,255,.6)' }}>
                  SkillForge brief
                </span>
              </div>
              <span className="tiny mono" style={{ color: 'rgba(255,255,255,.55)' }}>
                {String(index + 1).padStart(2, '0')} / {String(scenes.length).padStart(2, '0')}
              </span>
            </div>

            <div style={{ position: 'relative' }}>
              <div className="video-kicker">{scene.kicker}</div>
              <h2 className="video-title">{scene.title}</h2>
              <div className="video-onscreen">
                {(scene.onScreen || []).map((o, i) => <div key={i}>{o}</div>)}
              </div>
              <div className="video-caption">{scene.caption || scene.narration}</div>
            </div>

            <div className="video-controls">
              <button className="icon-btn" onClick={prev} disabled={index === 0} aria-label="Previous scene">
                <Icon name="arrowLeft" size={15} />
              </button>
              <button className="btn btn-primary btn-sm" onClick={playing ? pause : play} style={{ minWidth: 92 }}>
                <Icon name={playing ? 'pause' : 'play'} size={14} /> {playing ? 'Pause' : 'Play'}
              </button>
              <button className="icon-btn" onClick={next} disabled={index === scenes.length - 1} aria-label="Next scene">
                <Icon name="arrowRight" size={15} />
              </button>
              <div className="video-progress" onClick={(e) => {
                const r = e.currentTarget.getBoundingClientRect()
                const p = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width))
                stop(); setProgress(p); startedAt.current = Date.now() - p * scene.duration * 1000
                runTimer(scene.duration * (1 - p))
              }}>
                <i style={{ width: `${progress * 100}%` }} />
              </div>
              <div className="video-time">{clock(elapsedBefore + progress * scene.duration)} / {clock(total)}</div>
              <button className="icon-btn" onClick={() => { setMuted((m) => !m); if (!muted) window.speechSynthesis?.cancel() }}
                aria-label={muted ? 'Unmute narration' : 'Mute narration'} title={muted ? 'Narration off' : 'Narration on'}>
                <Icon name={muted ? 'close' : 'message'} size={14} />
              </button>
            </div>
          </div>

          <div className="row-between" style={{ marginTop: 14, flexWrap: 'wrap', gap: 10 }}>
            <div className="row gap-8">
              <Badge tone="violet"><Icon name="video" size={11} /> {scenes.length} scenes</Badge>
              <Badge tone="cyan">{clock(total)} runtime</Badge>
              <Badge tone="neutral"><Icon name="message" size={11} /> {supported ? 'browser narration' : 'captions only'}</Badge>
            </div>
            <button className="btn btn-ghost btn-sm" onClick={exportScript}>
              <Icon name="download" size={14} /> Export script
            </button>
          </div>

          {!supported && (
            <div className="hint" style={{ marginTop: 10 }}>
              This browser has no speech synthesis, so the brief plays as timed captions. The script export has the full narration.
            </div>
          )}
        </div>

        <aside>
          <div className="row-between" style={{ marginBottom: 10 }}>
            <div style={{ fontFamily: 'var(--display)', fontSize: 14, fontWeight: 600 }}>Storyboard</div>
            <span className="tiny muted">{scenes.length} scenes</span>
          </div>
          <div className="scene-list">
            {scenes.map((s, i) => (
              <button key={s.id || i} className={`scene-item ${i === index ? 'on' : ''}`}
                onClick={() => { setPlaying(false); stop(); setIndex(i); setProgress(0) }}>
                <span className="scene-idx">{String(i + 1).padStart(2, '0')}</span>
                <span style={{ minWidth: 0 }}>
                  <span className="scene-t" style={{ display: 'block' }}>{s.title}</span>
                  <span className="scene-d" style={{ display: 'block' }}>{s.kicker} · {s.duration}s</span>
                </span>
              </button>
            ))}
          </div>
          <div className="divider" />
          <div className="tiny muted" style={{ lineHeight: 1.6 }}>
            <Icon name="info" size={11} /> {video.disclaimer}
          </div>
        </aside>
      </div>

      <div className="card" style={{ marginTop: 18 }}>
        <div className="row-between" style={{ marginBottom: 12 }}>
          <div className="eyebrow" style={{ marginBottom: 0 }}>Full narration script</div>
          <span className="tiny muted">{video.voice}</span>
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12, maxHeight: 320, overflowY: 'auto', paddingRight: 6 }}>
          {scenes.map((s, i) => (
            <div key={i} style={{ display: 'flex', gap: 12 }}>
              <span className="mono" style={{ color: 'var(--violet-soft)', flexShrink: 0 }}>{String(i + 1).padStart(2, '0')}</span>
              <div>
                <div style={{ fontSize: 12.5, fontWeight: 600, marginBottom: 2 }}>{s.title}</div>
                <div style={{ fontSize: 12.5, color: 'var(--muted)', lineHeight: 1.6 }}>{s.narration}</div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

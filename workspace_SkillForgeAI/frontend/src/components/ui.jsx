import React from 'react'

/* ------------------------------------------------------------------ icons */
const P = {
  spark: <><path d="M12 3v4M12 17v4M3 12h4M17 12h4M5.6 5.6l2.8 2.8M15.6 15.6l2.8 2.8M18.4 5.6l-2.8 2.8M8.4 15.6l-2.8 2.8" /><circle cx="12" cy="12" r="2.4" /></>,
  chart: <><path d="M4 20V10M10 20V4M16 20v-7M22 20H2" /></>,
  cpu: <><rect x="6" y="6" width="12" height="12" rx="2" /><path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3" /><rect x="10" y="10" width="4" height="4" rx="1" /></>,
  layout: <><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M3 9h18M9 9v11" /></>,
  server: <><rect x="3" y="4" width="18" height="7" rx="2" /><rect x="3" y="13" width="18" height="7" rx="2" /><path d="M7 7.5h.01M7 16.5h.01" /></>,
  layers: <><path d="M12 3l9 5-9 5-9-5 9-5Z" /><path d="M3 12l9 5 9-5M3 16l9 5 9-5" /></>,
  cloud: <><path d="M7 18a4 4 0 0 1-.6-7.96A6 6 0 0 1 18 9.5a3.5 3.5 0 0 1 .5 6.96" /><path d="M12 12v7M9 16l3 3 3-3" /></>,
  shield: <><path d="M12 3l8 3v6c0 4.5-3.2 7.8-8 9-4.8-1.2-8-4.5-8-9V6l8-3Z" /><path d="M9 12l2 2 4-4" /></>,
  compass: <><circle cx="12" cy="12" r="9" /><path d="M15.5 8.5l-2 5-5 2 2-5 5-2Z" /></>,
  pen: <><path d="M4 20l4-1 10-10a2.8 2.8 0 0 0-4-4L4 15l-1 5Z" /><path d="M13 6l5 5" /></>,
  bar: <><path d="M4 20V13M9 20V8M14 20v-5M19 20V5" /></>,
  target: <><circle cx="12" cy="12" r="9" /><circle cx="12" cy="12" r="5" /><circle cx="12" cy="12" r="1.4" /></>,
  route: <><circle cx="6" cy="6" r="2.5" /><circle cx="18" cy="18" r="2.5" /><path d="M8.5 6H14a4 4 0 0 1 0 8h-4a4 4 0 0 0 0 8h5.5" /></>,
  hammer: <><path d="M14 4l6 6-3 3-6-6 3-3Z" /><path d="M11 7L4 14l3 3 7-7" /><path d="M4 20l3-3" /></>,
  calendar: <><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M3 10h18M8 3v4M16 3v4" /></>,
  rocket: <><path d="M12 15c-2 0-3-1-3-3 0-4 3-8 8-9 0 5-2 9-5 12Z" /><path d="M9 12H5l2-4h3M12 15v4l4-2v-3" /><circle cx="14.5" cy="7.5" r="1.2" /><path d="M7 17c-1 1-1 3-1 3s2 0 3-1" /></>,
  gauge: <><path d="M4 18a8 8 0 1 1 16 0" /><path d="M12 18l4-5" /><circle cx="12" cy="18" r="1.4" /></>,
  check: <path d="M4 12l5 5L20 6" />,
  arrowRight: <><path d="M4 12h16M14 6l6 6-6 6" /></>,
  arrowLeft: <><path d="M20 12H4M10 6l-6 6 6 6" /></>,
  download: <><path d="M12 3v12M7 10l5 5 5-5" /><path d="M4 19h16" /></>,
  play: <path d="M8 5l11 7-11 7V5Z" />,
  pause: <><rect x="6" y="5" width="4" height="14" rx="1" /><rect x="14" y="5" width="4" height="14" rx="1" /></>,
  chevronDown: <path d="M6 9l6 6 6-6" />,
  chevronRight: <path d="M9 6l6 6-6 6" />,
  close: <path d="M6 6l12 12M18 6L6 18" />,
  plus: <path d="M12 5v14M5 12h14" />,
  search: <><circle cx="11" cy="11" r="7" /><path d="M20 20l-4-4" /></>,
  edit: <><path d="M4 20h4l11-11a2.8 2.8 0 0 0-4-4L4 16v4Z" /><path d="M13 6l5 5" /></>,
  refresh: <><path d="M20 11a8 8 0 1 0-2 6" /><path d="M20 4v7h-7" /></>,
  message: <><path d="M21 12a8 8 0 0 1-8 8H4l2-4a8 8 0 1 1 15-4Z" /><path d="M8 11h8M8 14h5" /></>,
  info: <><circle cx="12" cy="12" r="9" /><path d="M12 11v5M12 8h.01" /></>,
  lock: <><rect x="4" y="10" width="16" height="11" rx="2" /><path d="M8 10V7a4 4 0 0 1 8 0v3" /></>,
  clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
  book: <><path d="M4 5a2 2 0 0 1 2-2h13v18H6a2 2 0 0 0-2 2V5Z" /><path d="M4 19h15" /></>,
  video: <><rect x="3" y="6" width="13" height="12" rx="2" /><path d="M16 10l5-3v10l-5-3" /></>,
  code: <><path d="M8 8l-4 4 4 4M16 8l4 4-4 4M14 4l-4 16" /></>,
  alert: <><path d="M12 3l9 17H3L12 3Z" /><path d="M12 9v5M12 17h.01" /></>,
  star: <path d="M12 3l2.8 5.7 6.2.9-4.5 4.4 1 6.2-5.5-2.9-5.5 2.9 1-6.2L3 9.6l6.2-.9L12 3Z" />,
  user: <><circle cx="12" cy="8" r="4" /><path d="M4 21a8 8 0 0 1 16 0" /></>,
  github: <><path d="M9 19c-4 1.5-4-2.5-6-3m12 5v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1-.3-3.4 1.3a11.6 11.6 0 0 0-6 0C6.8 2.8 5.8 3.1 5.8 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4.4 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21" /></>,
  linkedin: <><rect x="3" y="3" width="18" height="18" rx="3" /><path d="M8 10v7M8 7v.01M12 17v-4a2 2 0 0 1 4 0v4M12 10v7" /></>,
  activity: <><path d="M3 12h4l3 8 4-16 3 8h4" /></>,
  trendUp: <><path d="M3 17l6-6 4 4 8-8" /><path d="M15 7h6v6" /></>,
  link: <><path d="M10 13a5 5 0 0 0 7 0l2-2a5 5 0 0 0-7-7l-1 1" /><path d="M14 11a5 5 0 0 0-7 0l-2 2a5 5 0 0 0 7 7l1-1" /></>,
  eye: <><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z" /><circle cx="12" cy="12" r="3" /></>,
  map: <><path d="M9 4L3 6v14l6-2 6 2 6-2V4l-6 2-6-2Z" /><path d="M9 4v14M15 6v14" /></>,
  briefcase: <><rect x="3" y="7" width="18" height="13" rx="2" /><path d="M9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2M3 12h18" /></>,
  brain: <><path d="M9 4a3 3 0 0 0-3 3 3 3 0 0 0-1 5.8V15a3 3 0 0 0 3 3h1V4H9Z" /><path d="M15 4a3 3 0 0 1 3 3 3 3 0 0 1 1 5.8V15a3 3 0 0 1-3 3h-1V4Z" /><path d="M12 4v14" /></>,
  sparkles: <><path d="M12 3l1.6 4.4L18 9l-4.4 1.6L12 15l-1.6-4.4L6 9l4.4-1.6L12 3Z" /><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8L19 15Z" /></>,
}

export function Icon({ name, size = 18, className = '', strokeWidth = 1.8 }) {
  const path = P[name] || P.spark
  return (
    <svg
      width={size} height={size} viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth={strokeWidth} strokeLinecap="round" strokeLinejoin="round"
      className={`icon ${className}`} aria-hidden="true"
    >
      {path}
    </svg>
  )
}

export function Logo({ compact = false }) {
  return (
    <div className="logo">
      <div className="logo-mark"><Icon name="sparkles" size={20} strokeWidth={2} /></div>
      {!compact && (
        <div className="logo-type">
          <span>SkillForge</span><span className="logo-ai">AI</span>
        </div>
      )}
    </div>
  )
}

/* ------------------------------------------------------------------ ring */
export function ScoreRing({ value, size = 168, stroke = 13, label = 'readiness', suffix = '/100' }) {
  const r = (size - stroke) / 2
  const c = 2 * Math.PI * r
  const pct = Math.max(0, Math.min(100, value))
  const id = React.useId()
  return (
    <div className="ring" style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`}>
        <defs>
          <linearGradient id={id} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#7c5cff" />
            <stop offset="55%" stopColor="#22d3ee" />
            <stop offset="100%" stopColor="#a3e635" />
          </linearGradient>
        </defs>
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="rgba(255,255,255,.08)" strokeWidth={stroke} />
        <circle
          cx={size / 2} cy={size / 2} r={r} fill="none" stroke={`url(#${id})`} strokeWidth={stroke}
          strokeLinecap="round" strokeDasharray={`${(c * pct) / 100} ${c}`}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
          style={{ transition: 'stroke-dasharray 1s cubic-bezier(.2,.8,.2,1)' }}
        />
      </svg>
      <div className="ring-center">
        <div className="ring-value">{value}<span>{suffix}</span></div>
        <div className="ring-label">{label}</div>
      </div>
    </div>
  )
}

/* ------------------------------------------------------------------ radar */
export function Radar({ rows, size = 300 }) {
  const data = [...rows].sort((a, b) => b.weight - a.weight).slice(0, 8)
  if (data.length < 3) return null
  const cx = size / 2, cy = size / 2, R = size * 0.32
  const n = data.length
  const angle = (i) => (-Math.PI / 2) + (i * 2 * Math.PI) / n
  const pt = (i, v) => [cx + Math.cos(angle(i)) * R * v, cy + Math.sin(angle(i)) * R * v]
  const poly = (vals) => vals.map((v, i) => pt(i, v).join(',')).join(' ')
  const rings = [0.25, 0.5, 0.75, 1]
  return (
    <svg width="100%" height={size} viewBox={`0 0 ${size} ${size}`} className="radar" role="img" aria-label="Skill coverage radar">
      {rings.map((r) => (
        <polygon key={r} points={poly(data.map(() => r))} fill="none" stroke="rgba(255,255,255,.08)" strokeWidth="1" />
      ))}
      {data.map((_, i) => {
        const [x, y] = pt(i, 1)
        return <line key={i} x1={cx} y1={cy} x2={x} y2={y} stroke="rgba(255,255,255,.07)" />
      })}
      <polygon points={poly(data.map((d) => Math.min(1, d.required)))} fill="none" stroke="rgba(34,211,238,.55)" strokeDasharray="4 4" strokeWidth="1.4" />
      <polygon points={poly(data.map((d) => Math.min(1, d.current)))} fill="rgba(124,92,255,.28)" stroke="#a78bfa" strokeWidth="2" />
      {data.map((d, i) => {
        const [x, y] = pt(i, 1.19)
        const anchor = Math.abs(x - cx) < 8 ? 'middle' : x > cx ? 'start' : 'end'
        return (
          <text key={d.id} x={x} y={y} textAnchor={anchor} dominantBaseline="middle" className="radar-label">
            {d.name.length > 15 ? d.name.slice(0, 14) + '…' : d.name}
          </text>
        )
      })}
    </svg>
  )
}

/* ------------------------------------------------------------------ bits */
export function Badge({ children, tone = 'neutral', className = '' }) {
  return <span className={`badge badge-${tone} ${className}`}>{children}</span>
}

export function DemandDots({ value }) {
  return (
    <span className="dots" title={`Market demand ${value}/5`}>
      {[1, 2, 3, 4, 5].map((i) => <i key={i} className={i <= value ? 'on' : ''} />)}
    </span>
  )
}

export function LevelBar({ current, required, height = 7 }) {
  return (
    <div className="levelbar" style={{ height }}>
      <div className="levelbar-fill" style={{ width: `${Math.min(100, current * 100)}%` }} />
      <div className="levelbar-req" style={{ left: `${Math.min(100, required * 100)}%` }} title={`Required: ${Math.round(required * 100)}%`} />
    </div>
  )
}

export function Stat({ icon, label, value, sub, tone = '' }) {
  return (
    <div className={`stat ${tone}`}>
      <div className="stat-icon"><Icon name={icon} size={18} /></div>
      <div>
        <div className="stat-value">{value}</div>
        <div className="stat-label">{label}</div>
        {sub && <div className="stat-sub">{sub}</div>}
      </div>
    </div>
  )
}

export function SectionHead({ eyebrow, title, sub, right }) {
  return (
    <div className="section-head">
      <div>
        {eyebrow && <div className="eyebrow">{eyebrow}</div>}
        <h2>{title}</h2>
        {sub && <p>{sub}</p>}
      </div>
      {right}
    </div>
  )
}

export function Confidence({ level }) {
  const tone = level === 'high' ? 'good' : level === 'medium' ? 'warn' : 'bad'
  return <Badge tone={tone}><Icon name="info" size={12} /> {level} confidence</Badge>
}

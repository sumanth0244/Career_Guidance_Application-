import React from 'react'
import { analyzeDeveloper, disconnectLinkedIn, getDeveloperStatus, getLinkedInConnectUrl } from '../api.js'

function Metric({ label, value, hint }) {
  return <div className="dev-metric"><span>{label}</span><strong>{value ?? '—'}</strong>{hint && <small>{hint}</small>}</div>
}

export default function DeveloperIntelligence({ onBack }) {
  const [username, setUsername] = React.useState('')
  const [status, setStatus] = React.useState(null)
  const [data, setData] = React.useState(null)
  const [loading, setLoading] = React.useState(false)
  const [error, setError] = React.useState('')

  const refreshStatus = React.useCallback(async () => {
    try { setStatus(await getDeveloperStatus()) } catch (e) { setError(e.message) }
  }, [])

  React.useEffect(() => {
    refreshStatus()
    const params = new URLSearchParams(window.location.search)
    if (params.get('linkedin') === 'connected') {
      window.history.replaceState({}, '', window.location.pathname)
      setTimeout(refreshStatus, 150)
    }
    if (params.get('linkedin_error')) setError(`LinkedIn connection failed: ${params.get('linkedin_error')}`)
  }, [refreshStatus])

  const runAnalysis = async (event) => {
    event.preventDefault()
    if (!username.trim()) return
    setLoading(true); setError(''); setData(null)
    try { setData(await analyzeDeveloper(username.trim())) }
    catch (e) { setError(e.message || 'Unable to analyze this GitHub account.') }
    finally { setLoading(false) }
  }

  const disconnect = async () => {
    try { await disconnectLinkedIn(); await refreshStatus() }
    catch (e) { setError(e.message) }
  }

  return (
    <main className="dev-page">
      <div className="dev-shell">
        <button className="dev-back" onClick={onBack}>← Back to SkillForge AI</button>
        <div className="dev-hero">
          <div>
            <div className="dev-eyebrow">SKILLFORGE AI · NEW AGENT</div>
            <h1>Developer Intelligence</h1>
            <p>Turn your public GitHub footprint and authorized LinkedIn profile into a clearer picture of your technical skills, activity and portfolio.</p>
          </div>
          <div className="dev-orb">⌘</div>
        </div>

        <section className="dev-connect-grid">
          <article className="dev-panel">
            <div className="dev-platform-head"><span className="dev-platform-icon github-mark">GH</span><div><h2>GitHub</h2><p>Public developer data</p></div><span className="dev-status connected">API ready</span></div>
            <form onSubmit={runAnalysis} className="dev-form">
              <label htmlFor="github-username">GitHub username</label>
              <div className="dev-input-row"><input id="github-username" value={username} onChange={e => setUsername(e.target.value)} placeholder="e.g. torvalds" maxLength={39} required /><button className="dev-primary" disabled={loading}>{loading ? 'Analyzing…' : 'Analyze developer'}</button></div>
              <small>Fetches public profile, repositories, languages, topics and a limited sample of recent public events.</small>
            </form>
          </article>

          <article className="dev-panel">
            <div className="dev-platform-head"><span className="dev-platform-icon linkedin-mark">in</span><div><h2>LinkedIn</h2><p>Member-authorized profile</p></div><span className={`dev-status ${status?.linkedin_connected ? 'connected' : 'pending'}`}>{status?.linkedin_connected ? 'Connected' : 'Optional'}</span></div>
            {status?.linkedin_connected ? (
              <div className="dev-linkedin-user"><img src={status.linkedin_profile?.picture || ''} alt="" /><div><strong>{status.linkedin_profile?.name || 'LinkedIn member'}</strong><small>{status.linkedin_profile?.email || 'Authorized profile'}</small></div><button className="dev-secondary" onClick={disconnect}>Disconnect</button></div>
            ) : (
              <div className="dev-linkedin-copy"><p>Connect your own LinkedIn account to add the basic profile fields approved for this app. LinkedIn access is limited by the permissions granted to your application.</p><a className="dev-secondary link-button" href={getLinkedInConnectUrl()}>Connect LinkedIn ↗</a></div>
            )}
            {!status?.linkedin_configured && <small className="dev-config-note">Setup required: add LinkedIn OAuth credentials to backend/.env.</small>}
          </article>
        </section>

        {error && <div className="dev-error" role="alert">{error}</div>}
        {loading && <div className="dev-loading"><span className="dev-spinner"/> Fetching live data from GitHub and preparing your analysis…</div>}

        {data && <section className="dev-results">
          {data.notice && <div className="dev-error" role="status">{data.notice}</div>}
          <div className="dev-profile-card">
            <img src={data.developer.avatar_url} alt="GitHub avatar" />
            <div className="dev-profile-info"><h2>{data.developer.name}</h2><a href={data.developer.profile_url} target="_blank" rel="noreferrer">@{data.developer.username} ↗</a><p>{data.developer.bio || 'No public bio provided.'}</p><small>{data.developer.location || 'Location not specified'} {data.developer.company ? ` · ${data.developer.company}` : ''}</small></div>
            <span className="dev-activity-pill">{data.metrics.activity_level} activity</span>
          </div>

          <div className="dev-metrics-grid">
            <Metric label="Public repositories" value={data.developer.public_repositories} />
            <Metric label="Repositories analyzed" value={data.metrics.repositories_analyzed} />
            <Metric label="Push events sampled" value={data.metrics.push_events} />
            <Metric label="Commits in event sample" value={data.metrics.commit_count_in_sampled_pushes} />
            <Metric label="Pull request events" value={data.metrics.pull_request_events} />
            <Metric label="Followers" value={data.developer.followers} />
          </div>

          {data.linkedin && <article className="dev-panel" style={{ marginBottom: 18 }}><h2>LinkedIn profile (authorized)</h2><p className="dev-muted">Basic fields returned by LinkedIn OpenID Connect for the member who connected this app.</p><div className="dev-linkedin-user" style={{ marginTop: 14 }}>{data.linkedin.picture && <img src={data.linkedin.picture} alt="LinkedIn profile" />}<div><strong>{data.linkedin.name || 'LinkedIn member'}</strong><small>{data.linkedin.email || 'Email not shared'}</small></div></div></article>}

          <div className="dev-two-col">
            <article className="dev-panel"><h2>Technology signals</h2><p className="dev-muted">Inferred from repository language metadata and topics — not a verified proficiency test.</p>
              {data.skills_detected.length ? <div className="dev-chip-list">{data.skills_detected.map((s, i) => <span className="dev-chip" key={`${s.name}-${i}`}><strong>{s.name}</strong><small>{s.evidence}</small></span>)}</div> : <p>No language or topic signals found in public repositories.</p>}
            </article>
            <article className="dev-panel"><h2>Activity breakdown</h2>
              {data.event_breakdown.length ? data.event_breakdown.slice(0, 7).map(e => <div className="dev-bar-row" key={e.type}><span>{e.type.replace('Event', '')}</span><div><i style={{ width: `${Math.max(4, e.count / Math.max(...data.event_breakdown.map(x => x.count)) * 100)}%` }} /></div><b>{e.count}</b></div>) : <p>No public events in the sampled feed.</p>}
            </article>
          </div>

          <div className="dev-two-col">
            <article className="dev-panel"><h2>Developer strengths</h2><ul className="dev-insight-list">{data.strengths.map((x, i) => <li key={i}>{x}</li>)}</ul></article>
            <article className="dev-panel"><h2>Recommended next steps</h2><ul className="dev-insight-list">{data.recommendations.map((x, i) => <li key={i}>{x}</li>)}</ul></article>
          </div>

          <article className="dev-panel"><div className="dev-section-head"><div><h2>Recently updated repositories</h2><p className="dev-muted">Latest public repositories returned by GitHub.</p></div><span className="dev-updated">Updated {new Date(data.generated_at).toLocaleString()}</span></div>
            <div className="dev-repo-list">{data.recent_repositories.map(repo => <div className="dev-repo" key={repo.name}><div><a href={repo.url} target="_blank" rel="noreferrer">{repo.name} ↗</a><p>{repo.description || 'No description provided.'}</p><div className="dev-repo-meta">{repo.language && <span>{repo.language}</span>}<span>★ {repo.stars}</span><span>⑂ {repo.forks}</span>{repo.topics.slice(0, 3).map(t => <span key={t}>{t}</span>)}</div></div><small>{repo.pushed_at ? new Date(repo.pushed_at).toLocaleDateString() : '—'}</small></div>)}</div>
          </article>

          <details className="dev-panel dev-limitations"><summary>Data coverage and limitations</summary><ul>{data.limitations.map((x, i) => <li key={i}>{x}</li>)}</ul></details>
        </section>}

        {!data && !loading && <div className="dev-empty"><div>⌁</div><h2>Your developer insights will appear here</h2><p>Enter a GitHub username and run the agent. Connect LinkedIn to enrich the profile with the fields your app is authorized to access.</p></div>}
        <footer className="dev-footer">SkillForge AI · Data is fetched from official APIs. Analysis is indicative, not a formal assessment of skill or employment suitability.</footer>
      </div>
    </main>
  )
}

import React from 'react'
import { Icon, Badge } from '../components/ui.jsx'

export default function OnboardingSources({ student, onSubmitSources, onBack, busy }) {
  const [linkedinUrl, setLinkedinUrl] = React.useState('')
  const [linkedinToken, setLinkedinToken] = React.useState('')
  const [linkedinFile, setLinkedinFile] = React.useState(null)
  const [linkedinData, setLinkedinData] = React.useState('')
  const [githubInput, setGithubInput] = React.useState('')
  const [githubToken, setGithubToken] = React.useState('')
  const [resumeFile, setResumeFile] = React.useState(null)
  const [err, setErr] = React.useState('')

  const readBase64 = (file) =>
    new Promise((resolve, reject) => {
      const reader = new FileReader()
      reader.onload = () => resolve(String(reader.result || '').split(',')[1] || '')
      reader.onerror = reject
      reader.readAsDataURL(file)
    })

  const handleResume = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setErr('Resume must be a PDF file (.pdf).')
      return
    }
    if (file.size > 10 * 1024 * 1024) {
      setErr('Resume PDF must be 10MB or smaller.')
      return
    }
    const base64 = await readBase64(file)
    setResumeFile({ name: file.name, size: file.size, base64 })
    setErr('')
  }

  const handleLinkedInFile = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    if (!/\.(json|csv|zip)$/i.test(file.name)) {
      setErr('LinkedIn export must be a .zip, .csv, or .json file.')
      return
    }
    if (file.size > 10 * 1024 * 1024) {
      setErr('LinkedIn export must be 10MB or smaller.')
      return
    }
    const base64 = await readBase64(file)
    setLinkedinFile({ name: file.name, size: file.size, base64 })
    setErr('')
  }

  const hasLinkedinExportOrToken = Boolean(linkedinFile || linkedinData.trim() || linkedinToken.trim())
  const hasLinkedinUrlOnly = Boolean(linkedinUrl.trim() && !hasLinkedinExportOrToken)
  const hasGithub = Boolean(githubInput.trim())
  const hasResume = Boolean(resumeFile)

  const submit = () => {
    if (!linkedinUrl.trim() && !hasLinkedinExportOrToken && !hasGithub && !hasResume) {
      setErr('Please connect at least one source (Resume PDF, GitHub, or LinkedIn) to start profile extraction.')
      return
    }
    setErr('')
    const ghRaw = githubInput.trim()
    const ghUrl = ghRaw ? (ghRaw.startsWith('http') ? ghRaw : `https://github.com/${ghRaw.replace(/^@/, '')}`) : undefined
    const ghUser = ghRaw
      ? ghRaw.replace(/^https?:\/\/(www\.)?github\.com\//i, '').replace(/^@/, '').split(/[/?#]/)[0]
      : undefined
    const liRaw = linkedinUrl.trim()
    const liUrl = liRaw ? (liRaw.startsWith('http') ? liRaw : `https://www.linkedin.com/in/${liRaw}`) : undefined

    onSubmitSources({
      linkedin_url: liUrl,
      linkedin_access_token: linkedinToken.trim() || undefined,
      linkedin_data: linkedinData.trim() || undefined,
      linkedin_file_base64: linkedinFile?.base64,
      linkedin_file_name: linkedinFile?.name,
      github_username: ghUser || undefined,
      github_url: ghUrl,
      github_token: githubToken.trim() || undefined,
      resume_file_base64: resumeFile?.base64,
      resume_file_name: resumeFile?.name,
    })
  }

  return (
    <main className="intake">
      <div className="wrap">
        <div className="intake-head">
          {onBack && (
            <button className="btn btn-ghost btn-sm" onClick={onBack} style={{ marginBottom: 18 }}>
              <Icon name="arrowLeft" size={14} /> Back
            </button>
          )}
          <div className="eyebrow">Step 1 of 4 · Student Intelligence Onboarding</div>
          <h1>Let&apos;s Build Your Student Profile</h1>
          <p>
            Connect your professional profiles and upload your resume so our AI agents can understand
            your skills, education, experience and projects.
          </p>
        </div>

        <div className="col gap-16" style={{ maxWidth: 860 }}>
          {/* Source 1: LinkedIn */}
          <section className="form-section">
            <div className="row-between wrap-flex" style={{ marginBottom: 12 }}>
              <div className="row gap-10">
                <div className="form-step">1</div>
                <div>
                  <h3>LinkedIn</h3>
                  <p className="muted tiny">Connect via authorized OAuth token, personal data export (ZIP/CSV/JSON), or URL.</p>
                </div>
              </div>
              <Badge tone={hasLinkedinExportOrToken ? 'good' : hasLinkedinUrlOnly ? 'warn' : 'neutral'}>
                {hasLinkedinExportOrToken ? 'Export / Auth Ready' : hasLinkedinUrlOnly ? 'URL Only (Limited)' : 'Optional'}
              </Badge>
            </div>

            <div className="grid-2" style={{ gap: 12 }}>
              <div className="field">
                <label className="label" htmlFor="ob-li-url">LinkedIn Profile URL</label>
                <input id="ob-li-url" className="input" placeholder="https://www.linkedin.com/in/your-name"
                  value={linkedinUrl} onChange={(e) => setLinkedinUrl(e.target.value)} />
              </div>
              <div className="field">
                <label className="label" htmlFor="ob-li-file">Upload LinkedIn Data Export (ZIP, CSV, or JSON)</label>
                <input id="ob-li-file" className="input" type="file" accept=".zip,.csv,.json" onChange={handleLinkedInFile} />
                {linkedinFile && <div className="hint">Selected: <strong>{linkedinFile.name}</strong></div>}
              </div>
            </div>

            <div className="grid-2" style={{ gap: 12, marginTop: 8 }}>
              <div className="field">
                <label className="label" htmlFor="ob-li-token">Authorized LinkedIn OAuth 2.0 Token <span className="muted">(optional)</span></label>
                <input id="ob-li-token" className="input" type="password" placeholder="Paste OAuth access token if authorized"
                  value={linkedinToken} onChange={(e) => setLinkedinToken(e.target.value)} />
              </div>
              <div className="field">
                <label className="label" htmlFor="ob-li-json">Or Paste LinkedIn Export JSON <span className="muted">(optional)</span></label>
                <input id="ob-li-json" className="input" placeholder='{"firstName": "...", "lastName": "..."}'
                  value={linkedinData} onChange={(e) => setLinkedinData(e.target.value)} />
              </div>
            </div>

            {hasLinkedinUrlOnly && (
              <div className="proof-note" style={{ marginTop: 10 }}>
                <Icon name="info" size={15} />
                <div>
                  A LinkedIn URL alone does not allow unrestricted extraction. Upload your LinkedIn ZIP/CSV export or provide an authorized OAuth token for full extraction; otherwise missing details will be asked conversationally.
                </div>
              </div>
            )}
          </section>

          {/* Source 2: GitHub */}
          <section className="form-section">
            <div className="row-between wrap-flex" style={{ marginBottom: 12 }}>
              <div className="row gap-10">
                <div className="form-step">2</div>
                <div>
                  <h3>GitHub</h3>
                  <p className="muted tiny">Fetches public profile, repositories, languages, README summaries, and project evidence via official REST API.</p>
                </div>
              </div>
              <Badge tone={hasGithub ? 'good' : 'neutral'}>{hasGithub ? 'Ready' : 'Optional'}</Badge>
            </div>

            <div className="grid-2" style={{ gap: 12 }}>
              <div className="field">
                <label className="label" htmlFor="ob-gh-user">GitHub Username or Profile URL</label>
                <input id="ob-gh-user" className="input" placeholder="e.g. octocat or https://github.com/octocat"
                  value={githubInput} onChange={(e) => setGithubInput(e.target.value)} />
              </div>
              <div className="field">
                <label className="label" htmlFor="ob-gh-token">Optional GitHub Token <span className="muted">(for higher API rate limits)</span></label>
                <input id="ob-gh-token" className="input" type="password" placeholder="ghp_... (optional)"
                  value={githubToken} onChange={(e) => setGithubToken(e.target.value)} />
              </div>
            </div>
          </section>

          {/* Source 3: Resume PDF */}
          <section className="form-section">
            <div className="row-between wrap-flex" style={{ marginBottom: 12 }}>
              <div className="row gap-10">
                <div className="form-step">3</div>
                <div>
                  <h3>Resume (PDF)</h3>
                  <p className="muted tiny">Extracts personal details, education, skills, projects, internships, certifications, and achievements.</p>
                </div>
              </div>
              <Badge tone={hasResume ? 'good' : 'neutral'}>{hasResume ? 'PDF Ready' : 'Optional'}</Badge>
            </div>

            <div className="field">
              <label className="label" htmlFor="ob-resume">Upload Resume PDF (max 10MB)</label>
              <input id="ob-resume" className="input" type="file" accept=".pdf" onChange={handleResume} />
              {resumeFile && (
                <div className="hint">
                  Uploaded: <strong>{resumeFile.name}</strong> ({Math.round(resumeFile.size / 1024)} KB)
                </div>
              )}
            </div>
          </section>

          {err && (
            <div className="error-box">
              <Icon name="alert" size={16} /> {err}
            </div>
          )}

          <div className="row-between wrap-flex" style={{ marginTop: 6 }}>
            <span className="tiny muted">
              Signed in as <strong>{student?.email}</strong> · Unavailable sources can be skipped and filled conversationally.
            </span>
            <button className="btn btn-primary" onClick={submit} disabled={busy}>
              <Icon name="spark" size={16} /> {busy ? 'Starting AI Agents…' : 'Extract & Build Profile'}
            </button>
          </div>
        </div>
      </div>
    </main>
  )
}

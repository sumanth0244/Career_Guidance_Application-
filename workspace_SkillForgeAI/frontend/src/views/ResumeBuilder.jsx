import React from 'react'
import { Icon, Badge } from '../components/ui.jsx'
import {
  getResumeTemplates,
  listResumeVersions,
  generateResume,
  updateExistingResume,
  editResumeVersion,
  regenerateResumeSection,
  enhanceResumeProjects,
  analyzeResumeVersion,
  compareResumeWithRole,
  downloadResumeFile,
} from '../api.js'

const readBase64 = (file) =>
  new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result || '').split(',')[1] || '')
    reader.onerror = reject
    reader.readAsDataURL(file)
  })

const DEFAULT_ORDER = [
  'summary',
  'education',
  'skills',
  'projects',
  'experience',
  'certifications',
  'achievements',
  'leadership',
]

function formatEduDates(edu) {
  const start = String(edu.start_date || '').trim()
  const end = String(edu.end_date || '').trim()
  if (start && end) return `${start} - ${end}`
  if (end) return /^202[6-9]|^203\d/.test(end) ? `Expected ${end}` : end
  return start
}

export default function ResumeBuilder({ onBack, onToast }) {
  const [tab, setTab] = React.useState('generate') // generate | update | versions
  const [templates, setTemplates] = React.useState([])
  const [resumeTypes, setResumeTypes] = React.useState([])
  const [versions, setVersions] = React.useState([])
  const [activeVersion, setActiveVersion] = React.useState(null)
  const [loading, setLoading] = React.useState(true)
  const [busy, setBusy] = React.useState(false)
  const [err, setErr] = React.useState('')

  // Generate form state
  const [templateId, setTemplateId] = React.useState('ats_minimal')
  const [resumeType, setResumeType] = React.useState('General Profile Resume')
  const [genCareerGoal, setGenCareerGoal] = React.useState('')
  const [genTitle, setGenTitle] = React.useState('')

  // Update existing form state
  const [uploadFile, setUploadFile] = React.useState(null)
  const [sourceVersionId, setSourceVersionId] = React.useState('')
  const [updCareerGoal, setUpdCareerGoal] = React.useState('')
  const [updJobTitle, setUpdJobTitle] = React.useState('')
  const [updCompany, setUpdCompany] = React.useState('')
  const [updIndustry, setUpdIndustry] = React.useState('')
  const [updJD, setUpdJD] = React.useState('')
  const [jdFile, setJdFile] = React.useState(null)
  const [updTemplateId, setUpdTemplateId] = React.useState('technical_swe')

  // Inline edit state
  const [editing, setEditing] = React.useState(false)
  const [draftTitle, setDraftTitle] = React.useState('')
  const [draftSummary, setDraftSummary] = React.useState('')
  const [draftHeadline, setDraftHeadline] = React.useState('')
  const [draftProjects, setDraftProjects] = React.useState([])

  // Analyzer & SkillForge Role Match state
  const [analysis, setAnalysis] = React.useState(null)
  const [analyzing, setAnalyzing] = React.useState(false)
  const [roleMatch, setRoleMatch] = React.useState(null)

  const syncDraftFromVersion = (ver) => {
    if (!ver) return
    const c = ver.content_json || {}
    setDraftTitle(ver.title || '')
    setDraftSummary(c.summary || '')
    setDraftHeadline(c.header?.headline || '')
    setDraftProjects(
      Array.isArray(c.projects)
        ? c.projects.map((p) => ({
            ...p,
            bulletsText: Array.isArray(p.bullets)
              ? p.bullets.join('\n')
              : p.description || '',
          }))
        : []
    )
    setEditing(false)
    setRoleMatch(null)
  }

  const runAnalysis = React.useCallback(async (versionId) => {
    if (!versionId) return
    setAnalyzing(true)
    try {
      const res = await analyzeResumeVersion(versionId)
      setAnalysis(res)
    } catch {
      setAnalysis(null)
    } finally {
      setAnalyzing(false)
    }
  }, [])

  const loadAll = React.useCallback(
    async (selectId = null) => {
      setLoading(true)
      setErr('')
      try {
        const [tplRes, verRes] = await Promise.all([
          getResumeTemplates(),
          listResumeVersions(),
        ])
        setTemplates(tplRes.templates || [])
        setResumeTypes(tplRes.resume_types || [])
        const rows = verRes.versions || []
        setVersions(rows)
        const chosen = selectId
          ? rows.find((r) => r.id === selectId) || rows[0] || null
          : rows[0] || null
        setActiveVersion(chosen)
        if (chosen) {
          syncDraftFromVersion(chosen)
          runAnalysis(chosen.id)
        } else {
          setAnalysis(null)
        }
      } catch (e) {
        setErr(e.message || 'Failed to load resume builder data.')
      } finally {
        setLoading(false)
      }
    },
    [runAnalysis]
  )

  React.useEffect(() => {
    loadAll()
  }, [loadAll])

  const handleSelectVersion = (ver) => {
    setActiveVersion(ver)
    syncDraftFromVersion(ver)
    runAnalysis(ver.id)
  }

  const handleGenerate = async (e) => {
    e.preventDefault()
    setBusy(true)
    setErr('')
    try {
      const res = await generateResume({
        template_id: templateId,
        resume_type: resumeType,
        career_goal: genCareerGoal.trim() || null,
        title: genTitle.trim() || null,
      })
      const created = res.version || res
      onToast?.(`Generated ATS resume v${created.version_number}: ${created.title}`)
      await loadAll(created.id)
    } catch (e2) {
      setErr(e2.message || 'Failed to generate resume.')
    } finally {
      setBusy(false)
    }
  }

  const handleUploadExisting = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    if (!/\.(pdf|docx)$/i.test(file.name)) {
      setErr('Please upload a .pdf or .docx resume file.')
      return
    }
    if (file.size > 10 * 1024 * 1024) {
      setErr('Resume file must be 10MB or smaller.')
      return
    }
    const base64 = await readBase64(file)
    setUploadFile({ name: file.name, size: file.size, base64 })
    setSourceVersionId('')
    setErr('')
  }

  const handleUploadJDFile = async (e) => {
    const file = e.target.files?.[0]
    if (!file) return
    if (!/\.(txt|md|pdf|docx)$/i.test(file.name)) {
      setErr('Job description file must be .txt, .md, .pdf, or .docx.')
      return
    }
    const base64 = await readBase64(file)
    setJdFile({ name: file.name, base64 })
    setErr('')
  }

  const handleUpdateExisting = async (e) => {
    e.preventDefault()
    if (!updCareerGoal.trim()) {
      setErr('Please enter a Target Career Goal.')
      return
    }
    if (!uploadFile && !sourceVersionId) {
      setErr('Upload an existing PDF/DOCX resume or select a saved version to tailor.')
      return
    }
    setBusy(true)
    setErr('')
    try {
      const res = await updateExistingResume({
        file_name: uploadFile?.name || null,
        file_base64: uploadFile?.base64 || null,
        source_resume_version_id: sourceVersionId ? Number(sourceVersionId) : null,
        career_goal: updCareerGoal.trim(),
        target_job_title: updJobTitle.trim() || null,
        target_company: updCompany.trim() || null,
        job_description: updJD.trim() || null,
        jd_file_name: jdFile?.name || null,
        jd_file_base64: jdFile?.base64 || null,
        preferred_industry: updIndustry.trim() || null,
        template_id: updTemplateId,
      })
      const created = res.updated_version || res.version || res
      onToast?.(`Created tailored resume v${created.version_number} for ${updCareerGoal.trim()}`)
      await loadAll(created.id)
    } catch (e2) {
      setErr(e2.message || 'Failed to update existing resume.')
    } finally {
      setBusy(false)
    }
  }

  const handleSaveEdit = async () => {
    if (!activeVersion) return
    setBusy(true)
    setErr('')
    try {
      const updatedProjects = draftProjects.map((p) => {
        const bullets = String(p.bulletsText || '')
          .split('\n')
          .map((l) => l.trim().replace(/^[•\-]\s*/, ''))
          .filter(Boolean)
        const { bulletsText, ...rest } = p
        return {
          ...rest,
          bullets,
          description: bullets.join(' '),
        }
      })
      const nextContent = {
        ...(activeVersion.content_json || {}),
        summary: draftSummary,
        projects: updatedProjects,
        header: {
          ...((activeVersion.content_json || {}).header || {}),
          headline: draftHeadline,
        },
      }
      const res = await editResumeVersion(activeVersion.id, {
        title: draftTitle.trim() || activeVersion.title,
        content_json: nextContent,
      })
      const updatedVer = res.version || res
      onToast?.('Resume changes saved.')
      await loadAll(updatedVer.id)
    } catch (e) {
      setErr(e.message || 'Failed to save edits.')
    } finally {
      setBusy(false)
    }
  }

  const handleRegenerateSection = async (section) => {
    if (!activeVersion) return
    setBusy(true)
    setErr('')
    try {
      const res = await regenerateResumeSection(activeVersion.id, section)
      const updatedVer = res.version || res
      onToast?.(`Regenerated ${section} from your latest verified profile.`)
      await loadAll(updatedVer.id)
    } catch (e) {
      setErr(e.message || `Failed to regenerate ${section}.`)
    } finally {
      setBusy(false)
    }
  }

  const handleEnhanceProjects = async () => {
    if (!activeVersion) return
    setBusy(true)
    setErr('')
    try {
      const res = await enhanceResumeProjects(activeVersion.id)
      const updatedVer = res.version || res
      onToast?.('Enhanced project descriptions into ATS action-oriented bullets.')
      await loadAll(updatedVer.id)
    } catch (e) {
      setErr(e.message || 'Failed to enhance project descriptions.')
    } finally {
      setBusy(false)
    }
  }

  const handleCompareRole = async () => {
    if (!activeVersion) return
    setBusy(true)
    setErr('')
    try {
      const res = await compareResumeWithRole(activeVersion.id)
      setRoleMatch(res)
      onToast?.(`Compared against SkillForge role: ${res.role?.title || res.role_title || 'Target Role'}`)
    } catch (e) {
      setErr(e.message || 'Failed to compare resume with SkillForge role.')
    } finally {
      setBusy(false)
    }
  }

  const handleDownload = async (format) => {
    if (!activeVersion) return
    setBusy(true)
    setErr('')
    try {
      await downloadResumeFile(
        activeVersion.id,
        format,
        `resume_v${activeVersion.version_number}`
      )
      onToast?.(`Downloaded ${format.toUpperCase()} resume.`)
    } catch (e) {
      setErr(e.message || `Failed to download ${format.toUpperCase()}.`)
    } finally {
      setBusy(false)
    }
  }

  if (loading) {
    return (
      <section className="page">
        <div className="card pad-24 row gap-12">
          <Icon name="clock" size={18} />
          <span>Loading AI Resume Builder and your saved resume versions…</span>
        </div>
      </section>
    )
  }

  const content = activeVersion?.content_json || {}
  const header = content.header || {}
  const sectionOrder = Array.isArray(content.section_order) && content.section_order.length > 0
    ? content.section_order
    : DEFAULT_ORDER
  const comparison =
    activeVersion?.comparison_json && Object.keys(activeVersion.comparison_json).length > 0
      ? activeVersion.comparison_json
      : null
  const checklist = analysis?.readiness_checklist || null
  const jdMatch = analysis?.jd_match || comparison?.jd_match || null

  const skillCategories = Object.entries(content.skills || {}).filter(
    ([, vals]) => Array.isArray(vals) && vals.length > 0
  )

  return (
    <section className="page">
      <div className="card pad-24" style={{ marginBottom: 18 }}>
        <div className="row between wrap-flex gap-12">
          <div>
            <Badge tone="accent">ATS Recruiter Format · Verified Profile</Badge>
            <h1 style={{ marginTop: 8, marginBottom: 4 }}>AI Resume Builder &amp; Updater</h1>
            <p className="muted" style={{ margin: 0 }}>
              Generates single-column, ATS-compatible 8-section resumes from your approved Student Intelligence profile without fabricating skills, metrics, or experience.
            </p>
          </div>
          <div className="row gap-8 wrap-flex">
            {onBack && (
              <button className="btn btn-ghost btn-sm" onClick={onBack}>
                <Icon name="arrowLeft" size={14} /> Back
              </button>
            )}
          </div>
        </div>

        <div className="row gap-8 wrap-flex" style={{ marginTop: 16 }}>
          <button
            className={`btn btn-sm ${tab === 'generate' ? 'btn-primary' : 'btn-ghost'}`}
            onClick={() => setTab('generate')}
          >
            <Icon name="sparkles" size={14} /> Generate New Resume
          </button>
          <button
            className={`btn btn-sm ${tab === 'update' ? 'btn-primary' : 'btn-ghost'}`}
            onClick={() => setTab('update')}
          >
            <Icon name="target" size={14} /> Update Existing Resume
          </button>
          <button
            className={`btn btn-sm ${tab === 'versions' ? 'btn-primary' : 'btn-ghost'}`}
            onClick={() => setTab('versions')}
          >
            <Icon name="layers" size={14} /> Version History ({versions.length})
          </button>
        </div>
      </div>

      {err && (
        <div className="card pad-16" style={{ marginBottom: 16, borderColor: 'var(--danger, #ef4444)' }}>
          <div className="row gap-8" style={{ color: 'var(--danger, #ef4444)' }}>
            <Icon name="alert" size={16} />
            <span>{err}</span>
          </div>
        </div>
      )}

      {tab === 'generate' && (
        <form className="card pad-24" style={{ marginBottom: 18 }} onSubmit={handleGenerate}>
          <h3 style={{ marginTop: 0, marginBottom: 12 }}>Generate New ATS Resume from Verified Profile</h3>
          <div className="grid-2" style={{ gap: 14 }}>
            <div className="field">
              <label className="tiny muted">Resume Template</label>
              <select
                className="input"
                value={templateId}
                onChange={(e) => setTemplateId(e.target.value)}
              >
                {templates.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
              <div className="tiny muted" style={{ marginTop: 4 }}>
                {templates.find((t) => t.id === templateId)?.description}
              </div>
            </div>

            <div className="field">
              <label className="tiny muted">Resume Type</label>
              <select
                className="input"
                value={resumeType}
                onChange={(e) => setResumeType(e.target.value)}
              >
                {resumeTypes.map((rt) => (
                  <option key={rt} value={rt}>
                    {rt}
                  </option>
                ))}
              </select>
            </div>

            <div className="field">
              <label className="tiny muted">Career Goal (Optional)</label>
              <input
                className="input"
                placeholder="e.g., Software Developer, AI/ML Engineer"
                value={genCareerGoal}
                onChange={(e) => setGenCareerGoal(e.target.value)}
              />
            </div>

            <div className="field">
              <label className="tiny muted">Version Title (Optional)</label>
              <input
                className="input"
                placeholder="e.g., Campus Placement SWE Resume"
                value={genTitle}
                onChange={(e) => setGenTitle(e.target.value)}
              />
            </div>
          </div>

          <div className="row gap-8" style={{ marginTop: 16 }}>
            <button type="submit" className="btn btn-primary" disabled={busy}>
              <Icon name="sparkles" size={15} /> {busy ? 'Generating…' : 'Generate Resume'}
            </button>
          </div>
        </form>
      )}

      {tab === 'update' && (
        <form className="card pad-24" style={{ marginBottom: 18 }} onSubmit={handleUpdateExisting}>
          <h3 style={{ marginTop: 0, marginBottom: 12 }}>Update Existing Resume for a Specific Career Goal</h3>
          <p className="tiny muted" style={{ marginTop: 0, marginBottom: 14 }}>
            Your original uploaded resume stays untouched. We create a new ATS-formatted version aligned to your goal and job description without fabricating skills.
          </p>

          <div className="grid-2" style={{ gap: 14 }}>
            <div className="field">
              <label className="tiny muted">Upload Existing Resume (PDF or DOCX)</label>
              <input
                type="file"
                accept=".pdf,.docx"
                className="input"
                onChange={handleUploadExisting}
              />
              {uploadFile && (
                <div className="tiny" style={{ marginTop: 4 }}>
                  Selected: <strong>{uploadFile.name}</strong> ({Math.round(uploadFile.size / 1024)} KB)
                </div>
              )}
            </div>

            <div className="field">
              <label className="tiny muted">Or Tailor an Existing Saved Version</label>
              <select
                className="input"
                value={sourceVersionId}
                onChange={(e) => {
                  setSourceVersionId(e.target.value)
                  if (e.target.value) setUploadFile(null)
                }}
              >
                <option value="">-- Select saved version (optional) --</option>
                {versions.map((v) => (
                  <option key={v.id} value={v.id}>
                    v{v.version_number} — {v.title}
                  </option>
                ))}
              </select>
            </div>

            <div className="field">
              <label className="tiny muted">Target Career Goal *</label>
              <input
                className="input"
                required
                placeholder="e.g., Full Stack Developer, AI/ML Engineer"
                value={updCareerGoal}
                onChange={(e) => setUpdCareerGoal(e.target.value)}
              />
            </div>

            <div className="field">
              <label className="tiny muted">Target Job Title (Optional)</label>
              <input
                className="input"
                placeholder="e.g., Junior Software Engineer"
                value={updJobTitle}
                onChange={(e) => setUpdJobTitle(e.target.value)}
              />
            </div>

            <div className="field">
              <label className="tiny muted">Target Company (Optional)</label>
              <input
                className="input"
                placeholder="e.g., Atlassian, Razorpay"
                value={updCompany}
                onChange={(e) => setUpdCompany(e.target.value)}
              />
            </div>

            <div className="field">
              <label className="tiny muted">Preferred Industry &amp; Template</label>
              <div className="row gap-8">
                <input
                  className="input"
                  placeholder="Industry (e.g., FinTech)"
                  value={updIndustry}
                  onChange={(e) => setUpdIndustry(e.target.value)}
                />
                <select
                  className="input"
                  value={updTemplateId}
                  onChange={(e) => setUpdTemplateId(e.target.value)}
                >
                  {templates.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          </div>

          <div className="grid-2" style={{ gap: 14, marginTop: 12 }}>
            <div className="field">
              <label className="tiny muted">Target Job Description Text (Optional)</label>
              <textarea
                className="input"
                rows={3}
                placeholder="Paste job requirements or JD text here…"
                value={updJD}
                onChange={(e) => setUpdJD(e.target.value)}
              />
            </div>
            <div className="field">
              <label className="tiny muted">Or Upload Job Description File (.txt, .pdf, .docx)</label>
              <input
                type="file"
                accept=".txt,.md,.pdf,.docx"
                className="input"
                onChange={handleUploadJDFile}
              />
              {jdFile && (
                <div className="tiny" style={{ marginTop: 4 }}>
                  JD file: <strong>{jdFile.name}</strong>
                </div>
              )}
            </div>
          </div>

          <div className="row gap-8" style={{ marginTop: 16 }}>
            <button type="submit" className="btn btn-primary" disabled={busy}>
              <Icon name="target" size={15} /> {busy ? 'Updating Resume…' : 'Tailor & Save New Version'}
            </button>
          </div>
        </form>
      )}

      {tab === 'versions' && (
        <div className="card pad-24" style={{ marginBottom: 18 }}>
          <h3 style={{ marginTop: 0, marginBottom: 12 }}>Saved Resume Versions</h3>
          {versions.length === 0 ? (
            <p className="muted">No resume versions saved yet. Generate or update a resume to create version 1.</p>
          ) : (
            <div style={{ display: 'grid', gap: 10 }}>
              {versions.map((v) => (
                <div
                  key={v.id}
                  className="card pad-16 row between wrap-flex gap-12"
                  style={{
                    borderColor: activeVersion?.id === v.id ? 'var(--accent, #6366f1)' : undefined,
                    cursor: 'pointer',
                  }}
                  onClick={() => handleSelectVersion(v)}
                >
                  <div>
                    <div className="row gap-8 wrap-flex">
                      <Badge tone={v.version_type === 'targeted_update' ? 'accent' : 'neutral'}>
                        v{v.version_number} · {v.version_type === 'targeted_update' ? 'Tailored Update' : v.version_type === 'original_upload' ? 'Original Upload' : 'Generated'}
                      </Badge>
                      <strong>{v.title}</strong>
                    </div>
                    <div className="tiny muted" style={{ marginTop: 4 }}>
                      Template: {v.template_id}
                      {v.career_goal ? ` · Goal: ${v.career_goal}` : ''}
                      {v.created_at ? ` · Created: ${new Date(v.created_at).toLocaleString()}` : ''}
                    </div>
                  </div>
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    onClick={(ev) => {
                      ev.stopPropagation()
                      handleSelectVersion(v)
                    }}
                  >
                    <Icon name="eye" size={14} /> Preview
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {activeVersion && (
        <div className="card pad-24">
          <div className="row between wrap-flex gap-12" style={{ marginBottom: 14 }}>
            <div>
              <div className="row gap-8 wrap-flex">
                <Badge tone="accent">v{activeVersion.version_number}</Badge>
                <Badge tone="neutral">{activeVersion.template_id}</Badge>
                {activeVersion.career_goal && <Badge tone="success">{activeVersion.career_goal}</Badge>}
              </div>
              <h2 style={{ margin: '6px 0 2px' }}>{activeVersion.title}</h2>
              <div className="tiny muted">
                Profile snapshot: {activeVersion.profile_snapshot_updated_at || 'Latest verified'}
              </div>
            </div>

            <div className="row gap-8 wrap-flex">
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => setEditing(!editing)}
              >
                <Icon name="edit" size={14} /> {editing ? 'Cancel Edit' : 'Edit Content'}
              </button>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                disabled={busy}
                onClick={handleEnhanceProjects}
              >
                <Icon name="sparkles" size={14} /> Enhance Project Bullets
              </button>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                disabled={busy}
                onClick={() => handleRegenerateSection('summary')}
              >
                <Icon name="refresh" size={14} /> Regen Summary
              </button>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                disabled={busy}
                onClick={() => handleRegenerateSection('skills')}
              >
                <Icon name="refresh" size={14} /> Regen Skills
              </button>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                disabled={busy}
                onClick={() => handleRegenerateSection('projects')}
              >
                <Icon name="refresh" size={14} /> Regen Projects
              </button>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                disabled={busy}
                onClick={handleCompareRole}
              >
                <Icon name="gauge" size={14} /> Compare SkillForge Role
              </button>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                disabled={busy}
                onClick={() => handleDownload('pdf')}
              >
                <Icon name="download" size={14} /> PDF
              </button>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                disabled={busy}
                onClick={() => handleDownload('docx')}
              >
                <Icon name="download" size={14} /> DOCX
              </button>
            </div>
          </div>

          {versions.length > 1 && (
            <div className="row gap-8 wrap-flex" style={{ marginBottom: 16 }}>
              <span className="tiny muted">Switch version:</span>
              {versions.slice(0, 8).map((v) => (
                <button
                  key={v.id}
                  type="button"
                  className={`btn btn-sm ${v.id === activeVersion.id ? 'btn-primary' : 'btn-ghost'}`}
                  onClick={() => handleSelectVersion(v)}
                >
                  v{v.version_number}{v.career_goal ? ` (${v.career_goal})` : ''}
                </button>
              ))}
            </div>
          )}

          {comparison && (
            <div className="card pad-16" style={{ marginBottom: 18, background: 'rgba(99, 102, 241, 0.06)' }}>
              <h4 style={{ marginTop: 0, marginBottom: 8 }}>Before &amp; After Tailoring Comparison</h4>
              <div className="grid-2" style={{ gap: 12 }}>
                <div>
                  <div className="tiny muted">Original Summary</div>
                  <p className="tiny" style={{ marginTop: 4 }}>
                    {comparison.original_summary || '(No summary in original upload)'}
                  </p>
                </div>
                <div>
                  <div className="tiny muted">Updated Summary</div>
                  <p className="tiny" style={{ marginTop: 4 }}>{comparison.updated_summary}</p>
                </div>
              </div>
              <div className="row gap-8 wrap-flex tiny" style={{ marginTop: 8 }}>
                <span><strong>Sections changed:</strong> {(comparison.sections_changed || []).join(', ')}</span>
                {comparison.keywords_included?.length > 0 && (
                  <span><strong>Keywords included:</strong> {comparison.keywords_included.join(', ')}</span>
                )}
                {comparison.added_from_profile?.length > 0 && (
                  <span><strong>Added from profile:</strong> {comparison.added_from_profile.join(', ')}</span>
                )}
                {comparison.missing_skills?.length > 0 && (
                  <span style={{ color: '#f59e0b' }}>
                    <strong>Missing role skills (not fabricated):</strong> {comparison.missing_skills.join(', ')}
                  </span>
                )}
              </div>
            </div>
          )}

          {roleMatch && (
            <div className="card pad-16" style={{ marginBottom: 18, background: 'rgba(16, 185, 129, 0.06)' }}>
              <div className="row between wrap-flex gap-8">
                <strong>SkillForge Role Match: {roleMatch.role?.title || roleMatch.role_title || 'Target Role'}</strong>
                <Badge tone="success">
                  Readiness: {roleMatch.readiness ?? roleMatch.readiness_score ?? 0}%
                  {roleMatch.projectedReadiness != null ? ` (Projected: ${roleMatch.projectedReadiness}%)` : ''}
                </Badge>
              </div>
              <div className="tiny" style={{ marginTop: 8 }}>
                <div>
                  <strong>Matched skills:</strong>{' '}
                  {(roleMatch.matched_skills ||
                    (roleMatch.gaps || []).filter((g) => (g.contribution || 0) > 0).map((g) => g.skill || g.name)
                  ).join(', ') || 'None'}
                </div>
                <div style={{ marginTop: 4 }}>
                  <strong>Missing / gap skills for this role:</strong>{' '}
                  {(roleMatch.missing_skills ||
                    (roleMatch.gaps || []).filter((g) => (g.contribution || 0) === 0).map((g) => g.skill || g.name)
                  ).join(', ') || 'None'}
                </div>
              </div>
            </div>
          )}

          {editing && (
            <div className="card pad-16" style={{ marginBottom: 18 }}>
              <h4 style={{ marginTop: 0 }}>Edit Resume Version</h4>
              <div className="grid-2" style={{ gap: 12 }}>
                <div className="field">
                  <label className="tiny muted">Version Title</label>
                  <input
                    className="input"
                    value={draftTitle}
                    onChange={(e) => setDraftTitle(e.target.value)}
                  />
                </div>
                <div className="field">
                  <label className="tiny muted">Header Headline</label>
                  <input
                    className="input"
                    value={draftHeadline}
                    onChange={(e) => setDraftHeadline(e.target.value)}
                  />
                </div>
              </div>
              <div className="field" style={{ marginTop: 10 }}>
                <label className="tiny muted">01. Professional Summary</label>
                <textarea
                  className="input"
                  rows={3}
                  value={draftSummary}
                  onChange={(e) => setDraftSummary(e.target.value)}
                />
              </div>
              {draftProjects.length > 0 && (
                <div style={{ marginTop: 12 }}>
                  <div className="tiny muted" style={{ marginBottom: 6 }}>
                    04. Project Bullet Points (one bullet per line)
                  </div>
                  {draftProjects.map((proj, idx) => (
                    <div key={idx} className="field" style={{ marginBottom: 8 }}>
                      <label className="tiny"><strong>{proj.title || `Project ${idx + 1}`}</strong></label>
                      <textarea
                        className="input"
                        rows={2}
                        value={proj.bulletsText || ''}
                        onChange={(e) => {
                          const next = [...draftProjects]
                          next[idx] = { ...next[idx], bulletsText: e.target.value }
                          setDraftProjects(next)
                        }}
                      />
                    </div>
                  ))}
                </div>
              )}
              <div className="row gap-8" style={{ marginTop: 12 }}>
                <button type="button" className="btn btn-primary btn-sm" disabled={busy} onClick={handleSaveEdit}>
                  <Icon name="check" size={14} /> Save Edits
                </button>
              </div>
            </div>
          )}

          {/* Single-Column 8-Section ATS Resume Preview */}
          <div
            style={{
              background: '#ffffff',
              color: '#0f172a',
              borderRadius: 8,
              padding: '28px 32px',
              border: '1px solid rgba(15, 23, 42, 0.14)',
              fontFamily: 'Calibri, Arial, sans-serif',
            }}
          >
            {/* HEADER */}
            <div style={{ borderBottom: '1.5px solid #0f172a', paddingBottom: 10, marginBottom: 14 }}>
              <h2 style={{ margin: 0, color: '#0f172a', fontSize: 20, letterSpacing: 0.4 }}>
                {(header.name || 'STUDENT RESUME').toUpperCase()}
              </h2>
              {header.headline && (
                <div style={{ fontSize: 13, color: '#1e293b', marginTop: 3, fontWeight: 500 }}>
                  {header.headline}
                </div>
              )}
              <div style={{ fontSize: 12, color: '#334155', marginTop: 5, display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                {header.email && <span>{header.email}</span>}
                {header.phone && <span>| {header.phone}</span>}
                {header.location && <span>| {header.location}</span>}
                {header.linkedin && (
                  <span>
                    |{' '}
                    <a href={header.linkedin} target="_blank" rel="noreferrer" style={{ color: '#1d4ed8' }}>
                      LinkedIn
                    </a>
                  </span>
                )}
                {header.github && (
                  <span>
                    |{' '}
                    <a href={header.github} target="_blank" rel="noreferrer" style={{ color: '#1d4ed8' }}>
                      GitHub
                    </a>
                  </span>
                )}
                {header.portfolio && (
                  <span>
                    |{' '}
                    <a href={header.portfolio} target="_blank" rel="noreferrer" style={{ color: '#1d4ed8' }}>
                      Portfolio
                    </a>
                  </span>
                )}
              </div>
            </div>

            {sectionOrder.map((sec) => {
              if (sec === 'summary' && content.summary) {
                return (
                  <div key={sec} style={{ marginBottom: 14 }}>
                    <h4 style={{ margin: '0 0 5px', textTransform: 'uppercase', fontSize: 12, letterSpacing: 0.7, borderBottom: '1px solid #cbd5e1', paddingBottom: 2 }}>
                      01. Professional Summary
                    </h4>
                    <p style={{ margin: 0, fontSize: 13, lineHeight: 1.5 }}>{content.summary}</p>
                  </div>
                )
              }

              if (sec === 'education' && Array.isArray(content.education) && content.education.length > 0) {
                return (
                  <div key={sec} style={{ marginBottom: 14 }}>
                    <h4 style={{ margin: '0 0 6px', textTransform: 'uppercase', fontSize: 12, letterSpacing: 0.7, borderBottom: '1px solid #cbd5e1', paddingBottom: 2 }}>
                      02. Education
                    </h4>
                    {content.education.map((edu, idx) => (
                      <div key={idx} style={{ fontSize: 13, marginBottom: 4 }}>
                        <div>
                          <strong>{edu.degree || 'Degree'}</strong>
                          {edu.field_of_study ? ` in ${edu.field_of_study}` : ''}
                          {edu.institution ? ` — ${edu.institution}` : ''}
                        </div>
                        <div style={{ fontSize: 12, color: '#475569' }}>
                          {[formatEduDates(edu), edu.grade].filter(Boolean).join(' | ')}
                        </div>
                      </div>
                    ))}
                  </div>
                )
              }

              if (sec === 'skills' && skillCategories.length > 0) {
                return (
                  <div key={sec} style={{ marginBottom: 14 }}>
                    <h4 style={{ margin: '0 0 6px', textTransform: 'uppercase', fontSize: 12, letterSpacing: 0.7, borderBottom: '1px solid #cbd5e1', paddingBottom: 2 }}>
                      03. Technical Skills
                    </h4>
                    {skillCategories.map(([cat, vals]) => (
                      <div key={cat} style={{ fontSize: 13, marginBottom: 3 }}>
                        <strong>{cat}:</strong> {vals.join(', ')}
                      </div>
                    ))}
                  </div>
                )
              }

              if (sec === 'projects' && Array.isArray(content.projects) && content.projects.length > 0) {
                return (
                  <div key={sec} style={{ marginBottom: 14 }}>
                    <h4 style={{ margin: '0 0 6px', textTransform: 'uppercase', fontSize: 12, letterSpacing: 0.7, borderBottom: '1px solid #cbd5e1', paddingBottom: 2 }}>
                      04. Projects
                    </h4>
                    {content.projects.map((proj, idx) => {
                      const bullets = Array.isArray(proj.bullets) && proj.bullets.length > 0
                        ? proj.bullets
                        : proj.description
                          ? [proj.description]
                          : []
                      return (
                        <div key={idx} style={{ marginBottom: 8, fontSize: 13 }}>
                          <div>
                            <strong>{proj.title || 'Project'}</strong>
                            {Array.isArray(proj.technologies) && proj.technologies.length > 0 && (
                              <span style={{ color: '#475569' }}> | {proj.technologies.join(', ')}</span>
                            )}
                          </div>
                          {bullets.map((b, bIdx) => (
                            <div key={bIdx} style={{ color: '#1e293b', marginTop: 2, paddingLeft: 10 }}>
                              • {b}
                            </div>
                          ))}
                          {(proj.github_url || proj.demo_url) && (
                            <div style={{ fontSize: 12, paddingLeft: 10, marginTop: 2 }}>
                              {proj.github_url && (
                                <a href={proj.github_url} target="_blank" rel="noreferrer" style={{ color: '#1d4ed8', marginRight: 10 }}>
                                  GitHub
                                </a>
                              )}
                              {proj.demo_url && (
                                <a href={proj.demo_url} target="_blank" rel="noreferrer" style={{ color: '#1d4ed8' }}>
                                  Live Demo
                                </a>
                              )}
                            </div>
                          )}
                        </div>
                      )
                    })}
                  </div>
                )
              }

              if (sec === 'experience' && Array.isArray(content.experience) && content.experience.length > 0) {
                return (
                  <div key={sec} style={{ marginBottom: 14 }}>
                    <h4 style={{ margin: '0 0 6px', textTransform: 'uppercase', fontSize: 12, letterSpacing: 0.7, borderBottom: '1px solid #cbd5e1', paddingBottom: 2 }}>
                      05. Internship / Work Experience
                    </h4>
                    {content.experience.map((exp, idx) => (
                      <div key={idx} style={{ marginBottom: 8, fontSize: 13 }}>
                        <div>
                          <strong>{exp.role || exp.title || 'Role'}</strong>
                          {exp.company ? ` — ${exp.company}` : ''}
                          {(exp.start_date || exp.end_date || exp.duration) && (
                            <span style={{ color: '#475569' }}>
                              {' '}({[exp.start_date, exp.end_date].filter(Boolean).join(' - ') || exp.duration})
                            </span>
                          )}
                        </div>
                        {exp.description && <div style={{ color: '#1e293b', marginTop: 2, paddingLeft: 10 }}>• {exp.description}</div>}
                      </div>
                    ))}
                  </div>
                )
              }

              if (sec === 'certifications' && Array.isArray(content.certifications) && content.certifications.length > 0) {
                return (
                  <div key={sec} style={{ marginBottom: 14 }}>
                    <h4 style={{ margin: '0 0 6px', textTransform: 'uppercase', fontSize: 12, letterSpacing: 0.7, borderBottom: '1px solid #cbd5e1', paddingBottom: 2 }}>
                      06. Certifications
                    </h4>
                    {content.certifications.map((cert, idx) => (
                      <div key={idx} style={{ fontSize: 13 }}>
                        •{' '}
                        {typeof cert === 'string'
                          ? cert
                          : [cert.name, cert.issuing_organization, cert.issue_date, cert.credential_id].filter(Boolean).join(' | ')}
                      </div>
                    ))}
                  </div>
                )
              }

              if (sec === 'achievements' && Array.isArray(content.achievements) && content.achievements.length > 0) {
                return (
                  <div key={sec} style={{ marginBottom: 14 }}>
                    <h4 style={{ margin: '0 0 6px', textTransform: 'uppercase', fontSize: 12, letterSpacing: 0.7, borderBottom: '1px solid #cbd5e1', paddingBottom: 2 }}>
                      07. Achievements
                    </h4>
                    {content.achievements.map((ach, idx) => (
                      <div key={idx} style={{ fontSize: 13 }}>• {ach}</div>
                    ))}
                  </div>
                )
              }

              if (sec === 'leadership' && Array.isArray(content.leadership) && content.leadership.length > 0) {
                return (
                  <div key={sec}>
                    <h4 style={{ margin: '0 0 6px', textTransform: 'uppercase', fontSize: 12, letterSpacing: 0.7, borderBottom: '1px solid #cbd5e1', paddingBottom: 2 }}>
                      08. Leadership / Extracurricular Activities
                    </h4>
                    {content.leadership.map((item, idx) => (
                      <div key={idx} style={{ fontSize: 13 }}>• {item}</div>
                    ))}
                  </div>
                )
              }

              return null
            })}
          </div>

          {/* Separate Resume Analysis: 12-Point ATS Readiness Checklist + JD Match Analysis */}
          <div className="grid-2" style={{ gap: 16, marginTop: 20 }}>
            <div className="card pad-16">
              <div className="row between wrap-flex gap-8" style={{ marginBottom: 10 }}>
                <div>
                  <h3 style={{ margin: 0 }}>ATS Resume Readiness Checklist</h3>
                  <div className="tiny muted">12 evidence-verified recruiter criteria</div>
                </div>
                <div className="row gap-8">
                  {checklist && (
                    <Badge tone={checklist.completion_percentage >= 80 ? 'success' : 'accent'}>
                      {checklist.completion_percentage}% ({checklist.completed_count}/{checklist.total_count})
                    </Badge>
                  )}
                </div>
              </div>

              <div className="row gap-8" style={{ marginBottom: 12 }}>
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  disabled={analyzing}
                  onClick={() => runAnalysis(activeVersion.id)}
                >
                  <Icon name="refresh" size={14} /> {analyzing ? 'Analyzing…' : 'Re-run Checklist'}
                </button>
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={() => setAnalysis(null)}
                >
                  Reset Checklist
                </button>
              </div>

              {checklist ? (
                <div style={{ display: 'grid', gap: 6 }}>
                  {checklist.criteria.map((item) => (
                    <div
                      key={item.id}
                      className="tiny"
                      style={{
                        padding: '6px 8px',
                        borderRadius: 6,
                        background: item.completed ? 'rgba(16, 185, 129, 0.08)' : 'rgba(245, 158, 11, 0.08)',
                      }}
                    >
                      <div>
                        <strong>{item.completed ? '✓' : '○'} {item.id}. {item.label}</strong>
                      </div>
                      <div className="muted">{item.evidence}</div>
                      {!item.completed && item.suggestion && (
                        <div style={{ color: '#f59e0b', marginTop: 2 }}>Suggestion: {item.suggestion}</div>
                      )}
                    </div>
                  ))}
                  {checklist.pdf_verification && (
                    <div className="tiny muted" style={{ marginTop: 6 }}>
                      PDF Export Check: {checklist.pdf_verification.pdf_valid ? 'Valid PDF' : 'Failed'} ·{' '}
                      {checklist.pdf_verification.page_count} page(s) ·{' '}
                      {checklist.pdf_verification.text_extractable ? 'Selectable ATS text verified' : 'Text check failed'}
                    </div>
                  )}
                </div>
              ) : (
                <p className="tiny muted">Checklist reset. Click "Re-run Checklist" to evaluate all 12 criteria.</p>
              )}
            </div>

            <div className="card pad-16">
              <div className="row between wrap-flex gap-8" style={{ marginBottom: 10 }}>
                <div>
                  <h3 style={{ margin: 0 }}>ATS &amp; Job Description Match</h3>
                  <div className="tiny muted">Estimated match indicator (not an employer ATS guarantee)</div>
                </div>
                {jdMatch && (
                  <Badge tone="accent">
                    Est. Match Indicator: {jdMatch.estimated_match_indicator}%
                  </Badge>
                )}
              </div>

              {jdMatch ? (
                <div className="tiny" style={{ display: 'grid', gap: 8 }}>
                  <div style={{ padding: 8, borderRadius: 6, background: 'rgba(99, 102, 241, 0.06)' }}>
                    <div><strong>Calculation:</strong> {jdMatch.calculation_explanation}</div>
                    <div className="muted" style={{ marginTop: 4 }}>{jdMatch.disclaimer}</div>
                  </div>
                  <div>
                    <strong>Matching skills:</strong>{' '}
                    {jdMatch.matching_skills?.length ? jdMatch.matching_skills.join(', ') : 'None detected'}
                  </div>
                  <div>
                    <strong>Missing skills (not fabricated):</strong>{' '}
                    {jdMatch.missing_skills?.length ? jdMatch.missing_skills.join(', ') : 'None'}
                  </div>
                  <div>
                    <strong>Relevant projects:</strong>{' '}
                    {jdMatch.relevant_projects?.length ? jdMatch.relevant_projects.join(', ') : 'None matched yet'}
                  </div>
                  <div>
                    <strong>Missing resume sections:</strong>{' '}
                    {jdMatch.missing_resume_sections?.length ? jdMatch.missing_resume_sections.join(', ') : 'None'}
                  </div>
                  {jdMatch.suggested_improvements?.length > 0 && (
                    <div>
                      <strong>Suggested improvements:</strong>
                      {jdMatch.suggested_improvements.map((s, i) => (
                        <div key={i} className="muted">• {s}</div>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <p className="tiny muted">Run the analyzer to view job description and role keyword alignment.</p>
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  )
}

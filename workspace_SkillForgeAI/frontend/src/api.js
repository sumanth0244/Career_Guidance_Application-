const BASE = ''

export function getAuthToken() {
  return localStorage.getItem('sf_access_token') || ''
}

export function setAuthTokens(accessToken, refreshToken) {
  if (accessToken) localStorage.setItem('sf_access_token', accessToken)
  if (refreshToken) localStorage.setItem('sf_refresh_token', refreshToken)
}

export function clearAuthTokens() {
  localStorage.removeItem('sf_access_token')
  localStorage.removeItem('sf_refresh_token')
  localStorage.removeItem('sf_student')
}

async function req(path, options = {}) {
  const token = getAuthToken()
  const headers = {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  }
  const res = await fetch(BASE + path, {
    ...options,
    headers,
  })
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`
    try {
      const body = await res.json()
      detail = body.detail || detail
    } catch (_) {}
    throw new Error(detail)
  }
  return res.json()
}

/* ---- SkillForge Career Engine ---- */
export const getRoles = () => req('/api/roles')
export const getSkills = () => req('/api/skills')
export const getDemoProfile = () => req('/api/demo-profile')
export const analyzeProfile = (profile) => req('/api/analyze', { method: 'POST', body: JSON.stringify(profile) })
export const chatWithAgent = (question, profile) =>
  req('/api/chat', { method: 'POST', body: JSON.stringify({ question, profile }) })
export const replan = (profile, hoursPerWeek, weeks) =>
  req('/api/replan', { method: 'POST', body: JSON.stringify({ profile, hoursPerWeek, weeks }) })

/* ---- Continuous Progress Agent ---- */
export const registerProgress = (payload) =>
  req('/api/progress/register', { method: 'POST', body: JSON.stringify(payload) })
export const getProgress = (id) => req(`/api/progress/${id}`)
export const listProgress = () => req('/api/progress')
export const refreshProgress = (id, force = true) =>
  req(`/api/progress/${id}/refresh`, { method: 'POST', body: JSON.stringify({ force }) })
export const setProgressTracking = (id, tracking) =>
  req(`/api/progress/${id}/tracking`, { method: 'POST', body: JSON.stringify({ tracking }) })
export const deleteProgress = (id) => req(`/api/progress/${id}`, { method: 'DELETE' })

export async function streamAgent(profile, { onStep, onResult, signal }) {
  const res = await fetch(BASE + '/api/agent/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(profile),
    signal,
  })
  if (!res.ok || !res.body) {
    let detail = `${res.status} ${res.statusText}`
    try {
      const body = await res.json()
      detail = body.detail || detail
    } catch (_) {}
    throw new Error(detail)
  }
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const parts = buffer.split('\n\n')
    buffer = parts.pop() || ''
    for (const part of parts) {
      const line = part.split('\n').find((l) => l.startsWith('data: '))
      if (!line) continue
      const raw = line.slice(6)
      if (raw === '[DONE]') continue
      try {
        const event = JSON.parse(raw)
        if (event.event === 'step') onStep(event)
        if (event.event === 'result') onResult(event.result)
      } catch (_) {}
    }
  }
}

/* ---- Developer Intelligence Agent ---- */
export const getDeveloperStatus = () => req('/api/developer/status')
export const analyzeDeveloper = (github_username) =>
  req('/api/developer/analyze', { method: 'POST', body: JSON.stringify({ github_username }) })
export const disconnectLinkedIn = () =>
  req('/api/developer/linkedin/disconnect', { method: 'POST', body: JSON.stringify({}) })
export const getLinkedInConnectUrl = () => `${BASE}/api/developer/linkedin/connect`

/* ---- Student Intelligence Email OTP Auth ---- */
export const authRequestOtp = (email, purpose = 'login', fullName = '') =>
  req('/api/auth/otp/request', {
    method: 'POST',
    body: JSON.stringify({
      email,
      purpose,
      full_name: purpose === 'register' ? fullName : undefined,
    }),
  })

export async function authVerifyOtp(email, otp, purpose = 'login') {
  const tokens = await req('/api/auth/otp/verify', {
    method: 'POST',
    body: JSON.stringify({ email, otp, purpose }),
  })
  setAuthTokens(tokens.access_token, tokens.refresh_token)
  return tokens
}

export const authMe = () => req('/api/auth/me')
export const updateOnboardingStatus = (statusValue) =>
  req(`/api/auth/onboarding-status?status_value=${encodeURIComponent(statusValue)}`, { method: 'POST' })
export const authLogout = () => {
  clearAuthTokens()
  return Promise.resolve({ message: 'Logged out' })
}

/* ---- Student Intelligence Multi-Agent Profile ---- */
export const generateStudentProfile = (data) =>
  req('/api/profile/generate', { method: 'POST', body: JSON.stringify(data) })

export const getAgentStatus = (taskId) => req(`/api/agents/status/${taskId}`)
export const getMyStudentProfile = () => req('/api/profile/me')
export const getStudentProfile = (profileId) => req(`/api/profile/${profileId}`)

export const updateStudentProfile = (profileId, section, fieldUpdates) =>
  req(`/api/profile/${profileId}`, {
    method: 'PUT',
    body: JSON.stringify({ section, field_updates: fieldUpdates, source_type: 'student' }),
  })

export const approveStudentProfile = (profileId, approve = true) =>
  req(`/api/profile/${profileId}/approve`, {
    method: 'POST',
    body: JSON.stringify({ approve }),
  })

export const syncStudentProfile = (profileId, data = {}) =>
  req(`/api/profile/${profileId}/sync`, {
    method: 'POST',
    body: JSON.stringify(data),
  })

export const getSkillForgeInput = (profileId, overrides = {}) => {
  const params = new URLSearchParams()
  Object.entries(overrides).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') params.set(k, String(v))
  })
  const qs = params.toString()
  return req(`/api/profile/${profileId}/skillforge-input${qs ? `?${qs}` : ''}`)
}

/* ---- Student Intelligence Conversational Agent ---- */
export const startConversation = (profileId) =>
  req('/api/conversation/start', { method: 'POST', body: JSON.stringify({ profile_id: profileId }) })

export const sendConversationMessage = (data) =>
  req('/api/conversation/message', { method: 'POST', body: JSON.stringify(data) })

export const getConversationHistory = (sessionId) =>
  req(`/api/conversation/history/${sessionId}`)

/* ---- AI Resume Builder & Updater ---- */
export const getResumeTemplates = () => req('/api/resumes/templates')

export const listResumeVersions = () => req('/api/resumes/versions')

export const getResumeVersion = (versionId) => req(`/api/resumes/versions/${versionId}`)

export const generateResume = (data) =>
  req('/api/resumes/generate', { method: 'POST', body: JSON.stringify(data) })

export const updateExistingResume = (data) =>
  req('/api/resumes/update-existing', { method: 'POST', body: JSON.stringify(data) })

export const editResumeVersion = (versionId, data) =>
  req(`/api/resumes/versions/${versionId}`, { method: 'PUT', body: JSON.stringify(data) })

export const regenerateResumeSection = (versionId, section) =>
  req(`/api/resumes/versions/${versionId}/regenerate-section`, {
    method: 'POST',
    body: JSON.stringify({ section }),
  })

export const compareResumeWithRole = (versionId, roleId = null) =>
  req(`/api/resumes/versions/${versionId}/compare-role`, {
    method: 'POST',
    body: JSON.stringify({ role_id: roleId }),
  })

export const enhanceResumeProjects = (versionId) =>
  req(`/api/resumes/versions/${versionId}/enhance-projects`, { method: 'POST' })

export const analyzeResumeVersion = (versionId) =>
  req(`/api/resumes/versions/${versionId}/analyze`, { method: 'POST' })

/* ---- Nightgrid Skill Games ---- */
export const getSkillGamesCatalog = () => req('/api/games/catalog')

export const getSkillGamesRecommendations = () => req('/api/games/recommendations')

export const getSkillGamesMastery = () => req('/api/games/mastery-summary')

export const saveGameMissionCode = (missionId, code, hintUsed = false) =>
  req(`/api/games/missions/${missionId}/save-code`, {
    method: 'POST',
    body: JSON.stringify({ code, hint_used: hintUsed }),
  })

export const submitGameMission = (missionId, code, usedHint = false) =>
  req(`/api/games/missions/${missionId}/submit`, {
    method: 'POST',
    body: JSON.stringify({ code, used_hint: usedHint }),
  })

export const submitGameDrill = (skillId, difficulty, selectedIndex, usedHint = false) =>
  req(`/api/games/drills/${skillId}/${difficulty}/submit`, {
    method: 'POST',
    body: JSON.stringify({ selected_index: selectedIndex, used_hint: usedHint }),
  })

export const migrateLocalNightgridProgress = (payload) =>
  req('/api/games/migrate-local', {
    method: 'POST',
    body: JSON.stringify(payload),
  })

/* ---- Caliber Domain Assessment & AI Adaptive Agent ---- */
export const getAssessmentDomains = () => req('/api/assessment/domains')

export const startDomainAssessment = (domainId, config) =>
  req(`/api/assessment/domains/${domainId}/start`, {
    method: 'POST',
    body: JSON.stringify(config),
  })

export const submitDomainAssessment = (domainId, payload) =>
  req(`/api/assessment/domains/${domainId}/submit`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })

export const getDomainAssessmentHistory = () => req('/api/assessment/domains/history')

export const runAiInterviewStep = (payload) =>
  req('/api/assessment/agent/interview', {
    method: 'POST',
    body: JSON.stringify(payload),
  })

export const analyzeTechnicalWork = (payload) =>
  req('/api/assessment/agent/analyze', {
    method: 'POST',
    body: JSON.stringify(payload),
  })

export const getAiAssessmentHistory = () => req('/api/assessment/agent/history')

export async function downloadResumeFile(versionId, format = 'pdf', fallbackName = 'resume') {
  const token = getAuthToken()
  const headers = token ? { Authorization: `Bearer ${token}` } : {}
  const res = await fetch(`${BASE}/api/resumes/versions/${versionId}/download/${format}`, {
    method: 'GET',
    headers,
  })
  if (!res.ok) {
    let msg = `Download failed (${res.status})`
    try {
      const err = await res.json()
      if (err?.detail) msg = err.detail
    } catch {
      /* ignore parse failure */
    }
    throw new Error(msg)
  }
  const blob = await res.blob()
  const disp = res.headers.get('Content-Disposition') || ''
  const match = disp.match(/filename="?([^"]+)"?/i)
  const filename = match ? match[1] : `${fallbackName}.${format}`
  const url = window.URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  window.URL.revokeObjectURL(url)
}

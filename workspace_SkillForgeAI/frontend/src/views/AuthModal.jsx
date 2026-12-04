import React from 'react'
import { authLogin, authRegister, authMe } from '../api.js'
import { Icon } from '../components/ui.jsx'

export default function AuthModal({ onClose, onSuccess, initialMode = 'login' }) {
  const [mode, setMode] = React.useState(initialMode)
  const [fullName, setFullName] = React.useState('')
  const [email, setEmail] = React.useState('')
  const [password, setPassword] = React.useState('')
  const [busy, setBusy] = React.useState(false)
  const [err, setErr] = React.useState('')

  const submit = async (e) => {
    e.preventDefault()
    setErr('')
    setBusy(true)
    try {
      if (mode === 'register') {
        if (!fullName.trim()) throw new Error('Full name is required')
        await authRegister({ email: email.trim(), password, full_name: fullName.trim() })
      }
      await authLogin(email.trim(), password)
      const me = await authMe()
      localStorage.setItem('sf_student', JSON.stringify(me))
      onSuccess(me, mode)
    } catch (error) {
      setErr(error.message || 'Authentication failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div style={{
      position: 'fixed', inset: 0, zIndex: 100,
      background: 'rgba(6, 8, 15, 0.82)', backdropFilter: 'blur(8px)',
      display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 16,
    }}>
      <div className="card" style={{ maxWidth: 420, width: '100%', padding: 28 }}>
        <div className="row-between" style={{ marginBottom: 16 }}>
          <div>
            <div className="eyebrow" style={{ marginBottom: 4 }}>Student Account</div>
            <h2 style={{ fontSize: 20 }}>{mode === 'login' ? 'Sign in to SkillForge' : 'Create your account'}</h2>
          </div>
          <button className="btn btn-ghost btn-sm" type="button" onClick={onClose}>
            <Icon name="x" size={16} />
          </button>
        </div>

        <p className="muted" style={{ fontSize: 13, marginBottom: 18 }}>
          Your student profile, agent extractions, and career roadmap are saved to your account.
        </p>

        <form onSubmit={submit} className="col gap-12">
          {mode === 'register' && (
            <div className="field">
              <label className="label">Full name</label>
              <input className="input" placeholder="e.g. Aarav Sharma" value={fullName}
                onChange={(e) => setFullName(e.target.value)} required />
            </div>
          )}
          <div className="field">
            <label className="label">Email</label>
            <input className="input" type="email" placeholder="student@university.edu" value={email}
              onChange={(e) => setEmail(e.target.value)} required />
          </div>
          <div className="field">
            <label className="label">Password</label>
            <input className="input" type="password" placeholder="Minimum 8 characters" minLength={8}
              value={password} onChange={(e) => setPassword(e.target.value)} required />
          </div>

          {err && (
            <div className="error-box" style={{ padding: '10px 12px', fontSize: 13 }}>
              <Icon name="alert" size={14} /> {err}
            </div>
          )}

          <button className="btn btn-primary" type="submit" disabled={busy} style={{ width: '100%', justifyContent: 'center', marginTop: 4 }}>
            {busy ? 'Please wait…' : mode === 'login' ? 'Sign In' : 'Create Account'}
          </button>
        </form>

        <div style={{ marginTop: 16, textAlign: 'center', fontSize: 13 }} className="muted">
          {mode === 'login' ? (
            <>New student? <button type="button" className="nav-link" style={{ display: 'inline', padding: 0 }} onClick={() => { setMode('register'); setErr('') }}>Create an account</button></>
          ) : (
            <>Already registered? <button type="button" className="nav-link" style={{ display: 'inline', padding: 0 }} onClick={() => { setMode('login'); setErr('') }}>Sign in</button></>
          )}
        </div>
      </div>
    </div>
  )
}

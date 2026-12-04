import React from 'react'
import { authRequestOtp, authVerifyOtp, authMe } from '../api.js'
import { Icon } from '../components/ui.jsx'

export default function AuthModal({ onClose, onSuccess, initialMode = 'login' }) {
  const [mode, setMode] = React.useState(initialMode) // login | register
  const [step, setStep] = React.useState('email') // email | otp
  const [fullName, setFullName] = React.useState('')
  const [email, setEmail] = React.useState('')
  const [otp, setOtp] = React.useState('')
  const [cooldown, setCooldown] = React.useState(0)
  const [infoMsg, setInfoMsg] = React.useState('')
  const [busy, setBusy] = React.useState(false)
  const [err, setErr] = React.useState('')

  React.useEffect(() => {
    if (cooldown <= 0) return
    const t = setInterval(() => setCooldown((c) => Math.max(0, c - 1)), 1000)
    return () => clearInterval(t)
  }, [cooldown])

  const sendOtp = async (e) => {
    if (e) e.preventDefault()
    setErr('')
    setInfoMsg('')
    const cleanEmail = email.trim().toLowerCase()
    if (!cleanEmail) {
      setErr('Email is required')
      return
    }
    if (mode === 'register' && !fullName.trim()) {
      setErr('Full name is required')
      return
    }
    setBusy(true)
    try {
      const res = await authRequestOtp(cleanEmail, mode, fullName.trim())
      setCooldown(res.resend_cooldown_seconds || 45)
      setInfoMsg(res.message || `6-digit verification code sent to ${cleanEmail}`)
      setStep('otp')
    } catch (error) {
      setErr(error.message || 'Could not send verification code')
    } finally {
      setBusy(false)
    }
  }

  const verifyOtp = async (e) => {
    e.preventDefault()
    setErr('')
    const cleanOtp = otp.trim()
    if (!/^\d{6}$/.test(cleanOtp)) {
      setErr('Enter the 6-digit numeric code sent to your email.')
      return
    }
    setBusy(true)
    try {
      await authVerifyOtp(email.trim().toLowerCase(), cleanOtp, mode)
      const me = await authMe()
      localStorage.setItem('sf_student', JSON.stringify(me))
      onSuccess(me, mode)
    } catch (error) {
      setErr(error.message || 'Verification failed')
    } finally {
      setBusy(false)
    }
  }

  const switchMode = (nextMode) => {
    setMode(nextMode)
    setStep('email')
    setOtp('')
    setErr('')
    setInfoMsg('')
    setCooldown(0)
  }

  return (
    <div style={{
      position: 'fixed', inset: 0, zIndex: 100,
      background: 'rgba(6, 8, 15, 0.82)', backdropFilter: 'blur(8px)',
      display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 16,
    }}>
      <div className="card" style={{ maxWidth: 430, width: '100%', padding: 28 }}>
        <div className="row-between" style={{ marginBottom: 16 }}>
          <div>
            <div className="eyebrow" style={{ marginBottom: 4 }}>Email OTP Authentication</div>
            <h2 style={{ fontSize: 20 }}>
              {mode === 'login' ? 'Sign in to SkillForge' : 'Create your account'}
            </h2>
          </div>
          <button className="btn btn-ghost btn-sm" type="button" onClick={onClose} aria-label="Close">
            <Icon name="close" size={16} />
          </button>
        </div>

        <p className="muted" style={{ fontSize: 13, marginBottom: 18 }}>
          {step === 'email'
            ? 'We will send a single-use 6-digit verification code to your email (expires in 5 minutes).'
            : `Enter the 6-digit code sent to ${email.trim().toLowerCase()}.`}
        </p>

        {step === 'email' ? (
          <form onSubmit={sendOtp} className="col gap-12">
            {mode === 'register' && (
              <div className="field">
                <label className="label">Full name</label>
                <input
                  className="input"
                  placeholder="e.g. Aarav Sharma"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  required
                />
              </div>
            )}
            <div className="field">
              <label className="label">Email</label>
              <input
                className="input"
                type="email"
                placeholder="student@university.edu"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            {err && (
              <div className="error-box" style={{ padding: '10px 12px', fontSize: 13 }}>
                <Icon name="alert" size={14} /> {err}
              </div>
            )}

            <button
              className="btn btn-primary"
              type="submit"
              disabled={busy}
              style={{ width: '100%', justifyContent: 'center', marginTop: 4 }}
            >
              {busy ? 'Sending Code…' : 'Send 6-Digit OTP'}
            </button>
          </form>
        ) : (
          <form onSubmit={verifyOtp} className="col gap-12">
            {infoMsg && (
              <div className="card pad-12 tiny" style={{ background: 'rgba(34, 211, 238, 0.08)', borderColor: 'rgba(34, 211, 238, 0.3)' }}>
                {infoMsg}
              </div>
            )}
            <div className="field">
              <label className="label">6-Digit Verification Code</label>
              <input
                className="input"
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={6}
                placeholder="000000"
                value={otp}
                onChange={(e) => setOtp(e.target.value.replace(/\D/g, '').slice(0, 6))}
                style={{ letterSpacing: 6, fontSize: 20, fontWeight: 700, textAlign: 'center', fontFamily: 'var(--mono)' }}
                required
              />
            </div>

            {err && (
              <div className="error-box" style={{ padding: '10px 12px', fontSize: 13 }}>
                <Icon name="alert" size={14} /> {err}
              </div>
            )}

            <button
              className="btn btn-primary"
              type="submit"
              disabled={busy || otp.length !== 6}
              style={{ width: '100%', justifyContent: 'center' }}
            >
              {busy ? 'Verifying…' : 'Verify & Continue'}
            </button>

            <div className="row between wrap-flex gap-8" style={{ marginTop: 4 }}>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                disabled={busy || cooldown > 0}
                onClick={() => sendOtp()}
              >
                {cooldown > 0 ? `Resend in ${cooldown}s` : 'Resend OTP'}
              </button>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                disabled={busy}
                onClick={() => {
                  setStep('email')
                  setOtp('')
                  setErr('')
                  setInfoMsg('')
                }}
              >
                Change Email
              </button>
            </div>
          </form>
        )}

        <div style={{ marginTop: 16, textAlign: 'center', fontSize: 13 }} className="muted">
          {mode === 'login' ? (
            <>New student? <button type="button" className="nav-link" style={{ display: 'inline', padding: 0 }} onClick={() => switchMode('register')}>Create an account</button></>
          ) : (
            <>Already registered? <button type="button" className="nav-link" style={{ display: 'inline', padding: 0 }} onClick={() => switchMode('login')}>Sign in with OTP</button></>
          )}
        </div>
      </div>
    </div>
  )
}

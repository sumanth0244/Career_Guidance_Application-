/* Nightgrid Game Engine helpers: regex mission check evaluator & Web Audio synth FX */

export function evalNightgridChecks(code, checks = []) {
  const text = String(code || '')
  return checks.map((c) => {
    try {
      const re = new RegExp(c.pattern, c.flags || 'i')
      let matched = re.test(text)
      if (!matched && c.altPattern) {
        matched = new RegExp(c.altPattern, c.flags || 'i').test(text)
      }
      return { check: c, passed: c.mustNotMatch ? !matched : matched }
    } catch {
      return { check: c, passed: false }
    }
  })
}

let _audioCtx = null

export function beep(freq, dur, type = 'triangle', gain = 0.04, delay = 0, enabled = true) {
  if (!enabled || typeof window === 'undefined') return
  const Ctx = window.AudioContext || window.webkitAudioContext
  if (!Ctx) return
  if (!_audioCtx) _audioCtx = new Ctx()
  if (_audioCtx.state === 'suspended') {
    _audioCtx.resume().catch(() => {})
  }
  const t = _audioCtx.currentTime + delay
  const osc = _audioCtx.createOscillator()
  const g = _audioCtx.createGain()
  osc.type = type
  osc.frequency.setValueAtTime(freq, t)
  g.gain.setValueAtTime(0.0001, t)
  g.gain.exponentialRampToValueAtTime(gain, t + 0.01)
  g.gain.exponentialRampToValueAtTime(0.0001, t + dur)
  osc.connect(g)
  g.connect(_audioCtx.destination)
  osc.start(t)
  osc.stop(t + dur + 0.02)
}

export function playNightgridFx(kind, enabled = true) {
  if (!enabled) return
  if (kind === 'pass') {
    beep(523.25, 0.09, 'triangle', 0.045, 0, true)
    beep(659.25, 0.09, 'triangle', 0.045, 0.08, true)
    beep(783.99, 0.14, 'triangle', 0.05, 0.16, true)
  } else if (kind === 'fail') {
    beep(220, 0.11, 'sawtooth', 0.03, 0, true)
    beep(175, 0.14, 'sawtooth', 0.03, 0.1, true)
  } else {
    beep(440, 0.05, 'sine', 0.025, 0, true)
  }
}

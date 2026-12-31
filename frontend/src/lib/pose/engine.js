// Rule-based movement analysis for Flexoryn Home. A line-for-line mirror of backend/apps/homeworkout/engine.py: the same recorded sequence
// must give the same repetitions in both (checked by e2e/home_engine.mjs). Landmarks are MediaPipe Pose order: [x, y, visibility], y pointing down.
export const IDX = { LS: 11, RS: 12, LE: 13, RE: 14, LW: 15, RW: 16, LH: 23, RH: 24, LK: 25, RK: 26, LA: 27, RA: 28 }
const MIN_VISIBILITY = 0.5
const SMOOTHING = 0.5
const DESCENT_MARGIN = 10
const { LS, RS, LE, RE, LW, RW, LH, RH, LK, RK, LA, RA } = IDX

// the joint angles the app can measure: the angle at the middle point, on the left and on the right
export const JOINT_SETS = {
  knee: [[LH, LK, LA], [RH, RK, RA]],        // hip - knee - ankle
  hip: [[LS, LH, LK], [RS, RH, RK]],         // shoulder - hip - knee
  elbow: [[LS, LE, LW], [RS, RE, RW]],       // shoulder - elbow - wrist
  shoulder: [[LH, LS, LE], [RH, RS, RE]],    // hip - shoulder - elbow
}

export const angle = (a, b, c) => {
  const v1x = a[0] - b[0], v1y = a[1] - b[1], v2x = c[0] - b[0], v2y = c[1] - b[1]
  const n = Math.hypot(v1x, v1y) * Math.hypot(v2x, v2y)
  if (n < 1e-9) return 180
  return (Math.acos(Math.max(-1, Math.min(1, (v1x * v2x + v1y * v2y) / n))) * 180) / Math.PI
}
const vis = (lm, i) => (lm && lm[i] && lm[i].length > 2 ? lm[i][2] : 0)
const seen = (lm, ...ids) => ids.every((i) => vis(lm, i) >= MIN_VISIBILITY)
const mean = (xs) => { const v = xs.filter((x) => x != null); return v.length ? v.reduce((p, q) => p + q, 0) / v.length : null }

export function jointAngles(lm, joint) {
  return JOINT_SETS[joint].map(([a, b, c]) => (seen(lm, a, b, c) ? angle(lm[a], lm[b], lm[c]) : null))
}

const tilt = (lm, a, b) => {
  if (!seen(lm, a, b)) return null
  const d = Math.abs((Math.atan2(lm[b][1] - lm[a][1], lm[b][0] - lm[a][0]) * 180) / Math.PI)
  return Math.min(d, 180 - d)
}

export function bodyMetrics(lm) {
  const out = { lean: null, balance: null, body_line: null, knee: null, hip: null, elbow: null, shoulder: null, elbow_balance: null, shoulder_tilt: null, hip_tilt: null }
  const sides = [[LS, LH, LA], [RS, RH, RA]].filter(([s, h]) => seen(lm, s, h))
  if (sides.length) {
    const leans = []
    for (const [s, h] of sides) {
      const vx = lm[s][0] - lm[h][0], vy = lm[s][1] - lm[h][1], n = Math.hypot(vx, vy)
      if (n > 1e-9) leans.push((Math.acos(Math.max(-1, Math.min(1, -vy / n))) * 180) / Math.PI)
    }
    if (leans.length) out.lean = mean(leans)
  }
  const lines = sides.filter(([, , a]) => seen(lm, a)).map(([s, h, a]) => angle(lm[s], lm[h], lm[a]))
  if (lines.length) out.body_line = mean(lines)
  const k = jointAngles(lm, 'knee')
  if (k[0] != null && k[1] != null) out.balance = Math.abs(k[0] - k[1])
  for (const name of ['knee', 'hip', 'elbow', 'shoulder']) out[name] = mean(jointAngles(lm, name))
  const e = jointAngles(lm, 'elbow')
  if (e[0] != null && e[1] != null) out.elbow_balance = Math.abs(e[0] - e[1])
  out.shoulder_tilt = tilt(lm, LS, RS)
  out.hip_tilt = tilt(lm, LH, RH)
  return out
}

const combine = (angles, how) => {
  const v = angles.filter((a) => a != null)
  if (!v.length) return null
  if (how === 'min') return Math.min(...v)
  if (how === 'max') return Math.max(...v)
  return v.reduce((p, q) => p + q, 0) / v.length
}
const breached = (op, value, limit) => value != null && (op === 'gt' ? value > limit : value < limit)
const round1 = (x) => Math.round(x * 10) / 10

/** The counting limits in the 'angle falls, then comes back' form. For direction 'up' the limits are real angles and are mirrored (180 minus the angle). */
export function normalised(cfg) {
  if (cfg.direction === 'up') return { flip: true, top: 180 - cfg.top, count_below: 180 - cfg.count_above, good_below: 180 - cfg.good_above }
  return { flip: false, top: cfg.top, count_below: cfg.count_below, good_below: cfg.good_below }
}

// which body lines turn red for each measure (pairs of landmark numbers)
export const SEGMENTS = {
  knee: [[LH, LK], [LK, LA], [RH, RK], [RK, RA]],
  hip: [[LS, LH], [LH, LK], [RS, RH], [RH, RK]],
  elbow: [[LS, LE], [LE, LW], [RS, RE], [RE, RW]],
  shoulder: [[LH, LS], [LS, LE], [RH, RS], [RS, RE]],
  lean: [[LS, LH], [RS, RH]],
  body_line: [[LS, LH], [LH, LA], [RS, RH], [RH, RA], [LH, LK], [LK, LA], [RH, RK], [RK, RA]],
  balance: [[LH, LK], [LK, LA], [RH, RK], [RK, RA]],
  elbow_balance: [[LS, LE], [LE, LW], [RS, RE], [RE, RW]],
  shoulder_tilt: [[LS, RS]],
  hip_tilt: [[LH, RH]],
}

const RED_MS = 1500   // how long the lines stay red after a repetition that was flagged

export class RepCounter {
  constructor(config) {
    this.cfg = config
    this.n = normalised(config)
    this.smoothed = null
    this.phase = 'ready'
    this.armed = false
    this.startMs = 0
    this.minAngle = 999
    this.depthReached = false
    this.deepest = {}
    this.reps = []
    this.lastAngle = null
    this.liveIssues = []
    this.liveBad = []
    this.flash = null
    this.visible = false
    this.now = 0
  }

  update(tMs, lm) {
    const cfg = this.cfg, n = this.n
    this.now = tMs
    let raw = combine(jointAngles(lm, cfg.joint), cfg.combine)
    this.visible = raw != null
    if (raw == null) { this.liveBad = []; this.liveIssues = []; return null }
    if (n.flip) raw = 180 - raw
    this.smoothed = this.smoothed == null ? raw : SMOOTHING * raw + (1 - SMOOTHING) * this.smoothed
    const a = this.smoothed
    this.lastAngle = n.flip ? 180 - a : a
    const top = n.top
    const m = bodyMetrics(lm)
    this.liveBad = this.#issues(m)
    this.liveIssues = this.liveBad.slice()
    if (!this.armed) {
      if (a >= top) this.armed = true
      return null
    }
    if (this.phase === 'ready') {
      if (a < top - DESCENT_MARGIN) { this.phase = 'down'; this.startMs = tMs; this.minAngle = a; this.depthReached = false; this.deepest = m }
      return null
    }
    if (a < this.minAngle) { this.minAngle = a; this.deepest = m }
    if (a < n.count_below) this.depthReached = true
    this.liveIssues = this.depthReached ? this.#issues(this.deepest) : this.liveBad.slice()
    if (a >= top) {
      this.phase = 'ready'
      if (!this.depthReached) return null
      const rep = this.#finish(tMs)
      this.liveIssues = this.liveBad.slice()
      return rep
    }
    return null
  }

  #issues(m) {
    return (this.cfg.checks || []).filter((c) => breached(c.op, m[c.metric], c.limit)).map((c) => c.id)
  }

  #finish(tMs) {
    const cfg = this.cfg
    const duration = Math.round(tMs - this.startMs)
    const issues = []
    if (duration < cfg.min_rep_ms) issues.push('too_fast')
    if (this.minAngle > this.n.good_below) issues.push('shallow')
    issues.push(...this.#issues(this.deepest))
    const extreme = this.n.flip ? 180 - this.minAngle : this.minAngle
    const rep = { index: this.reps.length + 1, min_angle: round1(extreme), duration_ms: duration, issues }
    this.reps.push(rep)
    if (issues.length) this.flash = { issues, at: tMs }
    return rep
  }

  /** The measures whose body lines are red right now: a check that is broken at this moment, or a flagged repetition that has just ended. Display only. */
  badMetrics() {
    const cfg = this.cfg, out = new Set()
    const byId = Object.fromEntries((cfg.checks || []).map((c) => [c.id, c.metric]))
    for (const id of this.liveBad) if (byId[id]) out.add(byId[id])
    if (this.flash && this.now - this.flash.at < RED_MS) {
      for (const id of this.flash.issues) out.add(byId[id] || cfg.joint)
    }
    return out
  }
}

/** For held exercises (plank, wall sit): one repetition per hold of `hold_ms` inside the position band `hold` = {metric, min, max}. */
export class HoldCounter {
  constructor(config) {
    this.cfg = config
    this.smoothed = null
    this.holding = false
    this.startMs = 0
    this.frames = 0
    this.bad = {}
    this.sum = 0
    this.reps = []
    this.lastAngle = null
    this.liveIssues = []
    this.liveBad = []
    this.armed = true
    this.visible = false
    this.holdMsNow = 0
    this.now = 0
  }

  update(tMs, lm) {
    const h = this.cfg.hold
    this.now = tMs
    const m = bodyMetrics(lm)
    const raw = m[h.metric]
    this.visible = raw != null
    if (raw == null) { this.holding = false; this.holdMsNow = 0; this.liveIssues = []; this.liveBad = []; return null }
    this.smoothed = this.smoothed == null ? raw : SMOOTHING * raw + (1 - SMOOTHING) * this.smoothed
    const a = this.smoothed
    this.lastAngle = a
    const nowBad = []
    for (const c of this.cfg.checks || []) {
      if (breached(c.op, m[c.metric], c.limit)) nowBad.push(c.id)
    }
    // Show form corrections even before a valid hold has started or while the hold angle is lost.
    this.liveBad = nowBad
    this.liveIssues = nowBad
    if (!(h.min <= a && a <= h.max)) { this.holding = false; this.holdMsNow = 0; return null }
    if (!this.holding) { this.holding = true; this.startMs = tMs; this.frames = 0; this.bad = {}; this.sum = 0 }
    this.frames += 1
    this.sum += a
    for (const id of nowBad) this.bad[id] = (this.bad[id] || 0) + 1
    this.holdMsNow = tMs - this.startMs
    if (this.holdMsNow >= this.cfg.hold_ms) {
      const issues = Object.entries(this.bad).filter(([, k]) => k >= 0.25 * this.frames).map(([id]) => id)
      const rep = { index: this.reps.length + 1, min_angle: round1(this.sum / this.frames), duration_ms: Math.round(this.holdMsNow), issues }
      this.reps.push(rep)
      this.startMs = tMs; this.frames = 0; this.bad = {}; this.sum = 0
      return rep
    }
    return null
  }

  badMetrics() {
    const byId = Object.fromEntries((this.cfg.checks || []).map((c) => [c.id, c.metric]))
    return new Set(this.liveBad.map((id) => byId[id]).filter(Boolean))
  }
}

export const makeCounter = (config) => (config.mode === 'hold' ? new HoldCounter(config) : new RepCounter(config))

export function run(config, frames) {
  const rc = makeCounter(config)
  for (const [t, lm] of frames) rc.update(t, lm)
  return rc.reps
}

const FIX_FAST = 'Slow down. Take about two seconds to go down and two to come back up.'
const FIX_SHALLOW = 'Move through a fuller range each repetition, as far as is comfortable, until the guide angle is reached.'

/** What to work on next time: the most frequent flagged conditions (at most three) with fixed how-to-fix sentences. Nothing is generated. */
export function improve(config, counts, records = []) {
  const msgs = { too_fast: [config.messages?.too_fast, FIX_FAST], shallow: [config.messages?.shallow, FIX_SHALLOW] }
  for (const c of config.checks || []) msgs[c.id] = [c.message, c.tip || c.message]
  return Object.entries(counts).sort((a, b) => b[1] - a[1]).filter(([k, v]) => msgs[k] && v > 0).slice(0, 3)
    .map(([id, count]) => ({ id, count, reps: records.filter((r) => r.issues.includes(id)).map((r) => r.index), message: msgs[id][0], tip: msgs[id][1] }))
}

export function summarise(config, records) {
  const n = records.length
  const counts = {}
  for (const r of records) for (const i of r.issues) counts[i] = (counts[i] || 0) + 1
  const angles = records.map((r) => r.min_angle)
  const msgs = config.messages || {}
  const feedback = Object.entries(counts).sort((a, b) => b[1] - a[1]).filter(([k, v]) => msgs[k] && v > 0).map(([k]) => msgs[k])
  if (n && !feedback.length) feedback.push('Good work. Every repetition stayed within the reference conditions.')
  return {
    clean_reps: records.filter((r) => !r.issues.length).length,
    avg_min_angle: n ? round1(angles.reduce((p, q) => p + q, 0) / n) : null,
    best_min_angle: n ? (config.direction === 'up' ? Math.max(...angles) : Math.min(...angles)) : null,
    avg_rep_seconds: n ? Math.round((records.reduce((p, r) => p + r.duration_ms, 0) / n / 1000) * 100) / 100 : null,
    issue_counts: counts,
    feedback,
  }
}

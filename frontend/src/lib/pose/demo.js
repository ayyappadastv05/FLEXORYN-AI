// Exercise-specific guide figures for Flexoryn Home.
// The guide is illustrative; the live camera still measures the exercise's configured joint angles.
import { normalised } from './engine.js'

const rad = (d) => (d * Math.PI) / 180
const at = (o, d, len) => [o[0] + len * Math.cos(d), o[1] + len * Math.sin(d)]

export function synthLandmarks(joint, thetaDeg, { lean = 10, imbalance = 0, lineDev = 0, upright = false, armPose = 'hanging' } = {}) {
  const lm = Array.from({ length: 33 }, () => [0, 0, 0])
  const th = rad(thetaDeg)
  const set = (i, p) => { lm[i] = [p[0], p[1], 0.99] }
  let shift = 0.25
  if (joint === 'knee') {
    const ankle = [0.5, 0.9]
    const knee = [0.5 + 0.2 * Math.sin(rad(20)), 0.9 - 0.2 * Math.cos(rad(20))]
    const base = Math.atan2(ankle[1] - knee[1], ankle[0] - knee[0])
    const hip = at(knee, base - th, 0.22)
    const shoulder = at(hip, rad(-90 + lean), 0.3)
    for (const [h, k, a, s] of [[23, 25, 27, 11], [24, 26, 28, 12]]) { set(h, hip); set(k, knee); set(a, ankle); set(s, shoulder) }
    if (imbalance) {
      const progress = Math.max(0, Math.min(1, (170 - thetaDeg) / 75))
      set(24, at(knee, base - (th - rad(imbalance * progress)), 0.22))
    }
    for (const [e, w, s] of [[13, 15, 11], [14, 16, 12]]) { set(e, [lm[s][0] + 0.12, lm[s][1] + 0.05]); set(w, [lm[s][0] + 0.24, lm[s][1] + 0.02]) }
    set(0, at(shoulder, rad(-90 + lean), 0.09))
  } else if (joint === 'hip') {
    const hip = [0.5, 0.55], knee = [0.5, 0.74], ankle = [0.5, 0.92]
    const d = rad(90) - th
    const shoulder = at(hip, d, 0.3)
    for (const [s, h, k, a] of [[11, 23, 25, 27], [12, 24, 26, 28]]) { set(s, shoulder); set(h, hip); set(k, knee); set(a, ankle) }
    for (const [e, w, s] of [[13, 15, 11], [14, 16, 12]]) { set(e, [lm[s][0] + 0.06, lm[s][1] + 0.12]); set(w, [lm[s][0] + 0.08, lm[s][1] + 0.24]) }
    set(0, at(shoulder, d, 0.09))
    shift = 0.15
  } else if (joint === 'shoulder') {
    const shoulder = [0.5, 0.28], hip = [0.5, 0.58], knee = [0.5, 0.76], ankle = [0.5, 0.93]
    const d = rad(90) - th
    const elbow = at(shoulder, d, 0.16), wrist = at(elbow, d, 0.15)
    for (const [s, e, w, h, k, a] of [[11, 13, 15, 23, 25, 27], [12, 14, 16, 24, 26, 28]]) { set(s, shoulder); set(e, elbow); set(w, wrist); set(h, hip); set(k, knee); set(a, ankle) }
    set(0, [shoulder[0], shoulder[1] - 0.09])
    shift = 0.15
  } else if (joint === 'elbow' && armPose === 'overhead') {
    const shoulder = [0.5, 0.28], hip = [0.5, 0.58], knee = [0.5, 0.76], ankle = [0.5, 0.93]
    const elbow = [0.5, 0.12]
    const wrist = at(elbow, rad(90 - thetaDeg), 0.15)
    for (const [s, e, w, h, k, a] of [[11, 13, 15, 23, 25, 27], [12, 14, 16, 24, 26, 28]]) { set(s, shoulder); set(e, elbow); set(w, wrist); set(h, hip); set(k, knee); set(a, ankle) }
    set(0, [shoulder[0], shoulder[1] - 0.09])
    shift = 0.15
  } else if (joint === 'elbow' && armPose === 'press') {
    const shoulder = [0.5, 0.28], hip = [0.5, 0.58], knee = [0.5, 0.76], ankle = [0.5, 0.93]
    for (const [s, e, w, h, k, a, direction] of [
      [11, 13, 15, 23, 25, 27, -1],
      [12, 14, 16, 24, 26, 28, 1],
    ]) {
      const sh = [shoulder[0] + direction * 0.025, shoulder[1]]
      const elbow = [shoulder[0] + direction * 0.15, shoulder[1] + 0.12]
      const base = Math.atan2(sh[1] - elbow[1], sh[0] - elbow[0])
      const wrist = at(elbow, base + th, 0.15)
      set(s, sh); set(e, elbow); set(w, wrist); set(h, hip); set(k, knee); set(a, ankle)
    }
    set(0, [shoulder[0], shoulder[1] - 0.09])
    shift = 0.15
  } else if (joint === 'elbow' && upright) {
    const shoulder = [0.5, 0.28], hip = [0.5, 0.58], knee = [0.5, 0.76], ankle = [0.5, 0.93]
    const elbow = [0.5, 0.44]
    const wrist = at(elbow, rad(90 - thetaDeg), 0.15)
    for (const [s, e, w, h, k, a] of [[11, 13, 15, 23, 25, 27], [12, 14, 16, 24, 26, 28]]) { set(s, shoulder); set(e, elbow); set(w, wrist); set(h, hip); set(k, knee); set(a, ankle) }
    set(0, [shoulder[0], shoulder[1] - 0.09])
    shift = 0.15
  } else {
    const wrist = [0.3, 0.8]
    const elbow = [0.3 + 0.12 * Math.sin(rad(10)), 0.8 - 0.12 * Math.cos(rad(10))]
    const base = Math.atan2(wrist[1] - elbow[1], wrist[0] - elbow[0])
    const armDir = base - th
    const shoulder = [elbow[0] + 0.14 * Math.cos(armDir), elbow[1] + 0.14 * Math.sin(armDir)]
    const bodyDir = Math.atan2(0.75 - shoulder[1], 0.85 - shoulder[0])
    const hip = [shoulder[0] + 0.3 * Math.cos(bodyDir), shoulder[1] + 0.3 * Math.sin(bodyDir)]
    const dev = rad(lineDev)
    const ankle = [hip[0] + 0.35 * Math.cos(bodyDir + dev), hip[1] + 0.35 * Math.sin(bodyDir + dev)]
    const knee = [(hip[0] + ankle[0]) / 2, (hip[1] + ankle[1]) / 2]
    for (const [s, e, w, h, k, a] of [[11, 13, 15, 23, 25, 27], [12, 14, 16, 24, 26, 28]]) { set(s, shoulder); set(e, elbow); set(w, wrist); set(h, hip); set(k, knee); set(a, ankle) }
    set(0, [shoulder[0] - 0.09 * Math.cos(bodyDir), shoulder[1] - 0.09 * Math.sin(bodyDir)])
    shift = 0.15
  }
  for (const p of lm) if (p[2] > 0) p[0] -= shift
  return lm
}

export function demoAngle(config, tMs, { repMs = 2600, restMs = 1200, depth } = {}) {
  const n = normalised(config)
  const top = n.top + 10
  const bottom = depth != null ? (n.flip ? 180 - depth : depth) : n.flip ? 180 - Math.min(178, config.good_above + 4) : n.good_below - 8
  let a = top
  if (tMs >= restMs) {
    const phase = ((tMs - restMs) % (repMs + 500)) / repMs
    if (phase < 1) a = top - (top - bottom) * (0.5 - 0.5 * Math.cos(2 * Math.PI * phase))
  }
  return n.flip ? 180 - a : a
}

const move = (lm, ids, dx = 0, dy = 0) => {
  for (const i of ids) if (lm[i]?.[2] > 0) { lm[i][0] += dx; lm[i][1] += dy }
}
const rotate = (lm, ids, degrees, center = [0.5, 0.55]) => {
  const a = rad(degrees), c = Math.cos(a), s = Math.sin(a)
  for (const i of ids) if (lm[i]?.[2] > 0) {
    const x = lm[i][0] - center[0], y = lm[i][1] - center[1]
    lm[i][0] = center[0] + x * c - y * s
    lm[i][1] = center[1] + x * s + y * c
  }
}
const ALL = [0, 11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28]
const LEFT = [11, 13, 15, 23, 25, 27]
const RIGHT = [12, 14, 16, 24, 26, 28]
const UPPER = [0, 11, 12, 13, 14, 15, 16]
const LEGS = [23, 24, 25, 26, 27, 28]

function poseFor(config, tMs, opts) {
  const slug = opts.slug || config.slug || ''
  const held = config.mode === 'hold'
  const metric = held ? config.hold.metric : config.joint
  const angle = held ? (metric === 'body_line' ? 100 : (config.hold.min + config.hold.max) / 2) : demoAngle(config, tMs, opts)
  const upright = metric === 'elbow' && (config.pose === 'standing' || config.pose === 'hinge' || config.pose === 'lying' || slug === 'wall-push-up')
  const armPose = slug === 'overhead-tricep-extension' ? 'overhead' : slug === 'overhead-press' ? 'press' : 'hanging'
  const lm = synthLandmarks(metric === 'body_line' ? 'elbow' : metric, angle, {
    upright,
    armPose,
    lineDev: held && metric === 'body_line' ? 180 - (config.hold.min + config.hold.max) / 2 : 0,
  })

  // Put the figure into the exercise's real starting posture before adding its movement variation.
  if (config.pose === 'lying' || config.pose === 'quadruped' || (config.pose === 'plank' && metric === 'knee')) {
    rotate(lm, ALL, 90)
  }
  if (slug === 'glute-bridge') {
    // Bridge feet sit near the hips, leaving the knees bent instead of fully straight.
    for (const [k, a] of [[25, 27], [26, 28]]) {
      lm[a][0] = lm[k][0] + 0.18
      lm[a][1] = lm[k][1]
    }
  }
  if (slug === 'bird-dog') {
    // Keep the guide's shoulder-hip-ankle line straight in its all-fours start position.
    for (const [s, h, a] of [[11, 23, 27], [12, 24, 28]]) {
      const dx = lm[s][0] - lm[h][0], dy = lm[s][1] - lm[h][1]
      const length = Math.hypot(dx, dy) || 1
      lm[a][0] = lm[h][0] - (dx / length) * 0.36
      lm[a][1] = lm[h][1] - (dy / length) * 0.36
    }
  }
  if (config.pose === 'hinge' && metric === 'elbow') rotate(lm, UPPER, 35, [0.5, 0.58])
  if (config.pose === 'quadruped') {
    move(lm, [15, 16], 0, 0.12)
    move(lm, [13, 14], 0, 0.07)
  }
  if (opts.view === 'front') {
    move(lm, LEFT, -0.055, 0)
    move(lm, RIGHT, 0.055, 0)
  }

  const progress = held ? 0.6 : (() => {
    const n = normalised(config)
    const a = n.flip ? 180 - angle : angle
    return Math.max(0, Math.min(1, (n.top - a) / Math.max(1, n.top - n.good_below)))
  })()
  const side = tMs % 4200 < 2100 ? 1 : -1

  // Legs: each pattern now has its own stance rather than reusing a plain squat figure.
  if (['reverse-lunge', 'lunge', 'forward-lunge', 'split-squat', 'bulgarian-split-squat'].includes(slug)) {
    move(lm, RIGHT, slug === 'reverse-lunge' ? -0.10 : 0.10, 0.025)
    if (slug === 'bulgarian-split-squat') move(lm, [12, 14, 16, 24, 26, 28], 0.02, -0.08)
  } else if (slug === 'curtsy-lunge') {
    move(lm, RIGHT, -0.11, 0.03)
  } else if (['side-lunge', 'sumo-squat'].includes(slug)) {
    move(lm, LEFT, -0.09, 0)
    move(lm, RIGHT, 0.09, 0)
  } else if (slug === 'step-up') {
    move(lm, RIGHT, 0.08, -0.13)
  } else if (slug === 'standing-knee-raise') {
    move(lm, side > 0 ? RIGHT : LEFT, 0.02 * side, -0.10)
  } else if (slug === 'jump-squat') {
    move(lm, ALL, 0, -0.045 * (1 - progress) - 0.035 * Math.abs(Math.sin(tMs / 260)))
  } else if (slug === 'wall-sit' || slug === 'chair-squat') {
    move(lm, UPPER, 0.08, 0)
  }

  // Glute and back exercises use lying, quadruped, or hip-hinge positions.
  if (slug === 'single-leg-bridge') {
    move(lm, side > 0 ? RIGHT : LEFT, 0.07 * side, -0.04)
  } else if (slug === 'hip-thrust') {
    move(lm, [0, 11, 12, 23, 24, 25, 26], 0, -0.07)
  } else if (slug === 'donkey-kick' || slug === 'bird-dog') {
    move(lm, side > 0 ? RIGHT : LEFT, 0.05 * side, -0.06)
  } else if (slug === 'standing-kickback') {
    move(lm, RIGHT, -0.08, 0.015)
  } else if (slug === 'superman') {
    move(lm, [11, 12, 13, 14, 15, 16], 0, -0.06)
    move(lm, [27, 28], 0, -0.06)
  } else if (['bent-over-row', 'single-arm-row', 'tricep-kickback'].includes(slug)) {
    rotate(lm, UPPER, slug === 'tricep-kickback' ? 48 : 34, [0.5, 0.58])
  }

  // Chest movements: wall, incline, decline, close and wide hand positions look different.
  if (slug === 'wall-push-up') {
    rotate(lm, ALL, -55, [0.5, 0.60])
  } else if (slug === 'incline-push-up') {
    rotate(lm, ALL, -12)
  } else if (slug === 'decline-push-up') {
    rotate(lm, ALL, 12)
  } else if (slug === 'knee-push-up') {
    // The plank base already has a separate floor-level profile for this variation.
  } else if (slug === 'wide-push-up') {
    move(lm, LEFT, -0.075, 0)
    move(lm, RIGHT, 0.075, 0)
  } else if (slug === 'diamond-push-up' || slug === 'close-grip-push-up') {
    move(lm, LEFT, 0.04, 0)
    move(lm, RIGHT, -0.04, 0)
  } else if (slug === 'staggered-push-up') {
    move(lm, LEFT, 0.08, -0.015)
  } else if (slug === 'pike-push-up') {
    move(lm, [23, 24], 0, -0.13)
    move(lm, [25, 26, 27, 28], 0, -0.04)
  } else if (slug === 'shoulder-tap') {
    move(lm, RIGHT, 0.08, -0.05)
  }

  // Back and shoulder patterns: hinge rows, seated pulls, face pulls, presses and raises.
  if (slug === 'inverted-row') {
    move(lm, UPPER, 0, -0.07)
  } else if (slug === 'floor-press') {
    move(lm, UPPER, 0, 0.07)
  } else if (slug === 'band-seated-row') {
    move(lm, LEGS, 0.05, 0.12)
  } else if (slug === 'single-arm-row') {
    move(lm, RIGHT, 0.06, -0.02)
  } else if (slug === 'face-pull') {
    move(lm, UPPER, 0, -0.10)
  } else if (slug === 'band-lat-pulldown' || slug === 'overhead-press' || slug === 'overhead-tricep-extension' || slug === 'arm-raise-overhead' || slug === 'wall-slide') {
    move(lm, UPPER, 0, -0.14)
  } else if (slug === 'lateral-raise') {
    move(lm, LEFT, -0.06, 0)
    move(lm, RIGHT, 0.06, 0)
  } else if (slug === 'front-raise') {
    rotate(lm, LEFT, -25, [0.5, 0.55])
    rotate(lm, RIGHT, 25, [0.5, 0.55])
  } else if (slug === 'arnold-press') {
    move(lm, LEFT, -0.035, 0.015)
    move(lm, RIGHT, 0.035, 0.015)
  } else if (slug === 'upright-row') {
    move(lm, UPPER, 0, -0.11)
  } else if (['hammer-curl', 'reverse-curl', 'zottman-curl'].includes(slug)) {
    rotate(lm, UPPER, slug === 'hammer-curl' ? -7 : slug === 'reverse-curl' ? 7 : 12, [0.5, 0.58])
  } else if (slug === 'band-pushdown') {
    move(lm, UPPER, 0, 0.08)
  } else if (slug === 'concentration-curl') {
    move(lm, LEGS, 0, 0.08)
    rotate(lm, UPPER, 12, [0.5, 0.58])
  } else if (slug === 'tricep-dip') {
    move(lm, UPPER, 0, 0.06)
    move(lm, LEGS, 0.10, -0.03)
  } else if (slug === 'bicycle-crunch') {
    move(lm, side > 0 ? RIGHT : LEFT, 0.07 * side, -0.06)
  } else if (slug === 'leg-raise') {
    move(lm, RIGHT, 0.04, -0.10)
  } else if (slug === 'v-up') {
    move(lm, ALL, 0, 0)
  } else if (slug === 'dead-bug') {
    move(lm, RIGHT, 0.045, -0.06)
  } else if (slug === 'side-plank') {
    rotate(lm, ALL, 14)
    move(lm, [12, 14, 16], 0.10, -0.04)
  } else if (slug === 'mountain-climber') {
    move(lm, side > 0 ? RIGHT : LEFT, 0.08 * side, -0.07)
  } else if (slug === 'sit-up' || slug === 'crunch') {
    // The hip angle already drives the sit-up or crunch arc; keep the measured joint untouched.
  }

  return lm
}

/** A looping guide figure whose stance and movement are selected by the exercise slug, not just its tracked joint. */
export const demoFrame = (config, tMs, opts = {}) => poseFor(config, tMs, opts)

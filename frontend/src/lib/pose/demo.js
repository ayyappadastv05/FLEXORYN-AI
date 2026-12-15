// A kinematic stick figure for demo mode and the animated exercise guide (same idea as synth_landmarks() in backend/apps/homeworkout/engine.py,
// with an extra upright-arm figure for standing arm exercises). It is NOT a person and NOT a prediction: it only moves the measured joint
// through a known angle so the screens can be shown without a camera. It does not draw the exact pose of every exercise.
import { normalised } from './engine.js'

const rad = (d) => (d * Math.PI) / 180
const at = (o, d, len) => [o[0] + len * Math.cos(d), o[1] + len * Math.sin(d)]

export function synthLandmarks(joint, thetaDeg, { lean = 10, imbalance = 0, lineDev = 0, upright = false } = {}) {
  const lm = Array.from({ length: 33 }, () => [0, 0, 0])   // points the figure does not use stay invisible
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
  } else if (joint === 'hip') {        // legs stay still, the trunk swings about the hip
    const hip = [0.5, 0.55], knee = [0.5, 0.74], ankle = [0.5, 0.92]
    const d = rad(90) - th
    const shoulder = at(hip, d, 0.3)
    for (const [s, h, k, a] of [[11, 23, 25, 27], [12, 24, 26, 28]]) { set(s, shoulder); set(h, hip); set(k, knee); set(a, ankle) }
    for (const [e, w, s] of [[13, 15, 11], [14, 16, 12]]) { set(e, [lm[s][0] + 0.06, lm[s][1] + 0.12]); set(w, [lm[s][0] + 0.08, lm[s][1] + 0.24]) }
    set(0, at(shoulder, d, 0.09))
    shift = 0.15
  } else if (joint === 'shoulder') {   // the body stays still, the arm swings at the shoulder
    const shoulder = [0.5, 0.28], hip = [0.5, 0.58], knee = [0.5, 0.76], ankle = [0.5, 0.93]
    const d = rad(90) - th
    const elbow = at(shoulder, d, 0.16), wrist = at(elbow, d, 0.15)
    for (const [s, e, w, h, k, a] of [[11, 13, 15, 23, 25, 27], [12, 14, 16, 24, 26, 28]]) { set(s, shoulder); set(e, elbow); set(w, wrist); set(h, hip); set(k, knee); set(a, ankle) }
    set(0, [shoulder[0], shoulder[1] - 0.09])
    shift = 0.15
  } else if (joint === 'elbow' && upright) {   // a standing figure: the upper arm hangs, the forearm swings at the elbow
    const shoulder = [0.5, 0.28], hip = [0.5, 0.58], knee = [0.5, 0.76], ankle = [0.5, 0.93]
    const elbow = [0.5, 0.28 + 0.16]
    const wrist = at(elbow, rad(-90) + th, 0.15)
    for (const [s, e, w, h, k, a] of [[11, 13, 15, 23, 25, 27], [12, 14, 16, 24, 26, 28]]) { set(s, shoulder); set(e, elbow); set(w, wrist); set(h, hip); set(k, knee); set(a, ankle) }
    set(0, [shoulder[0], shoulder[1] - 0.09])
    shift = 0.15
  } else {
    const wrist = [0.3, 0.8]
    const elbow = [0.3 + 0.12 * Math.sin(rad(10)), 0.8 - 0.12 * Math.cos(rad(10))]
    const base = Math.atan2(wrist[1] - elbow[1], wrist[0] - elbow[0])
    const shoulder = [elbow[0] + 0.14 * Math.cos(base - th), elbow[1] + 0.14 * Math.sin(base - th)]
    const bodyDir = Math.atan2(0.75 - shoulder[1], 0.85 - shoulder[0])
    const hip = [shoulder[0] + 0.3 * Math.cos(bodyDir), shoulder[1] + 0.3 * Math.sin(bodyDir)]
    const dev = rad(lineDev)
    const ankle = [hip[0] + 0.35 * Math.cos(bodyDir + dev), hip[1] + 0.35 * Math.sin(bodyDir + dev)]
    const knee = [(hip[0] + ankle[0]) / 2, (hip[1] + ankle[1]) / 2]
    for (const [s, e, w, h, k, a] of [[11, 13, 15, 23, 25, 27], [12, 14, 16, 24, 26, 28]]) { set(s, shoulder); set(e, elbow); set(w, wrist); set(h, hip); set(k, knee); set(a, ankle) }
    set(0, [shoulder[0] - 0.09 * Math.cos(bodyDir), shoulder[1] - 0.09 * Math.sin(bodyDir)])
    shift = 0.15
  }
  for (const p of lm) if (p[2] > 0) p[0] -= shift   // centre the figure in the frame; moving every point equally changes no angle
  return lm
}

/** The joint angle at time t for a looping demo: a short rest in the start position, then smooth repetitions to the far end and back. */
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

/** The held position for hold exercises: the middle of the position band, shown as the figure that gives that measure. */
function holdFrame(config) {
  const { metric, min, max } = config.hold
  const v = (min + max) / 2
  return metric === 'body_line' ? synthLandmarks('elbow', 100, { lineDev: 180 - v }) : synthLandmarks(metric, v)
}

const upright = (config) => config.joint === 'elbow' && ['standing', 'hinge'].includes(config.pose)
export const demoFrame = (config, tMs, opts = {}) => (config.mode === 'hold' ? holdFrame(config) : synthLandmarks(config.joint, demoAngle(config, tMs, opts), { ...opts, upright: upright(config) }))

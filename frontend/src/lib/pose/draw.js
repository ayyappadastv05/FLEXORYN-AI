// Draws the skeleton on a canvas that sits over the video. Landmarks are [x, y, visibility] normalised to 0..1 of the canvas.
// Lines are green while the form is right and turn red where a rule is broken. Each tracked angle is written next to its joint in degrees.
import { SEGMENTS, bodyMetrics } from './engine.js'

const LINKS = [[11, 12], [11, 13], [13, 15], [12, 14], [14, 16], [11, 23], [12, 24], [23, 24], [23, 25], [25, 27], [24, 26], [26, 28], [27, 31], [28, 32]]
const JOINTS = [11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28]
const GREEN = '#22c55e', RED = '#ef4444'
const VERTEX = { knee: [25, 26], hip: [23, 24], elbow: [13, 14], shoulder: [11, 12], lean: [23, 24], body_line: [23, 24], balance: [25, 26], elbow_balance: [13, 14], shoulder_tilt: [11, 12], hip_tilt: [23, 24] }
export const METRIC_LABEL = { knee: 'Knee', hip: 'Hip', elbow: 'Elbow', shoulder: 'Shoulder', lean: 'Torso lean', body_line: 'Body line', balance: 'Knee difference', elbow_balance: 'Arm difference', shoulder_tilt: 'Shoulder tilt', hip_tilt: 'Hip tilt' }

/** The numbers to show for an exercise: [{ metric, label, value, bad }] for the measures in config.show, from the measured landmarks. */
export function readouts(config, lm, bad = new Set()) {
  if (!lm || !config?.show) return []
  const m = bodyMetrics(lm)
  return config.show.map((metric) => ({ metric, label: METRIC_LABEL[metric] || metric, value: m[metric], bad: bad.has(metric) }))
}

export function drawSkeleton(canvas, lm, { bad = new Set(), flagged = false, mirror = false, show = [] } = {}) {
  const ctx = canvas.getContext('2d')
  const w = canvas.width, h = canvas.height
  ctx.clearRect(0, 0, w, h)
  if (!lm) return
  const px = (p) => [(mirror ? 1 - p[0] : p[0]) * w, p[1] * h]
  const ok = (i) => lm[i] && lm[i][2] >= 0.5
  const redKeys = new Set()
  for (const metric of bad) for (const [a, b] of SEGMENTS[metric] || []) redKeys.add(`${Math.min(a, b)}-${Math.max(a, b)}`)
  if (flagged && !bad.size) for (const [a, b] of LINKS) redKeys.add(`${Math.min(a, b)}-${Math.max(a, b)}`)
  ctx.lineWidth = Math.max(3, w / 150)
  ctx.lineCap = 'round'
  for (const pass of [GREEN, RED]) {
    ctx.strokeStyle = pass
    for (const [a, b] of LINKS) {
      if (!ok(a) || !ok(b)) continue
      const isRed = redKeys.has(`${Math.min(a, b)}-${Math.max(a, b)}`)
      if ((pass === RED) !== isRed) continue
      if (isRed) ctx.lineWidth = Math.max(4, w / 110)
      const [x1, y1] = px(lm[a]), [x2, y2] = px(lm[b])
      ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke()
      ctx.lineWidth = Math.max(3, w / 150)
    }
  }
  if (ok(0)) {   // head, drawn only for the simple guide figure; a real camera nose point is small and is skipped
    const [hx, hy] = px(lm[0])
    ctx.strokeStyle = GREEN
    ctx.beginPath(); ctx.arc(hx, hy, w / 22, 0, Math.PI * 2); ctx.stroke()
  }
  ctx.fillStyle = '#ffffff'
  for (const i of JOINTS) {
    if (!ok(i)) continue
    const [x, y] = px(lm[i])
    ctx.beginPath(); ctx.arc(x, y, Math.max(4, w / 120), 0, Math.PI * 2); ctx.fill()
  }
  // degree numbers beside their joints
  const fs = Math.max(13, Math.round(w / 34))
  ctx.font = `700 ${fs}px "Hanken Grotesk Variable", system-ui, sans-serif`
  ctx.textBaseline = 'middle'
  const used = []
  for (const r of show) {
    if (r.value == null) continue
    const idx = (VERTEX[r.metric] || []).find((i) => ok(i))
    if (idx == null) continue
    const [x, y] = px(lm[idx])
    const text = `${r.label} ${Math.round(r.value)}°`
    const tw = ctx.measureText(text).width + fs
    let lx = Math.min(w - tw - 4, Math.max(4, x + fs * 0.9)), ly = Math.min(h - fs, Math.max(fs, y - fs * 1.1))
    while (used.some(([ux, uy]) => Math.abs(ux - lx) < tw && Math.abs(uy - ly) < fs * 1.5)) ly += fs * 1.6   // keep the labels from overlapping
    if (ly > h - fs) ly = Math.max(fs, y + fs * 1.4)
    used.push([lx, ly])
    ctx.fillStyle = 'rgba(0,0,0,0.72)'
    ctx.beginPath(); ctx.roundRect(lx, ly - fs * 0.85, tw, fs * 1.7, fs * 0.5); ctx.fill()
    ctx.lineWidth = 2; ctx.strokeStyle = r.bad ? RED : GREEN; ctx.stroke()
    ctx.fillStyle = r.bad ? '#fecaca' : '#ffffff'
    ctx.fillText(text, lx + fs * 0.5, ly)
  }
}

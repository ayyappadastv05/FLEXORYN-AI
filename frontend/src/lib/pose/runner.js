// Camera + MediaPipe Pose. The pose model and its wasm files are served from this app (public/mediapipe/pose), so video never leaves the phone
// and nothing is fetched from a CDN. Frames are processed one at a time and discarded; nothing is recorded.
const BASE = `${import.meta.env.BASE_URL}mediapipe/pose/`
let loading = null

export function cameraSupport() {
  if (typeof navigator === 'undefined' || !navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    return { ok: false, reason: window.isSecureContext === false
      ? 'The camera only works on a secure page. Open Flexoryn on https:// or localhost, or use the Android app.'
      : 'This browser cannot open the camera.' }
  }
  return { ok: true }
}

function loadScript() {
  if (window.Pose) return Promise.resolve()
  return new Promise((resolve, reject) => {
    const s = document.createElement('script')
    s.src = `${BASE}pose.js`
    s.onload = resolve
    s.onerror = () => reject(new Error('Could not load the pose model files.'))
    document.head.appendChild(s)
  })
}

export function loadPose(modelComplexity = 0) {
  if (loading) return loading
  loading = (async () => {
    await loadScript()
    const pose = new window.Pose({ locateFile: (f) => `${BASE}${f}` })
    pose.setOptions({ modelComplexity, smoothLandmarks: true, enableSegmentation: false, minDetectionConfidence: 0.5, minTrackingConfidence: 0.5 })
    await pose.initialize()
    return pose
  })().catch((e) => { loading = null; throw e })
  return loading
}

/** Open the camera and call onFrame(tMs, landmarks | null) for each analysed frame. Returns { stop }. */
export async function startCamera(video, onFrame, { facing = 'user', modelComplexity = 1 } = {}) {
  const sup = cameraSupport()
  if (!sup.ok) throw new Error(sup.reason)
  let stream
  try {
    stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: facing, width: { ideal: 640 }, height: { ideal: 480 } }, audio: false })
  } catch (e) {
    const denied = e && (e.name === 'NotAllowedError' || e.name === 'SecurityError')
    throw new Error(denied ? 'Camera permission was denied. Allow the camera for Flexoryn in your phone or browser settings, then try again.'
      : e && e.name === 'NotFoundError' ? 'No camera was found on this device.' : 'The camera could not be started. Close other apps that use it and try again.')
  }
  video.srcObject = stream
  video.muted = true
  video.playsInline = true
  let pose
  try {
    await video.play()
    pose = await loadPose(modelComplexity)
  } catch (e) {
    stream.getTracks().forEach((track) => track.stop())
    video.srcObject = null
    throw e
  }
  let stopped = false, t0 = null
  pose.onResults((res) => {
    if (stopped) return
    const now = performance.now()
    t0 ??= now
    const aspect = (video.videoWidth || 4) / (video.videoHeight || 3)
    // angles must be measured in real proportions, not in stretched 0..1 units, so x is scaled by the aspect ratio for the engine only
    const raw = res.poseLandmarks ? res.poseLandmarks.map((p) => [p.x, p.y, p.visibility ?? 0]) : null
    onFrame(now - t0, raw ? raw.map(([x, y, v]) => [x * aspect, y, v]) : null, raw)
  })
  const minFrameInterval = 1000 / 15
  let lastSentAt = 0
  const loop = async () => {
    while (!stopped) {
      if (video.readyState >= 2) {
        const now = performance.now()
        if (now - lastSentAt >= minFrameInterval) {
          lastSentAt = now
          try { await pose.send({ image: video }) } catch { /* a dropped frame is fine */ }
        }
      }
      await new Promise((r) => (video.requestVideoFrameCallback ? video.requestVideoFrameCallback(() => r()) : requestAnimationFrame(() => r())))
    }
  }
  loop()
  return {
    stop() {
      stopped = true
      stream.getTracks().forEach((t) => t.stop())
      video.srcObject = null
    },
  }
}

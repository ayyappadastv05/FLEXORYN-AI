"""Rule-based movement analysis for Flexoryn Home.

Takes body landmarks (MediaPipe Pose order, 33 points of x, y, visibility, y pointing down) frame by frame, works out joint angles with
plain geometry, counts repetitions with a small state machine and flags posture conditions against the thresholds in catalog.py.

There is no machine learning here beyond the pose detector that produces the landmarks. The browser runs the same logic
(frontend/src/lib/pose/engine.js); tests/test_homeworkout.py feeds both the same recorded sequence and requires identical results.
It reads only a few joint angles. It does not judge muscles, injuries, body fat or health, and its limits are only as good as the landmarks it is given.
"""
import math

import numpy as np

L_SHOULDER, R_SHOULDER, L_ELBOW, R_ELBOW, L_WRIST, R_WRIST = 11, 12, 13, 14, 15, 16
L_HIP, R_HIP, L_KNEE, R_KNEE, L_ANKLE, R_ANKLE = 23, 24, 25, 26, 27, 28
# the joint angles the app can measure: the angle at the middle point, on the left and on the right
JOINT_SETS = {
    'knee': ((L_HIP, L_KNEE, L_ANKLE), (R_HIP, R_KNEE, R_ANKLE)),               # hip - knee - ankle
    'hip': ((L_SHOULDER, L_HIP, L_KNEE), (R_SHOULDER, R_HIP, R_KNEE)),           # shoulder - hip - knee
    'elbow': ((L_SHOULDER, L_ELBOW, L_WRIST), (R_SHOULDER, R_ELBOW, R_WRIST)),   # shoulder - elbow - wrist
    'shoulder': ((L_HIP, L_SHOULDER, L_ELBOW), (R_HIP, R_SHOULDER, R_ELBOW)),    # hip - shoulder - elbow
}
MIN_VISIBILITY = 0.5
SMOOTHING = 0.5          # weight of the newest angle in the running average
DESCENT_MARGIN = 10      # degrees below `top` where a repetition is considered started

ISSUE_FAST, ISSUE_SHALLOW = 'too_fast', 'shallow'


def angle(a, b, c):
    """The angle in degrees at point b between the lines b->a and b->c (0 to 180)."""
    a, b, c = (np.asarray(p, dtype=float)[:2] for p in (a, b, c))
    v1, v2 = a - b, c - b
    n = np.linalg.norm(v1) * np.linalg.norm(v2)
    if n < 1e-9:
        return 180.0
    return float(math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(v1, v2)) / n)))))


def _vis(lm, i):
    # Missing landmarks are not visible. Treating them as visible used to let an empty
    # camera frame reach angle(), where indexing an absent joint could crash the session.
    if lm is None or i >= len(lm) or lm[i] is None:
        return 0.0
    return float(lm[i][2]) if len(lm[i]) > 2 else 1.0


def _seen(lm, *ids):
    return all(_vis(lm, i) >= MIN_VISIBILITY for i in ids)


def joint_angles(lm, joint):
    """Left and right angle of the chosen joint (knee, hip, elbow or shoulder); None when that side is not clearly visible."""
    return [angle(lm[a], lm[b], lm[c]) if _seen(lm, a, b, c) else None for a, b, c in JOINT_SETS[joint]]


def _mean(vals):
    vals = [v for v in vals if v is not None]
    return float(sum(vals) / len(vals)) if vals else None


def _tilt(lm, a, b):
    """How far the line between two left/right points is from level, in degrees (0 to 90)."""
    if not _seen(lm, a, b):
        return None
    dx, dy = float(lm[b][0] - lm[a][0]), float(lm[b][1] - lm[a][1])
    d = abs(math.degrees(math.atan2(dy, dx)))
    return float(min(d, 180 - d))


def body_metrics(lm):
    """Posture measures at one instant: lean (torso away from vertical), balance (left/right knee difference), body_line (shoulder-hip-ankle)."""
    out = {'lean': None, 'balance': None, 'body_line': None, 'knee': None, 'hip': None, 'elbow': None, 'shoulder': None,
           'elbow_balance': None, 'shoulder_tilt': None, 'hip_tilt': None}
    sides = [(s, h, a) for s, h, a in ((L_SHOULDER, L_HIP, L_ANKLE), (R_SHOULDER, R_HIP, R_ANKLE)) if _seen(lm, s, h)]
    if sides:
        leans = []
        for s, h, _ in sides:
            v = np.asarray(lm[s][:2], float) - np.asarray(lm[h][:2], float)   # hip -> shoulder
            n = np.linalg.norm(v)
            if n > 1e-9:
                leans.append(math.degrees(math.acos(max(-1.0, min(1.0, float(-v[1]) / n)))))
        if leans:
            out['lean'] = float(np.mean(leans))
    lines = [angle(lm[s], lm[h], lm[a]) for s, h, a in sides if _seen(lm, a)]
    if lines:
        out['body_line'] = float(np.mean(lines))
    k = joint_angles(lm, 'knee')
    if k[0] is not None and k[1] is not None:
        out['balance'] = abs(k[0] - k[1])
    for name in ('knee', 'hip', 'elbow', 'shoulder'):
        out[name] = _mean(joint_angles(lm, name))
    e = joint_angles(lm, 'elbow')
    if e[0] is not None and e[1] is not None:
        out['elbow_balance'] = abs(e[0] - e[1])
    out['shoulder_tilt'], out['hip_tilt'] = _tilt(lm, L_SHOULDER, R_SHOULDER), _tilt(lm, L_HIP, R_HIP)
    return out


def combine(angles, how):
    vals = [a for a in angles if a is not None]
    if not vals:
        return None
    if how == 'min':
        return float(min(vals))
    if how == 'max':
        return float(max(vals))
    return float(sum(vals) / len(vals))


def _breached(op, value, limit):
    return value is not None and (value > limit if op == 'gt' else value < limit)


def normalised(config):
    """The counting limits in the 'angle falls, then comes back' form the counter uses. For direction 'up' (the joint opens up, for example a lateral raise or a
    glute bridge) the limits are given as real angles (`top` is the starting angle, `count_above`, `good_above`) and are mirrored here (180 minus the angle)."""
    if config.get('direction') == 'up':
        return {'flip': True, 'top': 180 - config['top'], 'count_below': 180 - config['count_above'], 'good_below': 180 - config['good_above']}
    return {'flip': False, 'top': config['top'], 'count_below': config['count_below'], 'good_below': config['good_below']}


def make_counter(config):
    return HoldCounter(config) if config.get('mode') == 'hold' else RepCounter(config)


class RepCounter:
    """Feed frames with update(t_ms, landmarks); completed repetitions are collected in .reps."""

    def __init__(self, config):
        self.cfg = config
        self.n = normalised(config)
        self.smoothed = None
        self.phase = 'ready'        # ready -> down (a repetition in progress) -> back to ready
        self.armed = False          # the body has been seen in the starting position
        self.start_ms = 0
        self.min_angle = 999.0
        self.depth_reached = False
        self.deepest = {}
        self.reps = []
        self.last_angle = None
        self.live_issues = []

    def update(self, t_ms, lm):
        cfg, n = self.cfg, self.n
        raw = combine(joint_angles(lm, cfg['joint']), cfg['combine'])
        if raw is None:
            return None
        if n['flip']:
            raw = 180 - raw
        self.smoothed = raw if self.smoothed is None else SMOOTHING * raw + (1 - SMOOTHING) * self.smoothed
        a = self.smoothed
        self.last_angle = 180 - a if n['flip'] else a
        top = n['top']
        if not self.armed:
            if a >= top:
                self.armed = True
            return None
        if self.phase == 'ready':
            if a < top - DESCENT_MARGIN:
                self.phase, self.start_ms, self.min_angle, self.depth_reached, self.deepest = 'down', t_ms, a, False, body_metrics(lm)
            return None
        if a < self.min_angle:
            self.min_angle, self.deepest = a, body_metrics(lm)
        if a < n['count_below']:
            self.depth_reached = True
        self.live_issues = self._issues(self.deepest) if self.depth_reached else []
        if a >= top:
            self.phase = 'ready'
            if not self.depth_reached:
                return None          # went part-way and came back: not counted
            rep = self._finish(t_ms)
            self.live_issues = []
            return rep
        return None

    def _issues(self, metrics):
        cfg, issues = self.cfg, []
        for c in cfg.get('checks', []):
            if _breached(c['op'], metrics.get(c['metric']), c['limit']):
                issues.append(c['id'])
        return issues

    def _finish(self, t_ms):
        cfg = self.cfg
        duration = int(round(t_ms - self.start_ms))
        issues = []
        if duration < cfg['min_rep_ms']:
            issues.append(ISSUE_FAST)
        if self.min_angle > self.n['good_below']:
            issues.append(ISSUE_SHALLOW)
        issues += self._issues(self.deepest)
        extreme = 180 - self.min_angle if self.n['flip'] else self.min_angle
        rep = {'index': len(self.reps) + 1, 'min_angle': round(extreme, 1), 'duration_ms': duration, 'issues': issues}
        self.reps.append(rep)
        return rep


class HoldCounter:
    """For exercises held in a position (plank, wall sit). One 'repetition' is one hold of `hold_ms` milliseconds in the position band
    config['hold'] = {metric, min, max}. Leaving the band early counts nothing. The posture checks are flagged when they were broken for a quarter of the hold."""

    def __init__(self, config):
        self.cfg = config
        self.smoothed = None
        self.holding = False
        self.start_ms = 0
        self.frames = 0
        self.bad = {}
        self.sum = 0.0
        self.reps = []
        self.last_angle = None
        self.live_issues = []
        self.armed = True
        self.hold_ms_now = 0

    def update(self, t_ms, lm):
        h = self.cfg['hold']
        m = body_metrics(lm)
        raw = m.get(h['metric'])
        if raw is None:
            self.holding = False
            self.hold_ms_now = 0
            return None
        self.smoothed = raw if self.smoothed is None else SMOOTHING * raw + (1 - SMOOTHING) * self.smoothed
        a = self.smoothed
        self.last_angle = a
        if not (h['min'] <= a <= h['max']):
            self.holding, self.hold_ms_now, self.live_issues = False, 0, []
            return None
        if not self.holding:
            self.holding, self.start_ms, self.frames, self.bad, self.sum = True, t_ms, 0, {}, 0.0
        self.frames += 1
        self.sum += a
        now_bad = []
        for c in self.cfg.get('checks', []):
            if _breached(c['op'], m.get(c['metric']), c['limit']):
                self.bad[c['id']] = self.bad.get(c['id'], 0) + 1
                now_bad.append(c['id'])
        self.live_issues = now_bad
        self.hold_ms_now = t_ms - self.start_ms
        if self.hold_ms_now >= self.cfg['hold_ms']:
            issues = [i for i, n in self.bad.items() if n >= 0.25 * self.frames]
            rep = {'index': len(self.reps) + 1, 'min_angle': round(self.sum / self.frames, 1), 'duration_ms': int(round(self.hold_ms_now)), 'issues': issues}
            self.reps.append(rep)
            self.start_ms, self.frames, self.bad, self.sum = t_ms, 0, {}, 0.0
            return rep
        return None


def run(config, frames):
    """Process [(t_ms, landmarks), ...] and return the repetition records. Used by tests and for checking the browser engine."""
    rc = make_counter(config)
    for t, lm in frames:
        rc.update(t, lm)
    return rc.reps


def feedback_messages(config, issue_counts, reps):
    """Plain-language feedback from the conditions that were flagged. Every line comes from a fixed rule, nothing is generated."""
    from .catalog import MSG_FAST, MSG_SHALLOW
    texts = {ISSUE_FAST: MSG_FAST, ISSUE_SHALLOW: MSG_SHALLOW}
    texts.update({c['id']: c['message'] for c in config.get('checks', [])})
    out = [texts[k] for k, n in sorted(issue_counts.items(), key=lambda kv: -kv[1]) if k in texts and n > 0]
    if reps and not out:
        out = ['Good work. Every repetition stayed within the reference conditions.']
    return out


FIX_FAST = 'Slow down. Take about two seconds to go down and two to come back up.'
FIX_SHALLOW = 'Move through a fuller range each repetition, as far as is comfortable, until the guide angle is reached.'


def improve(config, issue_counts, records=None):
    """What to work on next time: the most frequent flagged conditions (at most three), each with a fixed how-to-fix sentence. Nothing is generated."""
    from .catalog import MSG_FAST, MSG_SHALLOW
    msgs = {ISSUE_FAST: (MSG_FAST, FIX_FAST), ISSUE_SHALLOW: (MSG_SHALLOW, FIX_SHALLOW)}
    for c in config.get('checks', []):
        msgs[c['id']] = (c['message'], c.get('tip') or c['message'])
    out = []
    for k, n in sorted(issue_counts.items(), key=lambda kv: -kv[1]):
        if k in msgs and n > 0:
            reps = [r['index'] for r in (records or []) if k in r['issues']]
            out.append({'id': k, 'count': n, 'reps': reps, 'message': msgs[k][0], 'tip': msgs[k][1]})
    return out[:3]


def summarise(config, records):
    """Totals for a finished session from its repetition records."""
    n = len(records)
    counts = {}
    for r in records:
        for i in r['issues']:
            counts[i] = counts.get(i, 0) + 1
    angles = [r['min_angle'] for r in records]
    return {
        'clean_reps': sum(1 for r in records if not r['issues']),
        'avg_min_angle': round(float(np.mean(angles)), 1) if n else None,
        'best_min_angle': round(float(max(angles) if config.get('direction') == 'up' else min(angles)), 1) if n else None,
        'avg_rep_seconds': round(float(np.mean([r['duration_ms'] for r in records])) / 1000, 2) if n else None,
        'issue_counts': counts,
        'feedback': feedback_messages(config, counts, n),
    }


# --- synthetic movement, used for demo mode, tests and the shared cross-engine fixture -----------------------------------------------
def synth_landmarks(joint, theta_deg, lean_deg=10.0, imbalance_deg=0.0, line_dev_deg=0.0):
    """33 landmarks for a side-on body whose chosen joint is bent to theta_deg. Not a real person: a kinematic stick figure."""
    lm = np.zeros((33, 3))      # points the figure does not use stay at visibility 0
    th = math.radians(theta_deg)

    if joint == 'knee':
        ankle = np.array([0.5, 0.9])
        knee = np.array([0.5 + 0.2 * math.sin(math.radians(20)), 0.9 - 0.2 * math.cos(math.radians(20))])
        base = math.atan2(*(ankle - knee)[::-1])
        hip = knee + 0.22 * np.array([math.cos(base - th), math.sin(base - th)])
        trunk_dir = math.radians(-90 + lean_deg)
        shoulder = hip + 0.3 * np.array([math.cos(trunk_dir), math.sin(trunk_dir)])
        for h, k, a, s in ((L_HIP, L_KNEE, L_ANKLE, L_SHOULDER), (R_HIP, R_KNEE, R_ANKLE, R_SHOULDER)):
            lm[h, :2], lm[k, :2], lm[a, :2], lm[s, :2] = hip, knee, ankle, shoulder
        if imbalance_deg:   # the right knee bends further than the left, in proportion to how deep the movement is
            progress = max(0.0, min(1.0, (170.0 - theta_deg) / 75.0))
            d2 = base - (th - math.radians(imbalance_deg * progress))
            lm[R_HIP, :2] = knee + 0.22 * np.array([math.cos(d2), math.sin(d2)])
        for e, w, s in ((L_ELBOW, L_WRIST, L_SHOULDER), (R_ELBOW, R_WRIST, R_SHOULDER)):
            lm[e, :2] = lm[s, :2] + np.array([0.12, 0.05])
            lm[w, :2] = lm[s, :2] + np.array([0.24, 0.02])
    elif joint == 'hip':    # legs stay still, the trunk swings about the hip: the angle at the hip is shoulder - hip - knee
        hip, knee, ankle = np.array([0.5, 0.55]), np.array([0.5, 0.74]), np.array([0.5, 0.92])
        d = math.radians(90) - th
        shoulder = hip + 0.3 * np.array([math.cos(d), math.sin(d)])
        for s_, h, k, a in ((L_SHOULDER, L_HIP, L_KNEE, L_ANKLE), (R_SHOULDER, R_HIP, R_KNEE, R_ANKLE)):
            lm[s_, :2], lm[h, :2], lm[k, :2], lm[a, :2] = shoulder, hip, knee, ankle
        for e, w, s_ in ((L_ELBOW, L_WRIST, L_SHOULDER), (R_ELBOW, R_WRIST, R_SHOULDER)):
            lm[e, :2] = lm[s_, :2] + np.array([0.06, 0.12])
            lm[w, :2] = lm[s_, :2] + np.array([0.08, 0.24])
    elif joint == 'shoulder':   # the body stays still, the arm swings at the shoulder: the angle at the shoulder is hip - shoulder - elbow
        shoulder, hip, knee, ankle = np.array([0.5, 0.28]), np.array([0.5, 0.58]), np.array([0.5, 0.76]), np.array([0.5, 0.93])
        d = math.radians(90) - th
        elbow = shoulder + 0.16 * np.array([math.cos(d), math.sin(d)])
        wrist = elbow + 0.15 * np.array([math.cos(d), math.sin(d)])
        for s_, e, w, h, k, a in ((L_SHOULDER, L_ELBOW, L_WRIST, L_HIP, L_KNEE, L_ANKLE), (R_SHOULDER, R_ELBOW, R_WRIST, R_HIP, R_KNEE, R_ANKLE)):
            lm[s_, :2], lm[e, :2], lm[w, :2], lm[h, :2], lm[k, :2], lm[a, :2] = shoulder, elbow, wrist, hip, knee, ankle
    else:  # elbow, push-up: body roughly horizontal, shoulders above wrists
        wrist = np.array([0.3, 0.8])
        elbow = np.array([0.3 + 0.12 * math.sin(math.radians(10)), 0.8 - 0.12 * math.cos(math.radians(10))])
        fore = wrist - elbow
        base = math.atan2(fore[1], fore[0])
        arm_dir = base - th
        shoulder = elbow + 0.14 * np.array([math.cos(arm_dir), math.sin(arm_dir)])
        body_dir = math.atan2(0.75 - shoulder[1], 0.85 - shoulder[0])
        hip = shoulder + 0.3 * np.array([math.cos(body_dir), math.sin(body_dir)])
        dev = math.radians(line_dev_deg)
        ankle = hip + 0.35 * np.array([math.cos(body_dir + dev), math.sin(body_dir + dev)])
        knee = (hip + ankle) / 2
        for s, e, w, h, k, a in ((L_SHOULDER, L_ELBOW, L_WRIST, L_HIP, L_KNEE, L_ANKLE), (R_SHOULDER, R_ELBOW, R_WRIST, R_HIP, R_KNEE, R_ANKLE)):
            lm[s, :2], lm[e, :2], lm[w, :2], lm[h, :2], lm[k, :2], lm[a, :2] = shoulder, elbow, wrist, hip, knee, ankle
    for i in (0, L_SHOULDER, R_SHOULDER, L_ELBOW, R_ELBOW, L_WRIST, R_WRIST, L_HIP, R_HIP, L_KNEE, R_KNEE, L_ANKLE, R_ANKLE):
        lm[i, 2] = 0.99
    return lm


def _hold_landmarks(config, value):
    """A figure whose hold metric equals `value` degrees."""
    metric = config['hold']['metric']
    if metric == 'body_line':
        return synth_landmarks('elbow', 100.0, line_dev_deg=180.0 - value)
    return synth_landmarks(metric, value)


def synth_sequence(config, reps=5, rep_ms=2400, fps=15, depth=None, lean_deg=10.0, imbalance_deg=0.0, line_dev_deg=0.0, rest_ms=800):
    """A smooth repeated movement from the start position to `depth` (the real angle at the far end) and back, as (t_ms, landmarks) frames.
    For held exercises: `reps` holds of the target length, each followed by a short break out of the position."""
    frames, t, dt = [], 0.0, 1000.0 / fps
    if config.get('mode') == 'hold':
        h = config['hold']
        inside = depth if depth is not None else (h['min'] + h['max']) / 2
        for r in range(reps):
            for _ in range(int((config['hold_ms'] * 1.15) / dt) + 2):
                frames.append((int(round(t)), _hold_landmarks(config, inside)))
                t += dt
            for _ in range(int(900 / dt)):
                frames.append((int(round(t)), _hold_landmarks(config, h['min'] - 25)))
                t += dt
        return frames
    n = normalised(config)
    joint, top = config['joint'], n['top'] + 10
    if depth is None:
        depth = config['good_below'] - 8.0 if not n['flip'] else min(178.0, config['good_above'] + 4.0)
    depth_i = 180 - depth if n['flip'] else depth

    def add(theta):
        nonlocal t
        real = 180 - theta if n['flip'] else theta
        frames.append((int(round(t)), synth_landmarks(joint, real, lean_deg, imbalance_deg, line_dev_deg)))
        t += dt

    for _ in range(int(rest_ms / dt) + 1):
        add(top)
    for _ in range(reps):
        k = max(2, int(rep_ms / dt))
        for i in range(k + 1):
            add(top - (top - depth_i) * (0.5 - 0.5 * math.cos(2 * math.pi * i / k)))
        for _ in range(int(rest_ms / 4 / dt)):
            add(top)
    return frames

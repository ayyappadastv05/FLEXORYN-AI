"""Regenerates home_workout_sequences.json: synthetic landmark sequences plus the repetition records the Python engine produces for them.
The browser engine (frontend/src/lib/pose/engine.js) must produce exactly the same records. Run from backend/:  python tests/fixtures/make_home_fixture.py"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from apps.homeworkout import engine  # noqa: E402
from apps.homeworkout.catalog import BY_SLUG  # noqa: E402

USED = [11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28]
CASES = [
    ('squat-good', 'squat', dict(reps=3, depth=98)),
    ('squat-shallow', 'squat', dict(reps=3, depth=112)),
    ('squat-fast-leaning', 'squat', dict(reps=3, depth=98, rep_ms=700, lean_deg=70)),
    ('squat-uneven', 'squat', dict(reps=3, depth=98, imbalance_deg=45)),
    ('push-up-good', 'push-up', dict(reps=3, depth=88)),
    ('push-up-sagging', 'push-up', dict(reps=3, depth=88, line_dev_deg=35)),
    ('lunge-leaning', 'lunge', dict(reps=3, depth=100, lean_deg=40)),
]


def main():
    out = []
    for name, slug, kw in CASES:
        cfg = BY_SLUG[slug]['config']
        frames = []
        for t, lm in engine.synth_sequence(cfg, **kw):
            pts = {str(i): [round(float(v), 4) for v in lm[i]] for i in USED}
            frames.append([t, pts])
        full = []
        for t, pts in frames:           # rebuild from the ROUNDED numbers so both engines read identical input
            arr = [[0.0, 0.0, 0.0]] * 33
            for i, v in pts.items():
                arr[int(i)] = v
            full.append((t, arr))
        out.append({'name': name, 'exercise': slug, 'frames': frames, 'expected': engine.run(cfg, full)})
    path = os.path.join(os.path.dirname(__file__), 'home_workout_sequences.json')
    with open(path, 'w') as f:
        json.dump({'configs': {k: v['config'] for k, v in BY_SLUG.items()}, 'cases': out}, f, separators=(',', ':'))
    print('wrote', path, os.path.getsize(path) // 1024, 'KB', [(c['name'], len(c['expected'])) for c in out])


if __name__ == '__main__':
    main()

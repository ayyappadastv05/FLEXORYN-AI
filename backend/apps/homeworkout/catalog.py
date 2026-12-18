"""The home exercises, their instructions and the reference conditions the camera checks.

Thresholds are rule-based starting points, not medical standards. They are kept here (one place) and sent to the app, so the phone
and the server use exactly the same numbers. Each exercise should be validated with real people before it is relied on.

config keys
  joint          'knee', 'hip', 'elbow' or 'shoulder': the joint angle that drives the repetition
  combine        'mean' (average of the visible sides), 'min' (the more bent side) or 'max' (the more open side)
  direction      'down' (default: the angle falls, then comes back) or 'up' (the joint opens up: for these `top` is the START angle, and
                 `count_above` / `good_above` replace `count_below` / `good_below`)
  top            angle at or above which the body is back in the starting position
  count_below    the angle must go below this for the repetition to count
  good_below     a counted repetition that stays above this angle is flagged "complete the movement within the recommended range"
  min_rep_ms     a repetition faster than this is flagged "maintain a controlled movement"
  checks         posture conditions measured at the deepest point: metric, op (gt | lt), limit (degrees). A metric is lean, balance, body_line,
                 knee, hip, elbow, shoulder, elbow_balance, shoulder_tilt or hip_tilt. While a check is broken its body lines turn red on screen.
  mode / hold    mode 'hold' counts one repetition per hold: hold = {metric, min, max} is the position band, hold_ms the time to hold
  show           the angles drawn as degree numbers on the camera screen
"""
MSG_FAST = 'Maintain a controlled movement.'
MSG_SHALLOW = 'Complete the movement within the recommended range.'
MSG_BALANCE = 'Keep your movement balanced.'
SAFETY = 'Stop if you feel pain or discomfort. This is not medical advice and cannot detect injuries.'

CATALOG = [
    {
        'slug': 'squat', 'name': 'Bodyweight Squat', 'difficulty': 'beginner', 'camera_view': 'side', 'sort_order': 1,
        'muscles': ['Quadriceps', 'Glutes', 'Hamstrings', 'Core'],
        'description': 'The starter exercise for Flexoryn Home. The camera follows your hips, knees and ankles, counts each squat and shows basic posture feedback.',
        'instructions': ['Stand side-on to the phone, feet about shoulder width apart.',
                         'Lower your hips back and down as if sitting on a chair, keeping your chest up.',
                         'Go down until your thighs are close to parallel, then press through your feet to stand tall.',
                         'Breathe steadily and keep each repetition slow and controlled.'],
        'tips': ['Prop the phone at about hip height, 2 to 3 metres away, so your whole body is in view.',
                 'Wear fitted clothes and train in good light so the camera can see your joints.', SAFETY],
        'config': {'joint': 'knee', 'combine': 'mean', 'top': 160, 'count_below': 120, 'good_below': 105, 'min_rep_ms': 1200,
                   'checks': [{'id': 'torso_lean', 'metric': 'lean', 'op': 'gt', 'limit': 55, 'message': 'Adjust your body position. Keep your chest up.'},
                              {'id': 'knee_balance', 'metric': 'balance', 'op': 'gt', 'limit': 30, 'message': MSG_BALANCE}]},
    },
    {
        'slug': 'push-up', 'name': 'Push-up', 'difficulty': 'intermediate', 'camera_view': 'side', 'sort_order': 2,
        'muscles': ['Chest', 'Shoulders', 'Triceps', 'Core'],
        'description': 'The camera follows your shoulders, elbows and wrists, counts each push-up and checks that your body stays in a straight line.',
        'instructions': ['Place the phone on the floor, side-on to you, so your whole body is visible.',
                         'Start in a high plank with hands under your shoulders and your body in one straight line.',
                         'Bend your elbows to lower your chest toward the floor, then push back up until your arms are straight.',
                         'Keep your hips level, not sagging or lifted. Make it easier on your knees if needed.'],
        'tips': ['Put the phone about 2 metres away at floor level, facing your side.', 'Choose a spot where your whole body, from hands to feet, is in view.', SAFETY],
        'config': {'joint': 'elbow', 'combine': 'mean', 'top': 155, 'count_below': 110, 'good_below': 95, 'min_rep_ms': 900,
                   'checks': [{'id': 'body_line', 'metric': 'body_line', 'op': 'lt', 'limit': 155, 'message': 'Adjust your body position. Keep your body in a straight line.'}]},
    },
    {
        'slug': 'lunge', 'name': 'Forward Lunge', 'difficulty': 'beginner', 'camera_view': 'side', 'sort_order': 3,
        'muscles': ['Quadriceps', 'Glutes', 'Hamstrings', 'Calves'],
        'description': 'The camera follows both legs, counts each lunge and checks that your torso stays upright.',
        'instructions': ['Stand side-on to the phone with your feet together.',
                         'Step forward and lower until both knees are bent, keeping your torso upright.',
                         'Push through your front foot to return to standing, then repeat.',
                         'Keep the movement slow and balanced.'],
        'tips': ['Leave enough room to step forward and keep your whole body in view.', 'Hold a wall or chair nearby if you need help balancing.', SAFETY],
        'config': {'joint': 'knee', 'combine': 'min', 'top': 160, 'count_below': 125, 'good_below': 110, 'min_rep_ms': 1400,
                   'checks': [{'id': 'torso_lean', 'metric': 'lean', 'op': 'gt', 'limit': 30, 'message': 'Adjust your body position. Keep your torso upright.'}]},
    },
]

# ---- Curated home library: 12 distinct movements, selected for different training purposes ----------------------------
PARTS = [('legs', 'Legs'), ('glutes', 'Glutes'), ('chest', 'Chest'), ('back', 'Back'), ('shoulders', 'Shoulders'), ('arms', 'Arms'), ('core', 'Core')]

START_HINTS = {
    'standing': 'Stand tall with your whole body in view of the phone.',
    'plank': 'Get into the starting position with your whole body in view.',
    'lying': 'Lie down so the phone sees your whole body from the side.',
    'quadruped': 'Get on your hands and knees, side-on to the phone, whole body in view.',
    'hinge': 'Stand side-on to the phone with your whole body in view.',
}
SET_UP = {
    'side': 'Prop the phone about 2 to 3 metres away at about hip height, so it sees you from the side with your whole body in view.',
    'front': 'Prop the phone about 2 to 3 metres away at about chest height, so it sees you from the front with your whole body in view.',
}
FLOOR_TIP = 'For floor exercises, put the phone on the floor or a low shelf, side-on to you.'
EQUIP = {'none': 'No equipment needed.', 'dumbbell': 'You need light dumbbells (or two water bottles).'}

M_STEADY = 'Adjust your body position. Keep your body steady and your chest up.'
M_UPRIGHT = 'Adjust your body position. Keep your torso upright.'
M_LINE = 'Adjust your body position. Keep your body in a straight line.'
M_ELBOWS = 'Adjust your arm position. Keep your elbows by your sides.'
M_BALANCE = MSG_BALANCE


def C(metric, op, limit, message, tip=None):
    return {'id': f'{metric}_{op}', 'metric': metric, 'op': op, 'limit': limit, 'message': message, 'tip': tip or message}


def X(slug, name, part, view, difficulty, equip, muscles, pose, joint, steps, tune, checks=(), direction='down', how='mean', hold=None):
    """Build one exercise using a joint angle or a timed form hold."""
    cfg = {'joint': joint, 'combine': how, 'direction': direction, 'pose': pose, 'equipment': equip,
           'start_hint': START_HINTS[pose], 'checks': list(checks)}
    if hold:
        cfg.update({'mode': 'hold', 'hold': {'metric': hold, 'min': tune[1], 'max': tune[2]},
                    'hold_ms': tune[0], 'top': 0, 'count_below': 0, 'good_below': 0, 'min_rep_ms': 0})
    elif direction == 'up':
        cfg.update({'top': tune[0], 'count_above': tune[1], 'good_above': tune[2], 'min_rep_ms': tune[3]})
    else:
        cfg.update({'top': tune[0], 'count_below': tune[1], 'good_below': tune[2], 'min_rep_ms': tune[3]})
    shown = [hold or joint] + [c['metric'] for c in checks]
    cfg['show'] = list(dict.fromkeys(shown))[:3]
    what = 'holds you in position and counts each hold' if hold else 'counts each repetition'
    desc = f'The camera follows your {joint if not hold else hold.replace("_", " ")} and {what}.'
    tips = [EQUIP[equip], SET_UP[view]] + ([FLOOR_TIP] if pose in ('lying', 'plank', 'quadruped') else []) + [SAFETY]
    return {'slug': slug, 'name': name, 'body_part': part, 'difficulty': difficulty, 'camera_view': view,
            'muscles': muscles, 'description': desc, 'instructions': steps, 'tips': tips, 'config': cfg}


S, F = 'side', 'front'
B, I = 'beginner', 'intermediate'
_X = [
    # Glutes: hip extension, distinct from the knee-dominant leg exercises.
    X('glute-bridge', 'Glute Bridge', 'glutes', S, B, 'none', ['Glutes', 'Hamstrings'],
      'lying', 'hip',
      ['Lie on your back with knees bent and feet flat, about hip-width apart.',
       'Press through your heels and lift your hips without arching your lower back.',
       'Pause briefly at the top, then lower slowly.'],
      (140, 160, 168, 1200),
      [C('knee', 'gt', 125, 'Bring your feet closer so your knees stay bent.'),
       C('hip_tilt', 'gt', 18, 'Keep both sides of your pelvis level.')],
      direction='up'),

    # Back: horizontal pull with a controlled hip hinge.
    X('bent-over-row', 'Bent-over Row', 'back', S, I, 'dumbbell', ['Upper back', 'Lats', 'Biceps'],
      'hinge', 'elbow',
      ['Stand with a dumbbell in each hand and soften your knees.',
       'Hinge at your hips, keep your back long, and let your arms hang below your shoulders.',
       'Pull your elbows toward your hips, then lower the weights without changing your torso angle.'],
      (150, 100, 85, 1200),
      [C('hip', 'gt', 145, 'Hinge forward from your hips; do not row while standing upright.'),
       C('lean', 'gt', 70, 'Do not fold too far forward; keep a controlled hinge.')],
      how='min'),

    # Back and trunk stability: opposing arm/leg reach from all fours.
    X('bird-dog', 'Bird Dog', 'back', S, B, 'none', ['Core', 'Lower back', 'Glutes'],
      'quadruped', 'hip',
      ['Start on hands and knees with hands below shoulders and knees below hips.',
       'Reach one arm forward while extending the opposite leg behind you.',
       'Keep your back level, return slowly, and switch sides.'],
      (160, 120, 105, 1400),
      [C('body_line', 'lt', 155, 'Keep your back and pelvis steady instead of letting your trunk sag.'),
       C('lean', 'lt', 55, 'Keep your torso close to level with the floor.')],
      how='min'),

    # Shoulders: overhead press and lateral raise have different paths and purposes.
    X('overhead-press', 'Dumbbell Overhead Press', 'shoulders', F, I, 'dumbbell', ['Shoulders', 'Triceps'],
      'standing', 'elbow',
      ['Stand tall with dumbbells at shoulder height and elbows bent.',
       'Brace your stomach and press the weights overhead without leaning back.',
       'Lower the dumbbells to shoulder height with control.'],
      (100, 160, 168, 1200),
      [C('lean', 'gt', 20, 'Keep your ribs down and avoid leaning backwards.')],
      direction='up'),

    X('lateral-raise', 'Lateral Raise', 'shoulders', F, B, 'dumbbell', ['Side deltoids'],
      'standing', 'shoulder',
      ['Stand tall with light dumbbells at your sides and elbows softly bent.',
       'Raise your arms out to the sides until they reach shoulder height.',
       'Lower slowly without swinging your torso.'],
      (30, 80, 88, 1200),
      [C('elbow', 'lt', 140, 'Keep a small bend in your elbows.'),
       C('lean', 'gt', 15, 'Keep your torso still; do not swing the weights.')],
      direction='up'),

    # Arms: elbow flexion and elbow extension.
    X('bicep-curl', 'Bicep Curl', 'arms', F, B, 'dumbbell', ['Biceps'],
      'standing', 'elbow',
      ['Stand tall with dumbbells beside your thighs and palms facing forward.',
       'Curl the weights by bending your elbows; keep your upper arms beside your body.',
       'Lower until your arms are straight without swinging.'],
      (155, 70, 55, 1200),
      [C('shoulder', 'gt', 40, 'Keep your upper arms beside your torso.'),
       C('lean', 'gt', 15, 'Do not use your back to swing the weights.')]),

    X('overhead-tricep-extension', 'Overhead Tricep Extension', 'arms', S, B, 'dumbbell', ['Triceps'],
      'standing', 'elbow',
      ['Stand tall and hold one light dumbbell overhead with both hands.',
       'Bend your elbows to lower the weight behind your head.',
       'Straighten your elbows without flaring them widely or arching your back.'],
      (90, 150, 165, 1400),
      [C('shoulder', 'lt', 140, 'Keep your upper arms pointing upward.'),
       C('lean', 'gt', 20, 'Keep your ribs down; do not lean backwards.')],
      direction='up'),

    # Core: one static brace and one rotating abdominal movement.
    X('plank', 'Plank', 'core', S, B, 'none', ['Abdominals', 'Shoulders', 'Glutes'],
      'plank', 'elbow',
      ['Place your forearms on the floor with elbows below your shoulders.',
       'Step your feet back and keep your head, shoulders, hips, and heels in one line.',
       'Brace your stomach and glutes; breathe without letting your hips sag or rise.'],
      (20000, 150, 180),
      [C('body_line', 'lt', 165, 'Bring your hips back into line with your shoulders and heels.')],
      hold='body_line'),

    X('bicycle-crunch', 'Bicycle Crunch', 'core', S, I, 'none', ['Abdominals', 'Obliques'],
      'lying', 'hip',
      ['Lie on your back with knees raised and hands lightly beside your head.',
       'Bring one knee toward your chest while rotating the opposite shoulder toward it.',
       'Alternate sides slowly; keep your neck relaxed and avoid pulling your head.'],
      (150, 110, 95, 900),
      [C('hip_tilt', 'gt', 22, 'Keep your pelvis controlled while alternating sides.')],
      how='min'),
]

for _i, _x in enumerate(_X):
    _x['sort_order'] = 10 + _i

# The original three movements remain; the nine additions above complete the 12-exercise library.
_PLACE = {
    'squat': ('legs', 'standing', 'knee', ['knee', 'lean']),
    'lunge': ('legs', 'standing', 'knee', ['knee', 'lean']),
    'push-up': ('chest', 'plank', 'elbow', ['elbow', 'body_line']),
}
_PURPOSES = {
    'squat': 'Build lower-body strength with a controlled, two-leg squat. Main focus: quadriceps and glutes.',
    'lunge': 'Train each leg separately with a forward step. Main focus: quadriceps, glutes, and balance.',
    'push-up': 'Develop horizontal pushing strength using your bodyweight. Main focus: chest, triceps, and shoulders.',
    'glute-bridge': 'Train hip extension from the floor. Main focus: glutes and hamstrings.',
    'bent-over-row': 'Build pulling strength while holding a hip hinge. Main focus: upper back, lats, and biceps.',
    'bird-dog': 'Improve trunk stability with an opposite arm-and-leg reach. Main focus: core, lower back, and glutes.',
    'overhead-press': 'Build overhead pushing strength. Main focus: shoulders and triceps.',
    'lateral-raise': 'Train shoulder abduction through a controlled side raise. Main focus: side deltoids.',
    'bicep-curl': 'Train elbow flexion without swinging the body. Main focus: biceps.',
    'overhead-tricep-extension': 'Train elbow extension with the arms overhead. Main focus: triceps.',
    'plank': 'Build static trunk bracing endurance. Main focus: abdominals, shoulders, and glutes.',
    'bicycle-crunch': 'Train controlled trunk rotation with alternating knee drives. Main focus: abdominals and obliques.',
}
for _e in CATALOG:
    part, pose, _joint, show = _PLACE[_e['slug']]
    _e['body_part'] = part
    _e['config'].update({'pose': pose, 'equipment': 'none', 'start_hint': START_HINTS[pose], 'show': show, 'direction': 'down'})
    _e['description'] = _PURPOSES[_e['slug']]

CATALOG += _X
BY_SLUG = {e['slug']: e for e in CATALOG}

for _e in CATALOG:
    for _c in _e['config']['checks']:
        _c.setdefault('tip', _c['message'])

for _e in CATALOG:
    _e['config']['messages'] = {
        'too_fast': MSG_FAST,
        'shallow': MSG_SHALLOW,
        **{c['id']: c['message'] for c in _e['config']['checks']},
    }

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

# ---- compact builder for the body-part library -----------------------------------------------------------------------------------------------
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
EQUIP = {'none': 'No equipment needed.', 'dumbbell': 'You need light dumbbells (or two water bottles).', 'band': 'You need a resistance band.',
         'chair': 'You need a sturdy chair or bench.', 'wall': 'You need a free wall.', 'table': 'You need a sturdy table or counter.', 'towel': 'You need a towel and a door.'}

M_STEADY = 'Adjust your body position. Keep your body steady and your chest up.'
M_UPRIGHT = 'Adjust your body position. Keep your torso upright.'
M_LINE = 'Adjust your body position. Keep your body in a straight line.'
M_ELBOWS = 'Adjust your arm position. Keep your elbows by your sides.'
M_HINGE = 'Adjust your body position. Hinge forward from your hips.'
M_STRAIGHT = 'Adjust your arm position. Keep your arms nearly straight.'
M_KNEES = 'Adjust your leg position. Keep your knees bent.'
M_LEGS = 'Adjust your leg position. Keep your legs fairly straight.'
M_BALANCE = MSG_BALANCE


def C(metric, op, limit, message, tip=None):
    return {'id': f'{metric}_{op}', 'metric': metric, 'op': op, 'limit': limit, 'message': message, 'tip': tip or message}


def X(slug, name, part, view, difficulty, equip, muscles, pose, joint, steps, tune, checks=(), direction='down', how='mean', hold=None, sort=0):
    """One exercise. tune = (top, count, good, min_rep_ms) for a repetition exercise; for a hold: (hold_ms, band_min, band_max)."""
    cfg = {'joint': joint, 'combine': how, 'direction': direction, 'pose': pose, 'equipment': equip, 'start_hint': START_HINTS[pose], 'checks': list(checks)}
    if hold:
        cfg.update({'mode': 'hold', 'hold': {'metric': hold, 'min': tune[1], 'max': tune[2]}, 'hold_ms': tune[0], 'top': 0, 'count_below': 0, 'good_below': 0, 'min_rep_ms': 0})
    elif direction == 'up':
        cfg.update({'top': tune[0], 'count_above': tune[1], 'good_above': tune[2], 'min_rep_ms': tune[3]})
    else:
        cfg.update({'top': tune[0], 'count_below': tune[1], 'good_below': tune[2], 'min_rep_ms': tune[3]})
    shown = [hold or joint] + [c['metric'] for c in checks]
    cfg['show'] = list(dict.fromkeys(shown))[:3]
    what = ('holds you in position and counts each hold' if hold else 'counts each repetition')
    desc = f'The camera follows your {joint if not hold else hold.replace("_", " ")} and {what}. Each tracked angle is shown as a number; its lines turn red when the form is outside the reference range.'
    tips = [EQUIP[equip], SET_UP[view]] + ([FLOOR_TIP] if pose in ('lying', 'plank', 'quadruped') else []) + [SAFETY]
    return {'slug': slug, 'name': name, 'body_part': part, 'difficulty': difficulty, 'camera_view': view, 'sort_order': sort, 'muscles': muscles,
            'description': desc, 'instructions': steps, 'tips': tips, 'config': cfg}


S, F = 'side', 'front'
B, I = 'beginner', 'intermediate'
_X = [
    # ---------------- legs ----------------
    X('reverse-lunge', 'Reverse Lunge', 'legs', S, B, 'none', ['Quadriceps', 'Glutes', 'Hamstrings'], 'standing', 'knee',
      ['Stand side-on to the phone with your feet together.', 'Step one foot back and lower until both knees are bent, torso upright.', 'Push through your front foot to stand, then switch legs.'],
      (160, 125, 110, 1400), [C('lean', 'gt', 30, M_UPRIGHT)], how='min'),
    X('side-lunge', 'Side Lunge', 'legs', F, B, 'none', ['Inner thighs', 'Quadriceps', 'Glutes'], 'standing', 'knee',
      ['Stand facing the phone with your feet together.', 'Step wide to one side, bend that knee and push your hips back; keep the other leg straight.', 'Push off the bent leg to return, then switch sides.'],
      (160, 130, 115, 1400), [C('lean', 'gt', 30, M_UPRIGHT)], how='min'),
    X('split-squat', 'Split Squat', 'legs', S, B, 'none', ['Quadriceps', 'Glutes'], 'standing', 'knee',
      ['Stand side-on to the phone in a long stride, front foot flat.', 'Lower straight down until both knees are bent, torso upright.', 'Press back up without moving your feet. Do all reps, then switch legs.'],
      (165, 125, 105, 1400), [C('lean', 'gt', 25, M_UPRIGHT)], how='min'),
    X('sumo-squat', 'Sumo Squat', 'legs', F, B, 'none', ['Inner thighs', 'Glutes', 'Quadriceps'], 'standing', 'knee',
      ['Stand facing the phone with feet wider than your shoulders, toes turned out.', 'Bend your knees over your toes and lower your hips.', 'Press through your feet to stand tall.'],
      (160, 120, 105, 1200), [C('balance', 'gt', 25, M_BALANCE)]),
    X('wall-sit', 'Wall Sit', 'legs', S, B, 'wall', ['Quadriceps', 'Glutes'], 'standing', 'knee',
      ['Lean your back on a wall, side-on to the phone, feet a step in front of you.', 'Slide down until your thighs are level with the floor.', 'Hold the position, breathing steadily.'],
      (15000, 70, 115), [C('knee', 'gt', 105, 'Slide lower until your thighs are close to level.'), C('lean', 'gt', 25, 'Keep your back flat against the wall.')], hold='knee'),
    X('step-up', 'Step-up', 'legs', S, B, 'chair', ['Quadriceps', 'Glutes'], 'standing', 'knee',
      ['Stand side-on to the phone facing a sturdy step or chair.', 'Place one foot on it and press up until you stand tall on that leg.', 'Step back down with control. Switch legs after your reps.'],
      (160, 110, 95, 1400), [C('lean', 'gt', 30, M_UPRIGHT)], how='min'),
    X('jump-squat', 'Jump Squat', 'legs', S, I, 'none', ['Quadriceps', 'Glutes', 'Calves'], 'standing', 'knee',
      ['Stand side-on to the phone, feet shoulder width apart.', 'Squat down, then jump up and reach tall.', 'Land softly with your knees bent and go straight into the next one.'],
      (165, 125, 110, 800), [C('lean', 'gt', 50, M_STEADY)]),
    X('bulgarian-split-squat', 'Bulgarian Split Squat', 'legs', S, I, 'chair', ['Quadriceps', 'Glutes'], 'standing', 'knee',
      ['Stand side-on to the phone in front of a chair; rest the top of one foot on it behind you.', 'Lower straight down on the front leg until the thigh is near level.', 'Press up through the front heel. Switch legs.'],
      (160, 120, 100, 1600), [C('lean', 'gt', 30, M_UPRIGHT)], how='min'),
    X('chair-squat', 'Chair Squat', 'legs', S, B, 'chair', ['Quadriceps', 'Glutes'], 'standing', 'knee',
      ['Stand side-on to the phone in front of a chair, feet shoulder width apart.', 'Sit back until you lightly touch the chair, chest up.', 'Stand up by pressing through your feet.'],
      (160, 115, 100, 1500), [C('lean', 'gt', 55, 'Adjust your body position. Keep your chest up.')]),
    # ---------------- glutes ----------------
    X('glute-bridge', 'Glute Bridge', 'glutes', S, B, 'none', ['Glutes', 'Hamstrings', 'Core'], 'lying', 'hip',
      ['Lie on your back side-on to the phone, knees bent, feet flat on the floor.', 'Press through your heels and lift your hips until your body is in a line from shoulders to knees.', 'Lower slowly and repeat.'],
      (140, 160, 168, 1200), [C('knee', 'gt', 125, 'Keep your knees bent and your feet close to your hips.')], direction='up'),
    X('single-leg-bridge', 'Single-leg Glute Bridge', 'glutes', S, I, 'none', ['Glutes', 'Hamstrings', 'Core'], 'lying', 'hip',
      ['Lie on your back side-on to the phone, one foot flat, the other leg lifted.', 'Press through the flat heel and lift your hips.', 'Lower with control. Switch legs after your reps.'],
      (135, 155, 163, 1400), [], direction='up', how='min'),
    X('hip-thrust', 'Hip Thrust', 'glutes', S, I, 'chair', ['Glutes', 'Hamstrings'], 'lying', 'hip',
      ['Sit on the floor side-on to the phone with your upper back against a sturdy bench or sofa.', 'Drive through your heels and lift your hips until your body is level.', 'Lower slowly and repeat.'],
      (120, 160, 168, 1400), [C('knee', 'gt', 125, 'Keep your knees bent and your feet under your knees.')], direction='up'),
    X('donkey-kick', 'Donkey Kick', 'glutes', S, B, 'none', ['Glutes', 'Hamstrings'], 'quadruped', 'hip',
      ['Get on your hands and knees side-on to the phone.', 'Keeping the knee bent, lift one leg back and up until the thigh is in line with your back.', 'Lower with control. Switch legs after your reps.'],
      (110, 145, 155, 1200), [C('knee', 'gt', 130, 'Keep your knee bent as you lift.')], direction='up', how='max'),
    X('standing-kickback', 'Standing Glute Kickback', 'glutes', S, B, 'wall', ['Glutes', 'Hamstrings'], 'standing', 'hip',
      ['Stand side-on to the phone and hold a wall for balance.', 'Squeeze and swing one straight leg back without leaning forward.', 'Return and repeat. Switch legs after your reps.'],
      (172, 160, 152, 1000), [C('lean', 'gt', 20, M_UPRIGHT)], how='min'),
    X('good-morning', 'Good Morning', 'glutes', S, I, 'none', ['Hamstrings', 'Glutes', 'Lower back'], 'hinge', 'hip',
      ['Stand side-on to the phone, hands on your head or crossed on your chest, knees soft.', 'Push your hips back and lean forward with a flat back.', 'Squeeze your glutes to stand tall again.'],
      (165, 125, 110, 1500), [C('knee', 'lt', 140, 'Keep your knees only slightly bent.')]),
    X('romanian-deadlift', 'Romanian Deadlift', 'glutes', S, I, 'dumbbell', ['Hamstrings', 'Glutes', 'Lower back'], 'hinge', 'hip',
      ['Stand side-on to the phone holding dumbbells in front of your thighs.', 'Push your hips back, sliding the weights down your legs with a flat back.', 'Drive your hips forward to stand tall.'],
      (165, 125, 105, 1600), [C('knee', 'lt', 140, 'Keep your knees only slightly bent.')]),
    X('curtsy-lunge', 'Curtsy Lunge', 'glutes', F, I, 'none', ['Glutes', 'Quadriceps', 'Inner thighs'], 'standing', 'knee',
      ['Stand facing the phone with your feet hip width apart.', 'Step one leg back and across behind the other, bending both knees.', 'Push through the front foot to return. Switch legs.'],
      (160, 125, 110, 1400), [C('lean', 'gt', 30, M_UPRIGHT)], how='min'),
    X('bridge-hold', 'Glute Bridge Hold', 'glutes', S, B, 'none', ['Glutes', 'Core'], 'lying', 'hip',
      ['Lie on your back side-on to the phone, knees bent, feet flat.', 'Lift your hips until your body is in a line from shoulders to knees.', 'Hold, squeezing your glutes, and breathe.'],
      (10000, 150, 180), [C('hip', 'lt', 160, 'Lift your hips a little higher.')], hold='hip'),
    X('deep-squat', 'Deep Squat', 'glutes', S, I, 'none', ['Glutes', 'Quadriceps', 'Hamstrings'], 'standing', 'knee',
      ['Stand side-on to the phone, feet a little wider than your shoulders.', 'Sit down and back as low as is comfortable, heels flat.', 'Press up through your feet.'],
      (160, 105, 90, 1600), [C('lean', 'gt', 60, 'Adjust your body position. Keep your chest up.')]),
    # ---------------- chest ----------------
    X('knee-push-up', 'Knee Push-up', 'chest', S, B, 'none', ['Chest', 'Triceps', 'Shoulders'], 'plank', 'elbow',
      ['Put the phone on the floor, side-on. Start on your hands and knees with your body in a line from head to knees.', 'Bend your elbows to lower your chest.', 'Push back up until your arms are straight.'],
      (155, 110, 95, 900), [C('body_line', 'lt', 150, M_LINE)]),
    X('incline-push-up', 'Incline Push-up', 'chest', S, B, 'table', ['Chest', 'Triceps', 'Shoulders'], 'plank', 'elbow',
      ['Place your hands on a sturdy table or bench, side-on to the phone, body in one line.', 'Bend your elbows to lower your chest toward the edge.', 'Push back up until your arms are straight.'],
      (155, 110, 100, 900), [C('body_line', 'lt', 155, M_LINE)]),
    X('decline-push-up', 'Decline Push-up', 'chest', S, I, 'chair', ['Upper chest', 'Shoulders', 'Triceps'], 'plank', 'elbow',
      ['Put your feet on a chair, hands on the floor, side-on to the phone, body in one line.', 'Bend your elbows to lower your chest.', 'Push back up until your arms are straight.'],
      (155, 105, 90, 900), [C('body_line', 'lt', 155, M_LINE)]),
    X('wide-push-up', 'Wide Push-up', 'chest', S, I, 'none', ['Chest', 'Shoulders'], 'plank', 'elbow',
      ['Put the phone on the floor, side-on. Place your hands wider than your shoulders in a high plank.', 'Lower your chest between your hands.', 'Push back up until your arms are straight.'],
      (155, 110, 95, 900), [C('body_line', 'lt', 155, M_LINE)]),
    X('diamond-push-up', 'Diamond Push-up', 'chest', S, I, 'none', ['Triceps', 'Inner chest'], 'plank', 'elbow',
      ['Put the phone on the floor, side-on. Make a diamond with your thumbs and fingers under your chest.', 'Lower your chest to your hands.', 'Push back up until your arms are straight.'],
      (155, 105, 90, 1000), [C('body_line', 'lt', 155, M_LINE)]),
    X('floor-press', 'Dumbbell Floor Press', 'chest', S, B, 'dumbbell', ['Chest', 'Triceps', 'Shoulders'], 'lying', 'elbow',
      ['Lie on your back side-on to the phone, dumbbells above your chest.', 'Lower until your upper arms touch the floor.', 'Press the weights back up until your arms are straight.'],
      (160, 100, 90, 1400), [C('elbow_balance', 'gt', 25, 'Keep both arms moving together.')]),
    X('slow-push-up', 'Slow Push-up', 'chest', S, I, 'none', ['Chest', 'Triceps', 'Core'], 'plank', 'elbow',
      ['Put the phone on the floor, side-on, and start in a high plank.', 'Take about three seconds to lower your chest.', 'Push back up in about two seconds.'],
      (155, 110, 95, 3000), [C('body_line', 'lt', 155, M_LINE)]),
    X('wall-push-up', 'Wall Push-up', 'chest', S, B, 'wall', ['Chest', 'Shoulders', 'Triceps'], 'plank', 'elbow',
      ['Stand side-on to the phone an arm and a half from a wall, hands on it at shoulder height.', 'Bend your elbows to bring your chest toward the wall.', 'Push back until your arms are straight.'],
      (155, 115, 100, 900), [C('body_line', 'lt', 160, M_LINE)]),
    X('staggered-push-up', 'Staggered-hand Push-up', 'chest', S, I, 'none', ['Chest', 'Shoulders', 'Core'], 'plank', 'elbow',
      ['Put the phone on the floor, side-on. Place one hand a little ahead of the other in a high plank.', 'Lower your chest, keeping your body in a line.', 'Push back up. Swap hand positions each set.'],
      (155, 110, 95, 1000), [C('body_line', 'lt', 155, M_LINE)]),
    # ---------------- back ----------------
    X('bent-over-row', 'Bent-over Row', 'back', S, I, 'dumbbell', ['Upper back', 'Biceps', 'Rear shoulders'], 'hinge', 'elbow',
      ['Stand side-on to the phone, hinge forward from your hips with dumbbells hanging.', 'Pull your elbows back toward your hips.', 'Lower with control, keeping your torso still.'],
      (150, 100, 85, 1200), [C('hip', 'gt', 145, 'Hinge forward from your hips and keep your back flat.')], how='min'),
    X('single-arm-row', 'Single-arm Row', 'back', S, B, 'dumbbell', ['Lats', 'Upper back', 'Biceps'], 'hinge', 'elbow',
      ['Stand side-on to the phone, hinge forward with one hand on a chair and a dumbbell in the other.', 'Pull the dumbbell toward your hip.', 'Lower with control. Switch arms after your reps.'],
      (150, 100, 85, 1200), [C('hip', 'gt', 145, 'Hinge forward from your hips and keep your back flat.')], how='min'),
    X('inverted-row', 'Table Inverted Row', 'back', S, I, 'table', ['Upper back', 'Lats', 'Biceps'], 'lying', 'elbow',
      ['Lie under a sturdy table side-on to the phone and hold its edge with both hands.', 'Keep your body straight and pull your chest to the table.', 'Lower with control.'],
      (155, 95, 80, 1400), [C('body_line', 'lt', 150, M_LINE)]),
    X('band-seated-row', 'Band Seated Row', 'back', S, B, 'band', ['Upper back', 'Lats', 'Biceps'], 'standing', 'elbow',
      ['Sit side-on to the phone with legs out and the band around your feet.', 'Sit tall and pull the band to your waist, elbows back.', 'Return slowly with your arms straight.'],
      (160, 90, 80, 1200), [C('lean', 'gt', 25, M_UPRIGHT)]),
    X('face-pull', 'Band Face Pull', 'back', S, B, 'band', ['Rear shoulders', 'Upper back'], 'standing', 'elbow',
      ['Stand side-on to the phone with a band fixed at chest height.', 'Pull the band toward your face, elbows high and wide.', 'Return slowly.'],
      (160, 80, 65, 1200), [C('lean', 'gt', 20, M_STEADY)]),
    X('straight-arm-pulldown', 'Straight-arm Pulldown', 'back', S, B, 'band', ['Lats', 'Core'], 'standing', 'shoulder',
      ['Stand side-on to the phone with a band fixed high and your arms reaching up and forward.', 'Keeping arms straight, pull the band down to your thighs.', 'Return slowly.'],
      (160, 70, 50, 1200), [C('elbow', 'lt', 140, M_STRAIGHT)]),
    X('band-lat-pulldown', 'Band Lat Pulldown', 'back', F, B, 'band', ['Lats', 'Biceps'], 'standing', 'elbow',
      ['Stand facing the phone with a band fixed overhead, hands wide.', 'Pull the band down to your chest, elbows down and back.', 'Return slowly.'],
      (160, 90, 75, 1300), [C('elbow_balance', 'gt', 25, 'Keep both arms moving together.')]),
    X('superman', 'Superman', 'back', S, B, 'none', ['Lower back', 'Glutes', 'Upper back'], 'lying', 'hip',
      ['Lie face down side-on to the phone with your arms stretched forward.', 'Lift your chest, arms and legs a little off the floor.', 'Hold for a second, then lower with control.'],
      (172, 162, 154, 1000), [], how='min'),
    X('bird-dog', 'Bird Dog', 'back', S, B, 'none', ['Lower back', 'Glutes', 'Core'], 'quadruped', 'hip',
      ['Get on your hands and knees side-on to the phone.', 'Reach one arm forward and the opposite leg back until they are level with your back.', 'Return and switch sides.'],
      (100, 160, 170, 1600), [], direction='up', how='max'),
    X('dumbbell-deadlift', 'Dumbbell Deadlift', 'back', S, I, 'dumbbell', ['Lower back', 'Glutes', 'Hamstrings'], 'hinge', 'hip',
      ['Stand side-on to the phone with dumbbells in front of your thighs, feet hip width.', 'Hinge at the hips and bend your knees to lower the weights along your legs.', 'Drive up through your feet and stand tall.'],
      (165, 120, 105, 1600), []),
    # ---------------- shoulders ----------------
    X('overhead-press', 'Dumbbell Overhead Press', 'shoulders', F, I, 'dumbbell', ['Shoulders', 'Triceps'], 'standing', 'elbow',
      ['Stand facing the phone with dumbbells at shoulder height, elbows bent.', 'Press the weights straight up until your arms are straight.', 'Lower to shoulder height with control.'],
      (100, 160, 168, 1200), [C('lean', 'gt', 20, 'Keep your ribs down. Do not lean back.')], direction='up'),
    X('lateral-raise', 'Lateral Raise', 'shoulders', F, B, 'dumbbell', ['Side shoulders'], 'standing', 'shoulder',
      ['Stand facing the phone with light dumbbells at your sides.', 'Raise your arms out to the sides up to shoulder height, elbows slightly bent.', 'Lower slowly.'],
      (30, 80, 88, 1200), [C('elbow', 'lt', 140, M_STRAIGHT), C('lean', 'gt', 15, 'Do not swing your body. Keep your chest up.')], direction='up'),
    X('front-raise', 'Front Raise', 'shoulders', S, B, 'dumbbell', ['Front shoulders'], 'standing', 'shoulder',
      ['Stand side-on to the phone with light dumbbells in front of your thighs.', 'Raise your arms in front of you to shoulder height.', 'Lower slowly.'],
      (30, 80, 88, 1200), [C('elbow', 'lt', 140, M_STRAIGHT), C('lean', 'gt', 15, 'Do not swing your body. Keep your chest up.')], direction='up'),
    X('arnold-press', 'Arnold Press', 'shoulders', F, I, 'dumbbell', ['Shoulders', 'Triceps'], 'standing', 'elbow',
      ['Stand facing the phone with dumbbells in front of your chest, palms toward you.', 'Press up while turning your palms to face forward.', 'Reverse the movement as you lower.'],
      (85, 160, 168, 1500), [C('lean', 'gt', 20, 'Keep your ribs down. Do not lean back.')], direction='up'),
    X('upright-row', 'Upright Row', 'shoulders', F, I, 'dumbbell', ['Side shoulders', 'Upper traps'], 'standing', 'elbow',
      ['Stand facing the phone with dumbbells in front of your thighs.', 'Pull the weights up along your body, elbows leading, to chest height.', 'Lower slowly.'],
      (150, 85, 70, 1300), [C('lean', 'gt', 15, M_STEADY)]),
    X('pike-push-up', 'Pike Push-up', 'shoulders', S, I, 'none', ['Shoulders', 'Triceps'], 'plank', 'elbow',
      ['Put the phone on the floor, side-on. Start with hips high in an upside-down V.', 'Bend your elbows to lower the top of your head toward the floor.', 'Push back up.'],
      (155, 100, 90, 1200), [C('hip', 'gt', 120, 'Keep your hips high in an upside-down V.')]),
    X('shoulder-tap', 'Plank Shoulder Tap', 'shoulders', S, I, 'none', ['Shoulders', 'Core'], 'plank', 'elbow',
      ['Put the phone on the floor, side-on. Start in a high plank.', 'Lift one hand and tap the opposite shoulder, keeping hips still.', 'Put it back and tap with the other hand.'],
      (150, 90, 70, 800), [C('body_line', 'lt', 150, 'Keep your hips level and your body in a line.')], how='min'),
    X('arm-raise-overhead', 'Overhead Arm Raise', 'shoulders', F, B, 'none', ['Shoulders', 'Upper back'], 'standing', 'shoulder',
      ['Stand facing the phone with your arms by your sides.', 'Sweep both arms out and up until they reach overhead.', 'Lower slowly. Keep your ribs down.'],
      (40, 140, 160, 1500), [C('lean', 'gt', 15, M_STEADY)], direction='up'),
    X('wall-slide', 'Wall Slide', 'shoulders', S, B, 'wall', ['Rear shoulders', 'Upper back'], 'standing', 'elbow',
      ['Stand with your back, head and arms against a wall, elbows bent like a goalpost.', 'Slide your arms up the wall until they are straight overhead.', 'Slide back down without losing contact.'],
      (100, 155, 165, 1500), [C('lean', 'gt', 15, 'Keep your lower back close to the wall.')], direction='up'),
    X('pike-hold', 'Pike Hold', 'shoulders', S, I, 'none', ['Shoulders', 'Core', 'Hamstrings'], 'plank', 'hip',
      ['Put the phone on the floor, side-on. Start on hands and feet with hips lifted high.', 'Keep your arms and legs nearly straight in an upside-down V.', 'Hold and breathe.'],
      (10000, 60, 115), [C('hip', 'gt', 110, 'Lift your hips higher.')], hold='hip'),
    # ---------------- arms ----------------
    X('bicep-curl', 'Bicep Curl', 'arms', F, B, 'dumbbell', ['Biceps'], 'standing', 'elbow',
      ['Stand facing the phone with dumbbells at your sides, palms forward.', 'Curl the weights up by bending your elbows; keep your upper arms still.', 'Lower slowly until your arms are straight.'],
      (155, 70, 55, 1200), [C('shoulder', 'gt', 40, M_ELBOWS), C('lean', 'gt', 15, 'Do not swing your body.')]),
    X('hammer-curl', 'Hammer Curl', 'arms', F, B, 'dumbbell', ['Biceps', 'Forearms'], 'standing', 'elbow',
      ['Stand facing the phone with dumbbells at your sides, palms facing in.', 'Curl up, keeping your palms facing in.', 'Lower slowly.'],
      (155, 70, 55, 1200), [C('shoulder', 'gt', 40, M_ELBOWS), C('lean', 'gt', 15, 'Do not swing your body.')]),
    X('concentration-curl', 'Concentration Curl', 'arms', S, B, 'dumbbell', ['Biceps'], 'standing', 'elbow',
      ['Sit side-on to the phone, elbow braced on your inner thigh, dumbbell hanging.', 'Curl the weight up to your shoulder.', 'Lower slowly. Switch arms after your reps.'],
      (155, 70, 55, 1400), [C('lean', 'gt', 35, 'Adjust your body position. Keep your chest up.')], how='min'),
    X('reverse-curl', 'Reverse Curl', 'arms', F, B, 'dumbbell', ['Forearms', 'Biceps'], 'standing', 'elbow',
      ['Stand facing the phone with dumbbells held palms down.', 'Curl up, keeping your wrists straight.', 'Lower slowly.'],
      (155, 75, 60, 1200), [C('shoulder', 'gt', 40, M_ELBOWS)]),
    X('zottman-curl', 'Zottman Curl', 'arms', F, I, 'dumbbell', ['Biceps', 'Forearms'], 'standing', 'elbow',
      ['Stand facing the phone with dumbbells at your sides, palms forward.', 'Curl up, then turn your palms down at the top.', 'Lower slowly with palms down, then turn them forward again.'],
      (155, 70, 55, 1400), [C('shoulder', 'gt', 40, M_ELBOWS), C('lean', 'gt', 15, 'Do not swing your body.')]),
    X('tricep-dip', 'Chair Tricep Dip', 'arms', S, I, 'chair', ['Triceps', 'Shoulders'], 'standing', 'elbow',
      ['Sit on the edge of a sturdy chair side-on to the phone, hands beside your hips, then slide your hips forward.', 'Bend your elbows to lower your hips toward the floor.', 'Press back up until your arms are straight.'],
      (155, 100, 85, 1400), [C('lean', 'gt', 35, 'Keep your back close to the chair.')]),
    X('overhead-tricep-extension', 'Overhead Tricep Extension', 'arms', S, B, 'dumbbell', ['Triceps'], 'standing', 'elbow',
      ['Stand side-on to the phone holding one dumbbell with both hands behind your head.', 'Straighten your arms overhead, keeping your elbows pointing up.', 'Lower slowly behind your head.'],
      (90, 150, 165, 1400), [C('shoulder', 'lt', 140, 'Keep your elbows pointing up.'), C('lean', 'gt', 20, 'Keep your ribs down. Do not lean back.')], direction='up'),
    X('tricep-kickback', 'Tricep Kickback', 'arms', S, B, 'dumbbell', ['Triceps'], 'hinge', 'elbow',
      ['Stand side-on to the phone, hinge forward with a dumbbell, upper arm held back along your side.', 'Straighten your elbow to push the weight back.', 'Bend slowly to return. Switch arms.'],
      (100, 150, 165, 1200), [C('hip', 'gt', 150, M_HINGE)], direction='up', how='max'),
    X('close-grip-push-up', 'Close-grip Push-up', 'arms', S, I, 'none', ['Triceps', 'Chest'], 'plank', 'elbow',
      ['Put the phone on the floor, side-on. Place your hands under your shoulders in a high plank.', 'Lower your chest with your elbows close to your ribs.', 'Push back up until your arms are straight.'],
      (155, 105, 90, 1000), [C('body_line', 'lt', 155, M_LINE)]),
    X('band-pushdown', 'Band Tricep Pushdown', 'arms', S, B, 'band', ['Triceps'], 'standing', 'elbow',
      ['Stand side-on to the phone with a band fixed overhead, elbows bent by your sides.', 'Push the band down until your arms are straight.', 'Return slowly without moving your elbows.'],
      (95, 155, 165, 1200), [C('shoulder', 'gt', 40, M_ELBOWS), C('lean', 'gt', 15, M_STEADY)], direction='up'),
    # ---------------- core ----------------
    X('crunch', 'Crunch', 'core', S, B, 'none', ['Abs'], 'lying', 'hip',
      ['Lie on your back side-on to the phone, knees bent, hands by your head.', 'Curl your shoulders up off the floor by tightening your abs.', 'Lower slowly.'],
      (135, 115, 105, 1000), []),
    X('sit-up', 'Sit-up', 'core', S, I, 'none', ['Abs', 'Hip flexors'], 'lying', 'hip',
      ['Lie on your back side-on to the phone, knees bent, arms crossed on your chest.', 'Curl all the way up until your chest nears your knees.', 'Lower slowly.'],
      (135, 90, 75, 1500), []),
    X('leg-raise', 'Lying Leg Raise', 'core', S, I, 'none', ['Lower abs', 'Hip flexors'], 'lying', 'hip',
      ['Lie on your back side-on to the phone, legs straight, hands under your hips.', 'Lift your legs together until they point to the ceiling.', 'Lower slowly without touching the floor.'],
      (165, 120, 100, 1500), [C('knee', 'lt', 150, M_LEGS)]),
    X('plank', 'Plank', 'core', S, B, 'none', ['Abs', 'Shoulders', 'Glutes'], 'plank', 'elbow',
      ['Put the phone on the floor, side-on. Rest on your forearms or hands with your body in a straight line.', 'Squeeze your abs and glutes; do not let your hips sag or rise.', 'Hold and breathe steadily.'],
      (20000, 150, 180), [C('body_line', 'lt', 165, 'Adjust your body position. Lift your hips into a straight line.')], hold='body_line'),
    X('side-plank', 'Side Plank', 'core', F, I, 'none', ['Obliques', 'Shoulders'], 'plank', 'elbow',
      ['Put the phone in front of you. Lie on your side, propped on one forearm, legs stacked.', 'Lift your hips until your body is in a straight line.', 'Hold and breathe. Switch sides.'],
      (15000, 150, 180), [C('body_line', 'lt', 165, 'Adjust your body position. Lift your hips into a straight line.')], hold='body_line'),
    X('mountain-climber', 'Mountain Climber', 'core', S, I, 'none', ['Abs', 'Shoulders', 'Hip flexors'], 'plank', 'knee',
      ['Put the phone on the floor, side-on. Start in a high plank.', 'Drive one knee toward your chest, then switch legs quickly.', 'Keep your hips low and your core tight.'],
      (155, 100, 85, 500), [C('body_line', 'lt', 150, 'Keep your hips low and level.')], how='min'),
    X('bicycle-crunch', 'Bicycle Crunch', 'core', S, I, 'none', ['Abs', 'Obliques'], 'lying', 'hip',
      ['Lie on your back side-on to the phone, hands by your head.', 'Bring one knee in while turning your opposite elbow toward it.', 'Switch sides in a smooth pedalling motion.'],
      (150, 110, 95, 700), [], how='min'),
    X('dead-bug', 'Dead Bug', 'core', S, B, 'none', ['Abs', 'Hip flexors'], 'lying', 'hip',
      ['Lie on your back side-on to the phone, knees over hips and arms up.', 'Lower the opposite arm and leg toward the floor while your lower back stays down.', 'Return and switch sides.'],
      (100, 150, 165, 1500), [], direction='up', how='max'),
    X('v-up', 'V-up', 'core', S, I, 'none', ['Abs', 'Hip flexors'], 'lying', 'hip',
      ['Lie on your back side-on to the phone, arms and legs stretched out.', 'Lift your arms and legs together to form a V.', 'Lower slowly.'],
      (160, 100, 80, 1500), []),
    X('standing-knee-raise', 'Standing Knee Raise', 'core', S, B, 'none', ['Abs', 'Hip flexors'], 'standing', 'knee',
      ['Stand side-on to the phone with your hands on your hips.', 'Lift one knee toward your chest while staying tall.', 'Lower and switch legs.'],
      (165, 100, 85, 900), [C('lean', 'gt', 20, M_UPRIGHT)], how='min'),
]
for _i, _x in enumerate(_X):
    _x['sort_order'] = 10 + _i

# ---- the three original exercises join their body parts, with the same rules as before ----
_PLACE = {'squat': ('legs', 'standing', 'knee', ['knee', 'lean']), 'lunge': ('legs', 'standing', 'knee', ['knee', 'lean']), 'push-up': ('chest', 'plank', 'elbow', ['elbow', 'body_line'])}
for _e in CATALOG:
    part, pose, _j, show = _PLACE[_e['slug']]
    _e['body_part'] = part
    _e['config'].update({'pose': pose, 'equipment': 'none', 'start_hint': START_HINTS[pose], 'show': show, 'direction': 'down'})
CATALOG += _X
BY_SLUG = {e['slug']: e for e in CATALOG}

for _e in CATALOG:
    for _c in _e['config']['checks']:
        _c.setdefault('tip', _c['message'])

for _e in CATALOG:   # the text for every flag, sent with the config so the phone shows exactly what the server stores
    _e['config']['messages'] = {'too_fast': MSG_FAST, 'shallow': MSG_SHALLOW, **{c['id']: c['message'] for c in _e['config']['checks']}}

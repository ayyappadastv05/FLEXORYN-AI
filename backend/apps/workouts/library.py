"""Starter exercise library and curated alternatives. Loaded with `manage.py load_exercise_library` (idempotent).
Instructions are short general technique cues; trainers can edit them and add their own demonstration links."""

B, I, A = 'beginner', 'intermediate', 'advanced'
GB, GM, GS, GG, GE = 'weight_loss', 'muscle_building', 'strength', 'general_fitness', 'endurance'

# name, muscle, equipment_type, difficulty, goals, stress tags (joints loaded), compound, cue
EXERCISES = [
    ('Barbell Bench Press', 'chest', 'bench_press', I, [GM, GS], ['shoulder', 'wrist'], True, 'Shoulder blades back and down, feet planted, lower the bar to mid chest and press up.'),
    ('Dumbbell Bench Press', 'chest', 'dumbbells', B, [GM, GG], ['shoulder'], True, 'Lie on a flat bench, press the dumbbells over the chest, lower under control.'),
    ('Incline Dumbbell Press', 'chest', 'incline_bench', I, [GM], ['shoulder'], True, 'Bench at a low incline, press up and slightly in, keep elbows about 45 degrees from the body.'),
    ('Machine Chest Press', 'chest', 'chest_press', B, [GM, GG, GB], [], True, 'Adjust the seat so handles line up with mid chest, press forward without locking elbows.'),
    ('Push-ups', 'chest', 'bodyweight', B, [GG, GB, GE], ['wrist', 'shoulder'], True, 'Body in one line from head to heels, lower the chest to the floor, press back up.'),
    ('Pec Deck Fly', 'chest', 'pec_deck', B, [GM], ['shoulder'], False, 'Back flat on the pad, bring the handles together in front of the chest with soft elbows.'),
    ('Cable Fly', 'chest', 'cable_machine', I, [GM], ['shoulder'], False, 'Step forward, arms wide with a slight elbow bend, bring the handles together in an arc.'),
    ('Lat Pulldown', 'back', 'lat_pulldown', B, [GM, GG, GS], ['shoulder'], True, 'Chest up, pull the bar to the upper chest by driving the elbows down.'),
    ('Seated Cable Row', 'back', 'seated_row', B, [GM, GG], ['lower_back'], True, 'Sit tall, pull the handle to the stomach, squeeze shoulder blades, return slowly.'),
    ('Pull-ups', 'back', 'pull_up_bar', A, [GS, GM], ['shoulder', 'elbow'], True, 'Start from a dead hang, pull the chest toward the bar, lower fully with control.'),
    ('Dumbbell Row', 'back', 'dumbbells', B, [GM, GG], ['lower_back'], True, 'One hand and knee on a bench, pull the dumbbell to the hip, keep the back flat.'),
    ('Barbell Row', 'back', 'barbell', I, [GM, GS], ['lower_back'], True, 'Hinge at the hips with a flat back, pull the bar to the lower ribs.'),
    ('Superman Hold', 'back', 'bodyweight', B, [GG], [], False, 'Lie face down, lift arms and legs slightly, hold, breathe steadily.'),
    ('Face Pull', 'shoulders', 'cable_machine', B, [GG, GM], [], False, 'Rope at face height, pull toward the face with elbows high.'),
    ('Dumbbell Shoulder Press', 'shoulders', 'dumbbells', B, [GM, GG], ['shoulder'], True, 'Press the dumbbells overhead without arching the lower back.'),
    ('Machine Shoulder Press', 'shoulders', 'shoulder_press', B, [GM, GG], ['shoulder'], True, 'Seat height so handles start at shoulder level, press up smoothly.'),
    ('Barbell Overhead Press', 'shoulders', 'barbell', I, [GS, GM], ['shoulder', 'lower_back'], True, 'Brace the core, press the bar overhead in a straight line.'),
    ('Lateral Raise', 'shoulders', 'dumbbells', B, [GM], ['shoulder'], False, 'Raise the dumbbells to shoulder height with a slight elbow bend.'),
    ('Pike Push-up', 'shoulders', 'bodyweight', I, [GG, GM], ['shoulder', 'wrist'], True, 'Hips high in an inverted V, bend the elbows to lower the head toward the floor.'),
    ('Dumbbell Curl', 'biceps', 'dumbbells', B, [GM, GG], ['elbow'], False, 'Elbows by the sides, curl up and lower slowly.'),
    ('Barbell Curl', 'biceps', 'barbell', B, [GM], ['elbow', 'wrist'], False, 'Keep the upper arms still, curl the bar to shoulder height.'),
    ('Cable Curl', 'biceps', 'cable_machine', B, [GM], ['elbow'], False, 'Low pulley, curl the handle up while keeping elbows pinned.'),
    ('Triceps Pushdown', 'triceps', 'cable_machine', B, [GM, GG], ['elbow'], False, 'Elbows tucked, push the handle down until the arms are straight.'),
    ('Parallel Bar Dips', 'triceps', 'dip_station', I, [GM, GS], ['shoulder', 'elbow'], True, 'Lean slightly forward, lower until the upper arms are parallel to the floor, press up.'),
    ('Bench Dips', 'triceps', 'bodyweight', B, [GG], ['shoulder', 'wrist'], False, 'Hands on a bench behind you, lower the hips by bending the elbows.'),
    ('Overhead Dumbbell Extension', 'triceps', 'dumbbells', B, [GM], ['elbow', 'shoulder'], False, 'Hold one dumbbell overhead, lower behind the head, extend.'),
    ('Barbell Back Squat', 'legs', 'squat_rack', I, [GS, GM], ['knee', 'lower_back', 'hip'], True, 'Bar on the upper back, sit down and back to at least parallel, drive up through the heels.'),
    ('Smith Machine Squat', 'legs', 'smith_machine', B, [GM, GG], ['knee', 'lower_back'], True, 'Feet slightly forward of the bar, lower under control, stand tall.'),
    ('Goblet Squat', 'legs', 'kettlebell', B, [GG, GB, GM], ['knee'], True, 'Hold a kettlebell at the chest, sit between the hips, keep the chest tall.'),
    ('Leg Press', 'legs', 'leg_press', B, [GM, GG], ['knee'], True, 'Feet shoulder width on the platform, lower until the knees are about 90 degrees, press without locking out.'),
    ('Bodyweight Squat', 'legs', 'bodyweight', B, [GG, GB, GE], ['knee'], True, 'Feet shoulder width, sit back and down, stand up through the heels.'),
    ('Walking Lunges', 'legs', 'bodyweight', B, [GG, GB], ['knee', 'hip'], True, 'Long step forward, lower the back knee toward the floor, push through the front heel.'),
    ('Leg Extension', 'legs', 'leg_extension', B, [GM], ['knee'], False, 'Extend the knees smoothly and lower slowly.'),
    ('Leg Curl', 'legs', 'leg_curl', B, [GM, GG], [], False, 'Curl the heels toward the glutes, control the return.'),
    ('Romanian Deadlift', 'legs', 'barbell', I, [GS, GM], ['lower_back', 'hip'], True, 'Soft knees, push the hips back with a flat spine, feel the hamstrings stretch, stand up.'),
    ('Standing Calf Raise', 'legs', 'bodyweight', B, [GG, GM], ['ankle'], False, 'Rise onto the toes, pause, lower slowly.'),
    ('Step-ups', 'legs', 'bodyweight', B, [GG, GB], ['knee'], True, 'Step onto a sturdy box, drive through the whole foot, step down under control.'),
    ('Barbell Hip Thrust', 'glutes', 'barbell', I, [GM, GS], ['hip', 'lower_back'], True, 'Upper back on a bench, bar over the hips, drive up and squeeze the glutes.'),
    ('Glute Bridge', 'glutes', 'bodyweight', B, [GG, GB, GM], [], False, 'Lie on your back, feet flat, lift the hips and squeeze the glutes.'),
    ('Cable Glute Kickback', 'glutes', 'cable_machine', B, [GM], ['hip'], False, 'Ankle strap on, kick straight back without arching the spine.'),
    ('Plank', 'core', 'bodyweight', B, [GG, GB, GE], ['wrist', 'shoulder'], False, 'Forearms down, body in a straight line, breathe, hold.'),
    ('Dead Bug', 'core', 'bodyweight', B, [GG], [], False, 'On your back, lower opposite arm and leg while keeping the lower back flat.'),
    ('Crunches', 'core', 'bodyweight', B, [GG, GB], ['neck'], False, 'Curl the shoulders off the floor, avoid pulling on the neck.'),
    ('Hanging Knee Raise', 'core', 'pull_up_bar', I, [GG, GM], ['shoulder', 'elbow'], False, 'Hang from the bar, raise the knees toward the chest without swinging.'),
    ('Russian Twist', 'core', 'medicine_ball', B, [GG, GB], ['lower_back'], False, 'Lean back slightly, rotate the ball side to side.'),
    ('Cable Crunch', 'core', 'cable_machine', I, [GM], ['neck'], False, 'Kneel under the rope, curl the ribs toward the hips.'),
    ('Mountain Climbers', 'core', 'bodyweight', B, [GB, GE], ['wrist', 'knee'], True, 'Plank position, drive the knees in alternately at a steady pace.'),
    ('Treadmill Walk or Jog', 'cardio', 'treadmill', B, [GB, GE, GG], ['knee', 'ankle', 'hip'], True, 'Start with a 3 minute warm-up walk, then keep a pace you can talk through.'),
    ('Stationary Bike', 'cardio', 'stationary_bike', B, [GB, GE, GG], [], True, 'Seat at hip height, steady cadence, increase resistance gradually.'),
    ('Elliptical Trainer', 'cardio', 'elliptical', B, [GB, GE, GG], [], True, 'Upright posture, smooth strides, light grip on the handles.'),
    ('Rowing Machine', 'cardio', 'rowing_machine', I, [GB, GE], ['lower_back'], True, 'Drive with the legs first, then lean back and pull the handle to the ribs.'),
    ('Battle Ropes', 'cardio', 'battle_ropes', I, [GB, GE], ['shoulder'], True, 'Hips back, alternate waves, keep the core braced.'),
    ('Jumping Jacks', 'cardio', 'bodyweight', B, [GB, GE], ['knee', 'ankle'], True, 'Jump the feet out while raising the arms, land softly.'),
    ('Kettlebell Swing', 'full_body', 'kettlebell', I, [GB, GS, GE], ['lower_back', 'hip'], True, 'Hinge at the hips and snap them forward to swing the bell to chest height.'),
    ('Farmer\'s Carry', 'full_body', 'dumbbells', B, [GG, GS], ['wrist'], True, 'Hold heavy dumbbells at the sides, walk tall with short steps.'),
    ('Burpees', 'full_body', 'bodyweight', I, [GB, GE], ['wrist', 'knee', 'shoulder'], True, 'Squat, kick back to a plank, push-up, jump up.'),
    # Added so a full 6-9 exercise day can be built without repeating the same movement
    ('Dumbbell Fly', 'chest', 'dumbbells', B, [GM], ['shoulder'], False, 'Slight elbow bend, open the arms in a wide arc to chest level and bring them back together.'),
    ('Close-grip Push-up', 'triceps', 'bodyweight', B, [GG, GM], ['wrist', 'shoulder', 'elbow'], True, 'Hands under the shoulders, elbows close to the ribs, lower and press up.'),
    ('Skull Crushers', 'triceps', 'barbell', I, [GM], ['elbow', 'wrist'], False, 'Lie on a bench, lower the bar toward the forehead by bending only the elbows, extend.'),
    ('Hammer Curl', 'biceps', 'dumbbells', B, [GM, GG], ['elbow'], False, 'Palms facing in, elbows by the sides, curl up and lower slowly.'),
    ('Incline Dumbbell Curl', 'biceps', 'incline_bench', I, [GM], ['elbow', 'shoulder'], False, 'Lean back on a low incline, let the arms hang, curl up without swinging.'),
    ('Arnold Press', 'shoulders', 'dumbbells', I, [GM], ['shoulder'], True, 'Start with palms facing you at chest height, rotate outward as you press overhead.'),
    ('Rear Delt Fly', 'shoulders', 'dumbbells', B, [GM, GG], ['shoulder'], False, 'Hinge forward with a flat back, raise the arms out to the sides with soft elbows.'),
    ('Dumbbell Shrug', 'shoulders', 'dumbbells', B, [GM], ['neck'], False, 'Stand tall with the dumbbells at the sides, lift the shoulders straight up, pause, lower.'),
    ('Single-arm Cable Row', 'back', 'cable_machine', B, [GM, GG], ['lower_back'], True, 'Stand tall, pull the handle to the ribs, keep the shoulders level, return slowly.'),
    ('Straight-arm Pulldown', 'back', 'cable_machine', B, [GM], ['shoulder'], False, 'Arms nearly straight, push the bar down to the thighs using the back, return with control.'),
    ('Dumbbell Romanian Deadlift', 'legs', 'dumbbells', B, [GM, GG], ['lower_back', 'hip'], True, 'Soft knees, push the hips back with a flat spine, lower along the legs, stand up.'),
    ('Bulgarian Split Squat', 'legs', 'dumbbells', I, [GM, GS], ['knee', 'hip'], True, 'Back foot on a bench, lower straight down, drive through the front heel.'),
    ('Sumo Squat', 'glutes', 'dumbbells', B, [GM, GG], ['knee', 'hip'], True, 'Wide stance, toes out, hold one dumbbell between the legs, sit down and stand tall.'),
    ('Donkey Kicks', 'glutes', 'bodyweight', B, [GG, GM], ['hip', 'wrist'], False, 'On hands and knees, press one heel up toward the ceiling, keep the back flat.'),
    ('Bicycle Crunch', 'core', 'bodyweight', B, [GG, GB], ['neck'], False, 'Alternate elbow to opposite knee with slow, controlled turns.'),
    ('Lying Leg Raise', 'core', 'bodyweight', B, [GG, GM], ['lower_back'], False, 'Lie flat, keep the lower back pressed down, raise the legs and lower them slowly.'),
    ('Side Plank', 'core', 'bodyweight', B, [GG], ['shoulder', 'wrist'], False, 'Forearm down, lift the hips so the body is in one line, hold and breathe.'),
    ('High Knees', 'cardio', 'bodyweight', B, [GB, GE], ['knee', 'ankle'], True, 'Run on the spot driving the knees up to hip height, stay light on the feet.'),
    ('Jump Rope', 'cardio', 'bodyweight', B, [GB, GE], ['ankle', 'knee'], True, 'Small hops on the balls of the feet, wrists turn the rope, relaxed shoulders.'),
]

# exercise, alternative, rationale, priority (lower is preferred)
ALTERNATIVES = [
    ('Treadmill Walk or Jog', 'Stationary Bike', 'Low impact cardio that works the same energy system', 1),
    ('Treadmill Walk or Jog', 'Elliptical Trainer', 'Steady state cardio with less impact on the joints', 2),
    ('Treadmill Walk or Jog', 'Jumping Jacks', 'Bodyweight cardio when no cardio machine is free', 5),
    ('Stationary Bike', 'Elliptical Trainer', 'Equivalent steady cardio', 1),
    ('Elliptical Trainer', 'Stationary Bike', 'Equivalent steady cardio', 1),
    ('Barbell Bench Press', 'Dumbbell Bench Press', 'Same pressing pattern with free weights', 1),
    ('Barbell Bench Press', 'Machine Chest Press', 'Same pattern on a guided machine', 2),
    ('Barbell Bench Press', 'Push-ups', 'Bodyweight horizontal press', 4),
    ('Dumbbell Bench Press', 'Machine Chest Press', 'Guided pressing pattern', 1),
    ('Dumbbell Bench Press', 'Push-ups', 'Bodyweight horizontal press', 3),
    ('Machine Chest Press', 'Dumbbell Bench Press', 'Free weight pressing pattern', 1),
    ('Machine Chest Press', 'Push-ups', 'Bodyweight horizontal press', 3),
    ('Lat Pulldown', 'Pull-ups', 'Same vertical pull, harder', 2),
    ('Lat Pulldown', 'Dumbbell Row', 'Back builder that needs only a bench and dumbbells', 1),
    ('Lat Pulldown', 'Seated Cable Row', 'Back builder using a different machine', 3),
    ('Seated Cable Row', 'Dumbbell Row', 'Same rowing pattern with dumbbells', 1),
    ('Seated Cable Row', 'Barbell Row', 'Heavier rowing alternative', 3),
    ('Leg Press', 'Goblet Squat', 'Squat pattern with a kettlebell', 1),
    ('Leg Press', 'Bodyweight Squat', 'Squat pattern with no equipment', 2),
    ('Leg Press', 'Smith Machine Squat', 'Guided squat on a different machine', 3),
    ('Leg Extension', 'Bodyweight Squat', 'Quadriceps work without a machine', 2),
    ('Leg Extension', 'Step-ups', 'Quadriceps work with a box', 3),
    ('Leg Curl', 'Romanian Deadlift', 'Hamstring work with a barbell', 2),
    ('Leg Curl', 'Glute Bridge', 'Hamstring and glute work, no equipment', 1),
    ('Barbell Back Squat', 'Goblet Squat', 'Lighter squat pattern', 1),
    ('Barbell Back Squat', 'Smith Machine Squat', 'Guided squat', 2),
    ('Barbell Back Squat', 'Leg Press', 'Machine leg pressing', 3),
    ('Smith Machine Squat', 'Goblet Squat', 'Squat pattern with a kettlebell', 1),
    ('Triceps Pushdown', 'Overhead Dumbbell Extension', 'Triceps isolation with a dumbbell', 1),
    ('Triceps Pushdown', 'Bench Dips', 'Triceps work with a bench', 2),
    ('Cable Fly', 'Pec Deck Fly', 'Chest isolation on a machine', 1),
    ('Pec Deck Fly', 'Push-ups', 'Chest work with no equipment', 2),
    ('Cable Curl', 'Dumbbell Curl', 'Same curling pattern', 1),
    ('Dumbbell Curl', 'Barbell Curl', 'Same curling pattern', 1),
    ('Machine Shoulder Press', 'Dumbbell Shoulder Press', 'Free weight overhead press', 1),
    ('Dumbbell Shoulder Press', 'Machine Shoulder Press', 'Guided overhead press', 1),
    ('Dumbbell Shoulder Press', 'Pike Push-up', 'Bodyweight overhead press', 3),
    ('Rowing Machine', 'Stationary Bike', 'Cardio without the lower back load', 1),
    ('Parallel Bar Dips', 'Bench Dips', 'Same muscles, easier', 1),
    ('Hanging Knee Raise', 'Dead Bug', 'Core work on the floor', 1),
    ('Cable Crunch', 'Crunches', 'Floor-based abdominal work', 1),
    ('Barbell Hip Thrust', 'Glute Bridge', 'Same hip extension without a barbell', 1),
]


def load_library():
    from .models import Exercise, ExerciseAlternative
    made = 0
    by_name = {}
    for name, muscle, equip, diff, goals, stress, compound, cue in EXERCISES:
        ex, created = Exercise.objects.update_or_create(name=name, defaults={
            'muscle_group': muscle, 'equipment_type': equip, 'difficulty': diff, 'goal_tags': goals, 'stress_tags': stress,
            'instructions': cue, 'description': f'{"Compound" if compound else "Isolation"} exercise for the {muscle.replace("_", " ")}.'})
        by_name[name] = ex
        made += int(created)
    pairs = 0
    for a, b, why, prio in ALTERNATIVES:
        _, created = ExerciseAlternative.objects.update_or_create(exercise=by_name[a], alternative=by_name[b], defaults={'rationale': why, 'priority': prio})
        pairs += int(created)
    return made, pairs

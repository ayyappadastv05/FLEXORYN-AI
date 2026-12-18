# Flexoryn Home: AI home workout and posture monitoring

Flexoryn Home gives members a focused library of **12 distinct exercises**. Each exercise has a specific movement, muscle focus, instructions and camera checks. The library covers legs, glutes, chest, back, shoulders, arms and core. Similar variations were intentionally removed so the member can choose a clear purpose instead of browsing a long list.

It follows the project rules: the camera suggests, people decide; no diagnosis, no medical advice, no body-fat or photo judging; admins and technicians never see any of it.

## How it works (one pass)

1. **Choose** an exercise (or start one your trainer assigned). A guide screen shows an animated figure, step-by-step instructions, phone set-up tips and the exact rules the camera checks.
2. **Accept the camera notice** once (what is and is not stored). Withdraw it any time.
3. **Start.** The browser or Android app opens the camera and loads the pose model that is bundled inside the app (no CDN, nothing uploaded). A 3-2-1 countdown lets you get in position.
4. **Live monitoring.** MediaPipe Pose returns 33 body landmarks per frame. The rule engine tracks the selected exercise's joint angle and checks its posture conditions continuously while the relevant landmarks are visible, including before the first repetition and while entering a hold. A live panel shows reps, angles and correction messages. The relevant skeleton lines turn red when a configured form rule is broken and remain green when it is within the reference range. If the body is not in view it says so instead of counting.
5. **Finish** (or the target is reached). A summary shows reps, time, how many reps had no flagged condition, average and best lowest angle, the feedback lines and a per-rep table.
6. **Save or discard.** Only the summary is stored: the repetition records (lowest angle, time, flagged conditions) and the totals worked out from them. **No video or images are ever saved or uploaded.**
7. **Trainer connectivity.** A trainer can assign an exercise (sets, reps, due date, note). The member is notified. When the member reaches the target, the assignment is marked done and the trainer is notified, provided the member shares summaries.

## The rules (thresholds)

Kept in one file, `backend/apps/homeworkout/catalog.py`, and sent to the app with each exercise, so the phone and the server use the same numbers. They are **starting values, not medical standards**.

| Exercise | Joint | Counts when below | Back up above | Range flag if lowest angle above | Too fast if under | Posture checks at the lowest point |
|---|---|---|---|---|---|---|
| Squat | knee | 120 degrees | 150 degrees | 105 degrees | 1.2 s | torso lean and left/right knee balance |
| Push-up | elbow | 110 degrees | 145 degrees | 95 degrees | 0.9 s | shoulder-hip-ankle body line |
| Forward lunge | knee | 125 degrees | 150 degrees | 110 degrees | 1.4 s | torso lean |
| Glute bridge | hip | opens above 160 degrees | returns below 150 degrees | 168 degrees | 1.2 s | knee bend |
| Bent-over row | elbow | 100 degrees | 140 degrees | 85 degrees | 1.2 s | hip hinge and torso angle |
| Bird dog | hip | 120 degrees | 150 degrees | 105 degrees | 1.4 s | trunk line and torso position |
| Overhead press | elbow | opens above 160 degrees | returns below 110 degrees | 168 degrees | 1.2 s | leaning back |
| Lateral raise | shoulder | opens above 80 degrees | returns below 40 degrees | 88 degrees | 1.2 s | elbow bend and torso swing |
| Bicep curl | elbow | 70 degrees | 145 degrees | 55 degrees | 1.2 s | upper-arm movement and torso swing |
| Overhead tricep extension | elbow | opens above 150 degrees | returns below 100 degrees | 165 degrees | 1.4 s | upper-arm angle and leaning back |
| Plank | body line hold | held in 150–180 degree band | — | — | 20 s | shoulder-hip-ankle body line |
| Bicycle crunch | hip | 110 degrees | 140 degrees | 95 degrees | 0.9 s | movement range and controlled pace |

Feedback texts are fixed sentences, for example "Maintain a controlled movement.", "Complete the movement within the recommended range.", "Adjust your body position. Keep your chest up." Nothing is generated.

## Where things live

| Part | Location |
|---|---|
| Data (6 tables) | `apps/homeworkout/models.py`: HomeExercise, HomeWorkoutSession, RepetitionRecord, MovementAnalysis, HomeAssignment, HomeWorkoutSettings |
| Rule engine (Python/NumPy) | `apps/homeworkout/engine.py` |
| Rule engine (browser) | `frontend/src/lib/pose/engine.js`, a line-for-line mirror |
| Camera and pose model | `frontend/src/lib/pose/runner.js`, model files in `frontend/public/mediapipe/pose/` (MediaPipe Pose, Apache 2.0, about 24 MB) |
| Member screens | `portals/client/pages/HomeWorkout.jsx` (dashboard), `HomeExercise.jsx` (guide), `HomeLive.jsx` (live, summary, save/discard) |
| Trainer screen | `components/HomeWorkoutCard.jsx`, shown on the client's page |
| API | `/api/home-workout/...` (8 endpoints, in `docs/openapi.yml`) |

## Privacy and access

| Who | Can do |
|---|---|
| Member | Everything with their own data; delete any workout; turn trainer sharing on or off; withdraw camera permission |
| Assigned trainer | Assign and cancel exercises. See sessions, totals and feedback **only while the member shares**. With sharing off the API returns no sessions and no totals |
| Another trainer | Nothing (403) |
| Admin, technician | Nothing (403 on every endpoint) |

Camera sessions are refused by the server until the notice is accepted. Saved sessions are checked on the server: ranges, counts, time window, an assignment must belong to the member and match the exercise. The member's own sessions are all they can list or read.

## Honest limits

- **Pose accuracy has not been measured with real people.** The pose model and the camera pipeline were run in a test browser (a real person photograph returned 33 landmarks; a fake camera proved the camera, the model and the "no one in view" message), and the counting rules were verified on generated movement. Nobody has squatted in front of it yet. Try each exercise on a phone before showing it, and adjust thresholds in `catalog.py` if needed.
- The Android app was not built or run here (the build machine cannot reach Google's servers). The camera permission is declared; test it on a phone after building the APK.
- Phone web browsers only allow the camera on `https://` or `localhost`. Over plain `http://` on a Wi-Fi address the camera is blocked by the browser; the app says so and offers the simulated demo.
- Works best with the phone side-on, the whole body in view, good light, fitted clothes. Loose clothing or a cluttered scene lowers accuracy.
- It reads a few joint angles only. It cannot see injuries, muscle strain or medical conditions, and it is not a coach. The screens say: stop if you feel pain or discomfort.
- Simulated workouts (the guide figure, no camera) exist so the module can be demonstrated anywhere. They are saved and labelled **Simulated** everywhere, including for the trainer.
- The first camera start takes a few seconds while the model loads. Speed depends on the phone.

## Report compliance

The report was read as 15 sections. This table maps its topics to the build (section numbers follow the topic order, check them against your copy).

| Report topic | Built |
|---|---|
| Purpose and scope: home workout with posture monitoring in the client portal | New "Home workout" entry in the member menu, three screens |
| Pose detection with a camera | MediaPipe Pose, bundled offline, runs on the device |
| Repetition counting | State machine on joint angle, identical in browser and server code |
| Joint-angle analysis | Hip-knee-ankle, shoulder-elbow-wrist, shoulder-hip-ankle, torso lean, left/right balance |
| Rule-based posture feedback | Fixed rules and fixed sentences, live and in the summary |
| Session tracking and history | Saved summaries, per-rep table, totals, delete |
| Trainer connectivity | Assign, notify, completion alert, trainer card, consent-based visibility |
| Step-by-step workflow (10 steps) | Choose, guide, consent, start, position, live monitor, count, feedback, summary, save or discard |
| Focused exercise selection | Twelve different movements grouped by body part and muscle purpose |
| Data entities (6) | HomeExercise, HomeWorkoutSession, RepetitionRecord, MovementAnalysis, HomeAssignment, HomeWorkoutSettings |
| Screens (4) | Dashboard, exercise guide, live monitoring, summary |
| Limitations, consent, no diagnosis | Camera notice, sharing switch, safety banner on every screen, no medical wording, limits listed above |
| Staged development | Squat engine and screens first, then push-up and lunge through the same engine; thresholds in one file for tuning |

## Testing

- `backend/tests/test_homeworkout.py` (29 tests): geometry, every rule, partial reps not counted, unseen joints ignored, saved-fixture check, consent, validation, privacy, assignments, no file fields in the data model.
- `e2e/home_engine.mjs`: the browser engine must give the same repetition records as the Python engine on 7 recorded sequences.
- `e2e/home.spec.js`: dashboard, guide, a full simulated workout saved, cancel saves nothing, phone layout, consent flow, and the real camera pipeline with a fake camera.
- `e2e/home_trainer.spec.js`: assign, member completes, trainer notified, non-sharing member stays private, other roles blocked.
- `e2e/theme.spec.js` also scans the new screens for readable contrast in light and dark.


## Focused exercise library (12 exercises)

The member picks a body-part tab and sees only these 12 selected movements:

| Body part | Exercises | Purpose |
|---|---|---|
| Legs | Squat, Forward Lunge | Two-leg strength and single-leg control |
| Glutes | Glute Bridge | Hip extension |
| Chest | Push-up | Horizontal pushing strength |
| Back | Bent-over Row, Bird Dog | Pulling strength and trunk stability |
| Shoulders | Overhead Press, Lateral Raise | Overhead strength and side deltoids |
| Arms | Bicep Curl, Overhead Tricep Extension | Elbow flexion and extension |
| Core | Plank, Bicycle Crunch | Static bracing and controlled rotation |

Each card shows the main muscles and what the movement is for. Exercise history is retained when an old exercise is removed from the active list, but old exercises are no longer offered for new sessions.

**On the camera screen**
- Each tracked angle is written in degrees next to its joint (for example "Knee 92°"), and listed in a panel beside the camera.
- Lines are **green** while the configured checks are satisfied. The corresponding lines turn **red** as soon as a posture rule is broken, including before the first repetition and while getting into a plank hold. A line also stays red briefly after a flagged repetition.
- Plank counts one completed hold of the stated length and has a live hold timer.

**After the exercise: "What to improve next time"**
- The one to three most frequent flagged conditions, each with a fixed how-to-fix sentence and the repetition numbers where it happened.
- A next goal (more reps when 80% or more were clean, otherwise fewer red reps), and a comparison with the last session of the same exercise.
- Nothing is written by AI: the sentences are stored with each rule in `backend/apps/homeworkout/catalog.py`.

**How exercises are defined** (all in `catalog.py`, one `X(...)` line each): the joint that drives the count (knee, hip, elbow or shoulder), whether
that angle falls or opens, the counting and target angles, the posture checks with their limits, and the instructions. The browser and the server use
the same rules and `e2e/home_engine.mjs` proves they give the same answers on 15 recorded sequences.

**Honest limits**
- The angle limits are starting values chosen from body geometry, not medical standards, and have not been tuned on real people. Try each exercise on a phone and adjust numbers in `catalog.py`.
- A phone sees only two dimensions. Lying-down and floor exercises, and exercises where joints are hidden, are less reliable than standing side-on ones. Calf raises and wrist or head movements are not included for that reason.
- The guide and simulated figure uses exercise-specific starting positions and movement variations, but it is still a schematic stick figure rather than a demonstration video.

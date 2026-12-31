// The browser rule engine must give exactly the same repetitions as the Python one for the same recorded landmark sequences.
import fs from 'node:fs'
import { run } from '../frontend/src/lib/pose/engine.js'

const data = JSON.parse(fs.readFileSync(new URL('../backend/tests/fixtures/home_workout_sequences.json', import.meta.url)))
let bad = 0
for (const c of data.cases) {
  const frames = c.frames.map(([t, pts]) => {
    const lm = Array.from({ length: 33 }, () => [0, 0, 0])
    for (const [i, v] of Object.entries(pts)) lm[+i] = v
    return [t, lm]
  })
  const got = JSON.stringify(run(data.configs[c.exercise], frames)), want = JSON.stringify(c.expected)
  const ok = got === want
  if (!ok) { bad++; console.log('MISMATCH', c.name, '\n js    ', got, '\n python', want) } else console.log('ok  ', c.name.padEnd(22), c.expected.length, 'reps')
}
const emptyFrameCounter = (await import('../frontend/src/lib/pose/engine.js')).makeCounter(data.configs[data.cases[0].exercise])
if (emptyFrameCounter.update(0, []) !== null) { bad++; console.log('MISMATCH empty landmark frame should be ignored') }
console.log(bad ? `${bad} mismatches` : 'JS engine == Python engine on every recorded sequence; empty frames are ignored')
process.exit(bad ? 1 : 0)

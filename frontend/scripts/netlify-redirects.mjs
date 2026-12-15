// Writes dist/_redirects after the Vite build on Netlify.
// API_ORIGIN (for example https://flexoryn-ai.onrender.com) is where the Django API runs;
// /api/* and /media/* are proxied there so the browser stays on one address (no CORS needed).
// Every other path falls back to index.html so React Router handles page refreshes.
import { writeFileSync } from 'node:fs';

const origin = (process.env.API_ORIGIN || '').trim().replace(/\/+$/, '');
const lines = [];
if (origin) {
  if (!/^https?:\/\//.test(origin)) throw new Error('API_ORIGIN must start with https://');
  lines.push(`/api/*    ${origin}/api/:splat    200!`);
  lines.push(`/media/*  ${origin}/media/:splat  200!`);
} else {
  console.warn('API_ORIGIN is not set: the site is deployed without an API proxy.');
}
lines.push('/*  /index.html  200');
writeFileSync(new URL('../dist/_redirects', import.meta.url), lines.join('\n') + '\n');
console.log(`Wrote dist/_redirects (${origin ? 'API proxied' : 'no API proxy'}).`);

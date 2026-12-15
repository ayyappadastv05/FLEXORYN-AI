/** Flexoryn theme: black background, graphite cards, neon-lime actions, white text, condensed uppercase headings, green/orange/red states.
 *  Surfaces (navy), text (ink), lime text and status text are CSS variables (see src/index.css), so the same class names work in the dark and the light theme. */
const v = (n) => `rgb(var(--${n}) / <alpha-value>)`;
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        // Names kept from the first theme so every screen follows: "navy" is now the black/graphite surface scale, "brand" is neon lime.
        navy: { 950: v('navy-950'), 900: v('navy-900'), 850: v('navy-850'), 800: v('navy-800'), 700: v('navy-700'), 600: v('navy-600'), 500: v('navy-500') },
        brand: { 300: '#dcff7a', 400: '#cbff2e', 500: '#c3f400', 600: '#a8d200', 700: '#7f9c00' },
        // Lime used as TEXT or an icon: bright on dark, deep olive on light (bright lime on white cannot be read).
        lime: { 300: v('lime-300'), 400: v('lime-400') },
        plum: { 300: v('plum-300') },
        ok: { 400: v('ok-400'), 500: '#10b981', 600: '#059669' },
        warn: { 400: v('warn-400'), 500: '#f59e0b', 600: '#d97706' },
        bad: { 400: v('bad-400'), 500: '#ef4444', 600: '#dc2626' },
        ink: { 100: v('ink-100'), 200: v('ink-200'), 300: v('ink-300'), 400: v('ink-400'), 500: v('ink-500'), 600: v('ink-600') },
      },
      fontFamily: { sans: ['Hanken Grotesk Variable', 'Inter', 'ui-sans-serif', 'system-ui', 'Segoe UI', 'Roboto', 'sans-serif'], display: ['Hanken Grotesk Variable', 'Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'] },
      boxShadow: { card: 'var(--shadow-card)', glow: '0 0 0 1px rgba(195,244,0,0.35), 0 10px 40px -10px rgba(195,244,0,0.35)' },
      keyframes: { fadeIn: { from: { opacity: 0, transform: 'translateY(6px)' }, to: { opacity: 1, transform: 'none' } } },
      animation: { fadeIn: 'fadeIn .25s ease-out backwards' },
    },
  },
  plugins: [],
};

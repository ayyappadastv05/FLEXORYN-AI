/**
 * Two original, hand-drawn gym athletes (a man curling a dumbbell and a woman doing a shoulder press) in the Flexoryn colours.
 * They are vector art, not photographs. To use real photos, put a transparent cut-out at /public/hero-people.png (see docs/HOME_PAGE_IMAGES.md); it replaces this drawing automatically.
 */
const SKIN_M = '#b8774b', SKIN_M_D = '#9a6039', SKIN_F = '#d89a6c', SKIN_F_D = '#bb8052', HAIR = '#16110f', LIME = '#c3f400', INK = '#0e0e0e', STEEL = '#8d8f86';

const Limb = ({ pts, widths, color }) => (
  <g fill="none" stroke={color} strokeLinecap="round" strokeLinejoin="round">
    {pts.slice(1).map((p, i) => <path key={i} d={`M${pts[i][0]} ${pts[i][1]} L${p[0]} ${p[1]}`} strokeWidth={widths[i]} />)}
  </g>
);

/** A dumbbell centred on (x, y); horizontal bar with two lime plates. */
const Dumbbell = ({ x, y, w = 64 }) => (
  <g transform={`translate(${x} ${y})`}>
    <rect x={-w / 2} y="-5" width={w} height="10" rx="5" fill={STEEL} />
    {[-1, 1].map((s) => <g key={s}><rect x={s * (w / 2 - 6) - 9} y="-25" width="18" height="50" rx="6" fill={LIME} /><rect x={s * (w / 2 - 6) - 9} y="-25" width="18" height="50" rx="6" fill="none" stroke={INK} strokeOpacity=".35" strokeWidth="2" /></g>)}
  </g>
);

const Shoe = ({ x, flip }) => (
  <g transform={`translate(${x} 0) scale(${flip ? -1 : 1} 1)`}>
    <path d="M-30 584 q0-8 10-8 h26 q22 4 30 18 q4 12-6 16 h-52 q-8 0-8-10z" fill="#f4f4ee" />
    <path d="M-30 604 h66 q4 8-6 6 h-52 q-8 0-8-6z" fill={LIME} />
    <path d="M-14 584 q10 6 24 4" stroke={LIME} strokeWidth="4" strokeLinecap="round" fill="none" />
  </g>
);

function Man() {
  return (
    <g>
      {/* legs */}
      <path d="M142 380 Q136 470 146 500 Q146 540 150 586 H176 Q176 540 180 500 Q192 440 190 380Z" fill={SKIN_M} />
      <path d="M238 380 Q244 470 234 500 Q234 540 230 586 H204 Q204 540 200 500 Q188 440 190 380Z" fill={SKIN_M} />
      <path d="M150 440 q-4 36 4 66 M230 440 q4 36-4 66 M160 520 q4 30 2 56 M220 520 q-4 30-2 56" stroke={SKIN_M_D} strokeWidth="3" fill="none" opacity=".5" strokeLinecap="round" />
      <Shoe x={163} /><Shoe x={217} flip />
      {/* shorts */}
      <path d="M140 340 H240 L246 424 Q220 434 198 424 L190 392 L182 424 Q160 434 134 424 Z" fill={INK} />
      <path d="M140 340 H240 V352 H140Z" fill={LIME} />
      <path d="M190 352 V396" stroke="#2a2a2a" strokeWidth="3" />
      {/* arm behind the body (hanging, holding a dumbbell) */}
      <Limb pts={[[126, 208], [104, 288], [110, 360]]} widths={[46, 36]} color={SKIN_M} />
      <path d="M96 252 q10 18 4 40" stroke={SKIN_M_D} strokeWidth="3" fill="none" opacity=".5" strokeLinecap="round" />
      <circle cx="110" cy="368" r="19" fill={SKIN_M} />
      <Dumbbell x={110} y={368} w={58} />
      {/* torso: skin chest, black tank */}
      <path d="M120 204 Q120 180 150 176 H230 Q260 180 260 204 L248 304 Q244 336 238 352 H142 Q136 336 132 304 Z" fill={SKIN_M} />
      <path d="M126 214 Q128 184 152 182 L176 182 L190 232 L204 182 L228 182 Q252 184 254 214 L246 304 Q242 336 238 352 H142 Q136 336 134 304 Z" fill={INK} />
      <path d="M134 304 Q138 336 142 352 H150 Q146 336 142 304Z M246 304 Q242 336 238 352 H230 Q234 336 238 304Z" fill={LIME} />
      <path d="M152 258 q38 14 76 0 M156 292 q34 10 68 0" stroke="#2a2a2a" strokeWidth="3" fill="none" strokeLinecap="round" />
      {/* arm in front: bicep curl */}
      <Limb pts={[[254, 208], [284, 290], [302, 214]]} widths={[50, 38]} color={SKIN_M} />
      <ellipse cx="289" cy="262" rx="17" ry="24" fill={SKIN_M} transform="rotate(-18 289 262)" />
      <path d="M278 252 q12 8 6 26" stroke={SKIN_M_D} strokeWidth="3" fill="none" opacity=".55" strokeLinecap="round" />
      <circle cx="304" cy="204" r="19" fill={SKIN_M} />
      <Dumbbell x={304} y={198} w={50} />
      {/* head */}
      <rect x="174" y="160" width="32" height="34" rx="12" fill={SKIN_M_D} />
      <ellipse cx="190" cy="128" rx="35" ry="40" fill={SKIN_M} />
      <path d="M155 126 Q153 80 190 78 Q227 80 225 126 Q214 98 190 98 Q166 98 155 126Z" fill={HAIR} />
      <path d="M156 138 Q160 184 190 188 Q220 184 224 138 Q214 166 190 166 Q166 166 156 138Z" fill={HAIR} />
      <path d="M180 156 q10 6 20 0" stroke="#5a2f22" strokeWidth="3" fill="none" strokeLinecap="round" />
      <circle cx="177" cy="126" r="3.4" fill={INK} /><circle cx="203" cy="126" r="3.4" fill={INK} />
      <path d="M170 117 q7-5 14-1 M196 116 q7-4 14 1" stroke={HAIR} strokeWidth="3.5" fill="none" strokeLinecap="round" />
    </g>
  );
}

function Woman() {
  return (
    <g>
      {/* ponytail */}
      <path d="M12 92 C78 70 112 128 70 214 C82 150 50 124 10 122Z" fill={HAIR} />
      {/* legs: black leggings with a lime stripe */}
      <path d="M-50 360 Q-52 450 -40 500 Q-40 545 -40 586 H-14 Q-14 545 -14 500 Q-8 440 -4 372Z" fill={INK} />
      <path d="M50 360 Q52 450 40 500 Q40 545 40 586 H14 Q14 545 14 500 Q8 440 4 372Z" fill={INK} />
      <path d="M-50 364 Q-52 450 -41 500 Q-40 545 -40 580 M50 364 Q52 450 41 500 Q40 545 40 580" stroke={LIME} strokeWidth="4" fill="none" strokeLinecap="round" />
      <Shoe x={-27} /><Shoe x={27} flip />
      {/* hips and waistband */}
      <path d="M-46 292 H46 L52 372 Q0 384 -52 372Z" fill={INK} />
      <path d="M-46 292 H46 V304 H-46Z" fill={LIME} />
      {/* arms raised, elbows out (shoulder press) */}
      <Limb pts={[[-50, 206], [-90, 236], [-92, 158]]} widths={[34, 30]} color={SKIN_F} />
      <Limb pts={[[50, 206], [90, 236], [92, 158]]} widths={[34, 30]} color={SKIN_F} />
      <path d="M-82 232 q-10-8-8-22 M82 232 q10-8 8-22" stroke={SKIN_F_D} strokeWidth="3" fill="none" opacity=".5" strokeLinecap="round" />
      <circle cx="-92" cy="150" r="16" fill={SKIN_F} /><circle cx="92" cy="150" r="16" fill={SKIN_F} />
      <Dumbbell x={-92} y={146} w={52} /><Dumbbell x={92} y={146} w={52} />
      {/* torso: skin midriff, lime sports top */}
      <path d="M-44 232 Q-50 262 -40 296 H40 Q50 262 44 232Z" fill={SKIN_F} />
      <path d="M0 262 V296 M-18 270 q18 8 36 0 M-16 286 q16 6 32 0" stroke={SKIN_F_D} strokeWidth="3" fill="none" opacity=".55" strokeLinecap="round" />
      <path d="M-50 206 Q-50 184 -26 182 H26 Q50 184 50 206 L44 252 Q0 266 -44 252Z" fill={LIME} />
      <path d="M-30 182 L0 214 L30 182" fill={SKIN_F} />
      <path d="M-44 252 Q0 266 44 252" stroke={INK} strokeOpacity=".35" strokeWidth="3" fill="none" />
      {/* head */}
      <rect x="-12" y="160" width="24" height="30" rx="10" fill={SKIN_F_D} />
      <ellipse cx="0" cy="128" rx="31" ry="37" fill={SKIN_F} />
      <path d="M-33 126 Q-35 80 0 78 Q35 80 33 126 Q22 100 0 100 Q-22 100 -33 126Z" fill={HAIR} />
      <path d="M-32 112 Q0 96 32 112 V122 Q0 106 -32 122Z" fill={LIME} />
      <circle cx="-11" cy="130" r="3.2" fill={INK} /><circle cx="11" cy="130" r="3.2" fill={INK} />
      <path d="M-18 121 q6-4 12-1 M6 120 q6-3 12 1" stroke={HAIR} strokeWidth="3" fill="none" strokeLinecap="round" />
      <path d="M-8 150 q8 7 16 0" stroke="#8a3f35" strokeWidth="3.4" fill="none" strokeLinecap="round" />
    </g>
  );
}

export default function HeroAthletes({ className = '' }) {
  return (
    <svg viewBox="0 0 640 640" className={className} role="img" aria-label="Illustration of a man doing a dumbbell curl and a woman doing a shoulder press">
      <defs>
        <radialGradient id="ath-halo" cx="50%" cy="46%" r="52%"><stop offset="0" stopColor={LIME} stopOpacity=".42" /><stop offset=".6" stopColor={LIME} stopOpacity=".12" /><stop offset="1" stopColor={LIME} stopOpacity="0" /></radialGradient>
        <linearGradient id="ath-floor" x1="0" x2="1"><stop offset="0" stopColor={LIME} stopOpacity="0" /><stop offset=".5" stopColor={LIME} stopOpacity=".55" /><stop offset="1" stopColor={LIME} stopOpacity="0" /></linearGradient>
      </defs>
      <circle cx="320" cy="320" r="300" fill="url(#ath-halo)" />
      <circle cx="320" cy="330" r="232" fill="none" stroke={LIME} strokeOpacity=".28" strokeWidth="2" strokeDasharray="3 9" />
      <rect x="40" y="610" width="560" height="4" rx="2" fill="url(#ath-floor)" />
      <ellipse cx="320" cy="616" rx="250" ry="14" fill="#000" opacity=".45" />
      <g transform="translate(14 0)"><Man /></g>
      <g transform="translate(488 31) scale(.95)"><Woman /></g>
    </svg>
  );
}

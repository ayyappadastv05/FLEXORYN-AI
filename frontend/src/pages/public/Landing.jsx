import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Check, Dumbbell, Flame, Menu, MessageCircle, TrendingUp, UserCog, Users, Wrench, X } from 'lucide-react';
import { Logo } from '../../layout/AppShell.jsx';
import ThemeToggle from '../../theme/ThemeToggle.jsx';
import { useAuth, homeFor } from '../../auth/AuthContext.jsx';
import { useFetch } from '../../hooks/useApi.js';
import { inr } from '../../lib/format.js';
import HeroAthletes from './HeroAthletes.jsx';

const NAV = [['Home', '#home'], ['Programs', '#programs'], ['Trainers', '#trainers'], ['Pricing', '#pricing']];

const ROLES = [
  { role: 'client', title: 'Members', icon: Dumbbell, text: 'Membership, workout plans, progress photos, nutrition and live machine status.', benefits: ['Plans built around your goal and limits', 'Know which machines are free before you walk over', 'Renew and pay online, with receipts'] },
  { role: 'trainer', title: 'Trainers', icon: Users, text: 'Assigned clients, plan approvals, AI workout suggestions and feedback.', benefits: ['See every assigned client in one place', 'Approve or edit each AI suggestion before it reaches a client', 'Swap in safe alternatives when a machine is down'] },
  { role: 'maintenance', title: 'Maintenance', icon: Wrench, text: 'Complaints, inspection, repair tasks, spare parts and the verification step.', benefits: ['Reports arrive with category, photo and a complaint ID', 'Risk scores explain exactly why a machine is flagged', 'Nothing returns to service without a second person checking it'] },
  { role: 'admin', title: 'Admin', icon: UserCog, text: 'Members, payments, equipment health, approvals and analytics.', benefits: ['Revenue, retention and downtime on live data', 'Approve large repair costs and offers', 'Audit log of every sensitive action'] },
];

const ABOUT = [
  { icon: Dumbbell, title: 'Plans made for you', text: 'Workouts built around your goal, level and schedule.' },
  { icon: MessageCircle, title: 'Your trainer, one tap away', text: 'Chat with your trainer and get feedback on every week.' },
  { icon: TrendingUp, title: 'See your progress', text: 'Track workouts, measurements and photos in one place.' },
];

/** Dark backdrop for the hero (stays dark in both themes): soft lime glow, faint grid. */
function HeroBackdrop() {
  return (
    <svg viewBox="0 0 800 420" className="absolute inset-0 h-full w-full" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <defs>
        <radialGradient id="hg1" cx="74%" cy="46%" r="55%"><stop offset="0" stopColor="#c3f400" stopOpacity=".26" /><stop offset="1" stopColor="#000" stopOpacity="0" /></radialGradient>
        <radialGradient id="hg2" cx="0%" cy="100%" r="50%"><stop offset="0" stopColor="#c3f400" stopOpacity=".10" /><stop offset="1" stopColor="#000" stopOpacity="0" /></radialGradient>
      </defs>
      <rect width="800" height="420" fill="#060606" /><rect width="800" height="420" fill="url(#hg1)" /><rect width="800" height="420" fill="url(#hg2)" />
      {[...Array(9)].map((_, i) => <rect key={`h${i}`} x="0" y={20 + i * 48} width="800" height="1" fill="#fff" opacity=".04" />)}
      {[...Array(17)].map((_, i) => <rect key={`v${i}`} x={20 + i * 48} y="0" width="1" height="420" fill="#fff" opacity=".03" />)}
    </svg>
  );
}

/** Small glass card floating beside the athletes. */
function Chip({ icon: Icon, label, value, className = '' }) {
  return (
    <div className={`absolute flex items-center gap-3 rounded-2xl border border-white/10 bg-black/65 px-3.5 py-2.5 shadow-[0_18px_40px_-18px_rgba(0,0,0,0.9)] backdrop-blur ${className}`}>
      <span className="flex h-9 w-9 items-center justify-center rounded-full bg-brand-500 text-black"><Icon className="h-[18px] w-[18px]" /></span>
      <span><span className="block text-[10px] font-bold uppercase tracking-wider text-[#bcbcbc]">{label}</span><span className="h-display block text-lg leading-tight text-white">{value}</span></span>
    </div>
  );
}

/** The hero figure: the interactive 3D Flexoryn athlete (public/models/flexoryn-hero.glb). The viewer library loads lazily so it never delays the first paint,
 *  and if the model or WebGL is unavailable the original drawing is shown instead, so the hero is never empty. */
function People() {
  const [state, setState] = useState('loading'); // loading | ready | failed
  const viewer = useRef(null);
  // A little closer on phones so the athletes fill the frame; the desktop framing is unchanged.
  const [dist] = useState(() => (typeof window !== 'undefined' && window.matchMedia('(max-width: 639px)').matches ? '80%' : '90%'));

  useEffect(() => {
    let alive = true;
    import('@google/model-viewer').catch(() => alive && setState('failed'));
    return () => { alive = false; };
  }, []);

  useEffect(() => {
    const el = viewer.current;
    if (!el) return undefined;
    const ok = () => setState('ready');
    const bad = () => setState('failed');
    el.addEventListener('load', ok);
    el.addEventListener('error', bad);
    return () => { el.removeEventListener('load', ok); el.removeEventListener('error', bad); };
  }, [state === 'failed']);

  // Scrolling drives the workout: the man squats and the woman presses her dumbbells, one full rep every REP_PX of scroll.
  // The motion is a baked "rep" animation inside the model that we scrub by hand; it is skipped for people who prefer reduced motion.
  useEffect(() => {
    const el = viewer.current;
    if (state !== 'ready' || !el || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return undefined;
    const REP_PX = 420;
    let raf = 0, shown = 0;
    const target = () => 0.5 - 0.5 * Math.cos((window.scrollY / REP_PX) * Math.PI * 2);   // 0 -> 1 -> 0 as you scroll
    const tick = () => {
      const goal = target();
      shown += (goal - shown) * 0.18;                                                      // ease so the movement stays smooth
      el.currentTime = shown;
      raf = Math.abs(goal - shown) > 0.002 ? requestAnimationFrame(tick) : 0;
    };
    const onScroll = () => { if (!raf) raf = requestAnimationFrame(tick); };
    el.animationName = 'rep';
    el.pause();
    el.currentTime = 0;
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
    return () => { window.removeEventListener('scroll', onScroll); cancelAnimationFrame(raf); };
  }, [state]);

  return (
    <div className="relative mx-auto flex aspect-square w-full max-w-[520px] items-center justify-center lg:max-w-none">
      {state === 'failed' ? (
        <HeroAthletes className="h-full w-full" />
      ) : (
        <model-viewer
          ref={viewer}
          src="/models/flexoryn-hero.glb"
          alt="Interactive 3D model of the Flexoryn gym athlete. Drag to turn it."
          camera-controls
          disable-zoom
          auto-rotate
          auto-rotate-delay="1500"
          rotation-per-second="20deg"
          camera-orbit={`0deg 82deg ${dist}`}
          min-camera-orbit={`auto 60deg ${dist}`}
          max-camera-orbit={`auto 100deg ${dist}`}
          shadow-intensity="0"
          exposure="1"
          interaction-prompt="none"
          loading="eager"
          reveal="auto"
          style={{ width: '100%', height: '100%', minHeight: '320px', backgroundColor: 'transparent', '--poster-color': 'transparent', touchAction: 'pan-y' }}
          className="h-full w-full"
        />
      )}
      {state === 'loading' && <span className="pointer-events-none absolute inset-0 flex items-center justify-center text-[11px] font-bold uppercase tracking-[0.25em] text-brand-300/70">Loading 3D…</span>}
      <Chip icon={Dumbbell} label="Today" value="Chest and triceps" className="absolute left-0 top-0 hidden sm:flex" />
      <Chip icon={Flame} label="Streak" value="12 days" className="absolute right-0 top-[3%] hidden lg:flex" />
    </div>
  );
}

function Hero({ user }) {
  const [bg, setBg] = useState(true);
  return (
    <section id="home" className="mx-auto max-w-7xl px-4 pt-2 lg:px-8">
      <div className="lime-frame relative overflow-hidden bg-black">
        <HeroBackdrop />
        {bg && <img src="/hero.jpg" alt="" className="absolute inset-0 h-full w-full object-cover opacity-40" onError={() => setBg(false)} />}
        <p className="outline-text h-display pointer-events-none absolute -bottom-10 -left-4 hidden text-[11rem] opacity-60 leading-none lg:block" aria-hidden="true">FLEXORYN</p>
        <div className="relative grid items-center gap-2 px-6 pb-8 pt-10 sm:px-10 lg:grid-cols-[1.05fr_1fr] lg:gap-6 lg:px-14 lg:pb-6 lg:pt-14">
          <div>
            <p className="inline-flex items-center gap-2 rounded-full border border-brand-500/40 bg-brand-500/10 px-3.5 py-1.5 text-[11px] font-bold uppercase tracking-[0.18em] text-brand-300"><span className="h-1.5 w-1.5 animate-pulse rounded-full bg-brand-400" />Smart gym app</p>
            <h1 className="h-display mt-5 text-5xl leading-[0.95] text-white sm:text-7xl xl:text-[5.6rem]">Train smart.<br /><span className="text-brand-400">Get</span> stronger.</h1>
            <p className="mt-5 max-w-lg text-base leading-relaxed text-[#d4d4d4]">Workout plans, progress tracking and your trainer, all in one app.</p>
            <div className="mt-7 flex flex-wrap gap-3">
              <Link to={user ? homeFor(user.role) : '/register'} className="btn bg-brand-500 pr-2 text-black hover:bg-brand-400">{user ? 'OPEN MY DASHBOARD' : 'GET STARTED NOW'}<span className="arrow-dot"><ArrowRight className="h-4 w-4" /></span></Link>
              <a href="#pricing" className="btn border border-white/20 bg-white/5 text-white hover:border-brand-500/70">VIEW PRICING</a>
            </div>
          </div>
          <People />
        </div>
      </div>
    </section>
  );
}

function Pricing() {
  const q = useFetch('/api/public/plans/');
  const plans = q.data || [];
  if (!plans.length) return null;
  return (
    <section id="pricing" className="mx-auto mt-28 max-w-7xl scroll-mt-6 px-4 lg:px-8">
      <p className="text-center text-xs font-bold uppercase tracking-[0.3em] text-lime-400">Pricing</p>
      <h2 className="h-display mt-2 text-center text-4xl text-ink-100 sm:text-5xl">Pick the plan that fits your pace</h2>
      <div className="mt-10 grid gap-5 md:grid-cols-2 lg:grid-cols-4">
        {plans.map((p) => (
          <div key={p.id} className={`card flex flex-col p-6 ${p.is_featured ? 'border-brand-500/80 shadow-glow' : ''}`}>
            {p.is_featured && <span className="mb-3 w-fit rounded-full bg-brand-500 px-3 py-0.5 text-[11px] font-extrabold uppercase tracking-wider text-black">Most popular</span>}
            <h3 className="h-display text-2xl text-ink-100">{p.name}</h3>
            <p className="mt-3"><span className="h-display text-4xl text-lime-400">{inr(p.price)}</span><span className="ml-1 text-sm text-ink-400">/ {p.duration_days} days</span></p>
            {p.description && <p className="mt-2 text-sm text-ink-400">{p.description}</p>}
            <ul className="mt-4 flex-1 space-y-2 text-sm text-ink-200">{(p.features || []).map((f) => <li key={f} className="flex gap-2"><Check className="mt-0.5 h-4 w-4 shrink-0 text-lime-400" />{f}</li>)}</ul>
            <Link to="/register" className="btn mt-6 bg-brand-500 pr-2 text-black hover:bg-brand-400">JOIN NOW<span className="arrow-dot"><ArrowRight className="h-4 w-4" /></span></Link>
          </div>
        ))}
      </div>
    </section>
  );
}

export default function Landing() {
  const { user } = useAuth();
  const [menu, setMenu] = useState(false);
  return (
    <div className="min-h-screen">
      <header className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-5 lg:px-8">
        <Logo />
        <nav className="hidden items-center gap-8 text-sm font-semibold text-ink-300 md:flex" aria-label="Main">
          {NAV.map(([l, h], i) => <a key={l} href={h} className={`transition hover:text-lime-400 ${i === 0 ? 'text-lime-400 underline underline-offset-8' : ''}`}>{l}</a>)}
        </nav>
        <div className="flex items-center gap-2">
          <ThemeToggle />
          {!user && <Link to="/login" className="btn hidden text-ink-200 hover:text-lime-400 sm:inline-flex">Sign in</Link>}
          <a href="#contact" className="btn hidden border border-brand-500 bg-brand-500 pr-2 text-black hover:bg-brand-400 sm:inline-flex">CONTACT US<span className="arrow-dot"><ArrowRight className="h-4 w-4" /></span></a>
          <button className="btn border border-navy-500 p-2.5 text-ink-100 md:hidden" aria-label="Menu" aria-expanded={menu} onClick={() => setMenu((m) => !m)}>{menu ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}</button>
        </div>
      </header>
      {menu && (
        <div className="mx-4 mb-4 rounded-3xl border border-navy-600 bg-navy-800 p-4 md:hidden">
          {NAV.map(([l, h]) => <a key={l} href={h} onClick={() => setMenu(false)} className="block rounded-xl px-3 py-2.5 font-semibold text-ink-200 hover:bg-navy-700">{l}</a>)}
          <div className="mt-2 flex gap-2"><Link to="/login" className="btn flex-1 border border-navy-500 text-ink-100">Sign in</Link><a href="#contact" onClick={() => setMenu(false)} className="btn flex-1 bg-brand-500 text-black">Contact us</a></div>
        </div>
      )}

      <Hero user={user} />

      <section className="mx-auto mt-8 max-w-7xl px-4 lg:px-8" aria-label="About Flexoryn AI">
        <div className="text-center">
          <h2 className="h-display mx-auto max-w-3xl text-3xl text-ink-100 sm:text-4xl">Everything your gym needs, in one app</h2>
          <p className="mx-auto mt-3 max-w-xl text-ink-400">Flexoryn AI connects members, trainers and gym staff. Suggestions from the AI are always approved by a person.</p>
        </div>
        <div className="mt-8 grid gap-4 md:grid-cols-3">
          {ABOUT.map((i) => (
            <div key={i.title} className="card flex items-start gap-4 p-6"><span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-brand-500 text-black"><i.icon className="h-5 w-5" /></span><div><h3 className="h-display text-xl text-ink-100">{i.title}</h3><p className="mt-1 text-sm text-ink-400">{i.text}</p></div></div>
          ))}
        </div>
      </section>

      <section id="programs" className="mx-auto mt-28 max-w-7xl scroll-mt-6 px-4 lg:px-8">
        <p className="text-center text-xs font-bold uppercase tracking-[0.3em] text-lime-400">Programs</p>
        <h2 className="h-display mt-2 text-center text-4xl text-ink-100 sm:text-5xl">Choose your portal</h2>
        <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {ROLES.map((r) => (
            <Link key={r.role} to={`/login?portal=${r.role}`} className="card group flex flex-col p-6 transition hover:-translate-y-1 hover:border-brand-500/80 hover:shadow-glow">
              <span className="mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-brand-500/15 text-lime-400 transition group-hover:bg-brand-500 group-hover:text-black"><r.icon className="h-6 w-6" /></span>
              <h3 className="h-display text-2xl text-ink-100">{r.title}</h3>
              <p className="mt-2 text-sm text-ink-400">{r.text}</p>
              <ul className="mt-4 flex-1 space-y-2 text-sm text-ink-300">{r.benefits.map((b) => <li key={b} className="flex gap-2"><Check className="mt-0.5 h-4 w-4 shrink-0 text-lime-400" />{b}</li>)}</ul>
              <span className="mt-5 inline-flex items-center gap-2 text-sm font-bold text-lime-400">ENTER PORTAL <ArrowRight className="h-4 w-4 transition group-hover:translate-x-1" /></span>
            </Link>
          ))}
        </div>
      </section>

      <section id="trainers" className="mx-auto mt-28 max-w-7xl scroll-mt-6 px-4 lg:px-8">
        <div className="grid items-center gap-8 rounded-[2rem] border border-navy-600/80 bg-navy-800/70 p-8 lg:grid-cols-2 lg:p-12">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.3em] text-lime-400">Trainers</p>
            <h2 className="h-display mt-2 text-4xl text-ink-100 sm:text-5xl">Coaching made simple</h2>
            <p className="mt-4 text-ink-400">See every client, their plan and their progress in one place, and stay in touch by chat.</p>
            <Link to="/login?portal=trainer" className="btn mt-6 bg-brand-500 pr-2 text-black hover:bg-brand-400">TRAINER PORTAL<span className="arrow-dot"><ArrowRight className="h-4 w-4" /></span></Link>
          </div>
          <ul className="space-y-3 text-sm text-ink-200">
            {['Every assigned client in one view', 'Approve or edit each AI workout suggestion', 'Chat with clients and track their progress'].map((t) => <li key={t} className="flex gap-3 rounded-2xl border border-navy-600/80 bg-navy-900/70 p-4"><Check className="mt-0.5 h-4 w-4 shrink-0 text-lime-400" />{t}</li>)}
          </ul>
        </div>
      </section>

      <Pricing />

      <section id="contact" className="mx-auto mt-28 max-w-7xl scroll-mt-6 px-4 lg:px-8">
        <div className="lime-frame relative overflow-hidden bg-black">
          <HeroBackdrop />
          <div className="relative grid items-center gap-2 px-6 py-10 sm:px-12 lg:grid-cols-[1.1fr_0.9fr] lg:py-6">
            <div>
              <h2 className="h-display text-4xl text-white sm:text-6xl">Ready to move?</h2>
              <p className="mt-3 max-w-xl text-[#d4d4d4]">Join as a member, or ask the front desk about a tour. Staff accounts are created by the gym admin.</p>
              <div className="mt-6 flex flex-wrap gap-3">
                <Link to="/register" className="btn bg-brand-500 pr-2 text-black hover:bg-brand-400">JOIN AS A MEMBER<span className="arrow-dot"><ArrowRight className="h-4 w-4" /></span></Link>
                <Link to="/login" className="btn border border-white/20 bg-white/5 text-white hover:border-brand-500/70">SIGN IN</Link>
              </div>
            </div>

          </div>
        </div>
      </section>

      <footer className="mx-auto mt-20 max-w-7xl border-t border-navy-600/60 px-4 py-8 text-center text-xs text-ink-500 lg:px-8">Flexoryn AI - smart fitness management with QR-based equipment maintenance. AI output is advisory and never replaces a trainer, technician or doctor.</footer>
    </div>
  );
}

import { animate, motion, useInView, useMotionValue, useMotionValueEvent, useReducedMotion, useTransform } from 'motion/react'
import { useContext, useEffect, useRef, useState, type RefObject } from 'react'
import { ScrollerCtx } from './Structure'
import { AthleteClip } from './AthleteClip'
import { sectionClass } from './Features'

/* "What's ahead": a concept preview of athlete-vs-elite route benchmarking.
   Every number here is generated from a small kinematic model for this animation. None of it is measured from
   a real player or from video, and custom upload analysis is not a shipped feature. */

type Pt = [number, number]
const ease = [0.22, 1, 0.36, 1] as const
const MPH = 2.04545 // yards per second to miles per hour
const YOU = 'oklch(0.8 0.14 75)'
const ELITE = 'var(--stage-accent)'
const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v))

function chaikin(p: Pt[], n: number) {
  for (let k = 0; k < n; k++) {
    const o: Pt[] = [p[0]]
    for (let i = 0; i < p.length - 1; i++) {
      const a = p[i], b = p[i + 1]
      o.push([.75 * a[0] + .25 * b[0], .75 * a[1] + .25 * b[1]], [.25 * a[0] + .75 * b[0], .25 * a[1] + .75 * b[1]])
    }
    o.push(p[p.length - 1]); p = o
  }
  return p
}
function cumulative(p: Pt[]) { const c = [0]; for (let i = 1; i < p.length; i++) c.push(c[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1])); return c }
function pointAt(p: Pt[], c: number[], s: number): Pt {
  s = Math.min(s, c[c.length - 1]); let i = 1
  while (i < c.length - 1 && c[i] < s) i++
  const k = (s - c[i - 1]) / Math.max(1e-9, c[i] - c[i - 1])
  return [p[i - 1][0] + k * (p[i][0] - p[i - 1][0]), p[i - 1][1] + k * (p[i][1] - p[i - 1][1])]
}

const DT = 0.03, N = 81
interface Run { pos: Pt[]; v: number[]; a: number[]; atBreak: (number | null)[]; top: number[]; peak: number[] }
function simulate(path: Pt[], vmax: number, tau: number, dip: number, sb: number): Run {
  const c = cumulative(path), v: number[] = [], s: number[] = [], pos: Pt[] = []
  let d = 0
  for (let i = 0; i < N; i++) {
    const sp = vmax * (1 - Math.exp(-(i * DT) / tau)) * (1 - dip * Math.exp(-(((d - sb) / 1.1) ** 2)))
    v.push(sp); s.push(d); pos.push(pointAt(path, c, d)); d += sp * DT
  }
  const raw = v.map((x, i) => (i ? x - v[i - 1] : v[1] - v[0]) / DT)
  const a = raw.map((_, i) => { let t = 0, n = 0; for (let k = i - 2; k <= i + 2; k++) if (k >= 0 && k < N) { t += raw[k]; n++ } return t / n })
  let lo: number | null = null
  const atBreak = v.map((x, i) => { if (Math.abs(s[i] - sb) < 1.1) lo = lo === null ? x : Math.min(lo, x); return s[i] > sb + 1.1 || Math.abs(s[i] - sb) < 1.1 ? lo : null })
  let tp = 0, pk = -99
  const top = v.map(x => (tp = Math.max(tp, x))), peak = a.map(x => (pk = Math.max(pk, x)))
  return { pos, v, a, atBreak, top, peak }
}
// Two athletes run the same short speed out, the route type in the sample clip: a stem straight upfield, then a hard
// break toward the sideline. The elite run is faster, holds its speed through the break and cuts sharper.
const ELITE_PATH = chaikin([[4, 0], [4, 5.2], [5.4, 5.9], [15.4, 6.9]], 1)
const YOU_PATH = chaikin([[6.5, 0], [6.5, 5.8], [15.4, 8.6]], 3)
const MODEL = { elite: simulate(ELITE_PATH, 9.4, 0.85, 0.12, 5.3), you: simulate(YOU_PATH, 7.0, 1.1, 0.34, 6.2) }
const AMIN = Math.min(...MODEL.elite.a, ...MODEL.you.a), AMAX = Math.max(...MODEL.elite.a, ...MODEL.you.a)

const FW = 16, FH = 10, K = 40
const X = (x: number) => (FW - x) * K, // mirrored: the sideline is on the left, matching the clip's break direction
   Y = (y: number) => (FH - y) * K
const poly = (pts: Pt[]) => pts.map(p => `${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join(' ')

function Words({ text, className = '', delay = 0 }: { text: string; className?: string; delay?: number }) {
  const root = useContext(ScrollerCtx), ref = useRef<HTMLSpanElement>(null), reduce = useReducedMotion()
  const seen = useInView(ref, { root: root ?? undefined, once: true, amount: 0.6 })
  return (
    <span ref={ref} className={className} aria-label={text}>
      {text.split(' ').map((w, i) => (
        <span key={i} aria-hidden className="mr-[0.22em] inline-block overflow-hidden pb-[0.1em] align-bottom">
          <motion.span className="inline-block" initial={{ y: reduce ? 0 : '110%' }} animate={{ y: seen || reduce ? 0 : '110%' }} transition={{ duration: 0.85, ease, delay: delay + i * 0.06 }}>{w}</motion.span>
        </span>
      ))}
    </span>
  )
}

const STEPS = [
  ['Upload', 'Drop in your game or practice film.'],
  ['Analyze', 'Find the athlete, follow the movement, extract the route.'],
  ['Benchmark', 'Overlay the route on an elite receiver and compare the numbers as the play unfolds.'],
] as const
const PHASES = ['Reading the clip', 'Finding people in frame', 'Following the athlete', 'Extracting the route']

function Field({ i, show }: { i: number; show: boolean }) {
  const e = MODEL.elite.pos, y = MODEL.you.pos, gap = Math.hypot(e[i][0] - y[i][0], e[i][1] - y[i][1])
  const mx = (X(e[i][0]) + X(y[i][0])) / 2, my = (Y(e[i][1]) + Y(y[i][1])) / 2
  return (
    <svg viewBox={`-30 -14 ${FW * K + 90} ${FH * K + 36}`} className="h-full w-full" role="img" aria-label="Illustrative top-down field: an amateur athlete and an elite receiver run the same speed out route, with the gap between them updating as they run">
      <rect x={0} y={0} width={FW * K} height={FH * K} fill="none" stroke="var(--stage-line)" strokeDasharray="2 5" />
      <line x1={0} x2={0} y1={0} y2={FH * K} stroke="var(--stage-fg)" strokeWidth="2" opacity=".8" />
      <text x={8} y={16} fontSize="12" fill="var(--stage-mute)">Sideline</text>
      {Array.from({ length: 3 }, (_, k) => k * 5).map(yd => (
        <g key={yd}>
          <line x1={0} x2={FW * K} y1={Y(yd)} y2={Y(yd)} stroke="var(--stage-line)" strokeWidth={yd === 0 ? 2 : 1} opacity={yd === 0 ? 1 : 0.7} />
          <text x={FW * K + 10} y={Y(yd) + 4} fontSize="11" fill="var(--stage-mute)" opacity=".8">{yd === 0 ? 'Line of scrimmage' : `${yd} yd`}</text>
        </g>
      ))}
      {[...Array(FW + 1)].map((_, k) => k % 1 === 0 && <line key={k} x1={X(k)} x2={X(k)} y1={Y(0)} y2={Y(0) - (k % 5 === 0 ? 8 : 4)} stroke="var(--stage-line)" />)}
      <motion.g initial={false} animate={{ opacity: show ? 1 : 0 }} transition={{ duration: 0.6, ease }}>
        <polyline points={poly(MODEL.elite.pos)} fill="none" stroke={ELITE} strokeWidth="1.5" strokeDasharray="3 6" opacity=".3" />
        <polyline points={poly(MODEL.you.pos)} fill="none" stroke={YOU} strokeWidth="1.5" strokeDasharray="3 6" opacity=".3" />
        <polyline points={poly(MODEL.elite.pos.slice(0, i + 1))} fill="none" stroke={ELITE} strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" />
        <polyline points={poly(MODEL.you.pos.slice(0, i + 1))} fill="none" stroke={YOU} strokeWidth="3.5" strokeLinecap="round" strokeLinejoin="round" />
        {i > 2 && <line x1={X(e[i][0])} y1={Y(e[i][1])} x2={X(y[i][0])} y2={Y(y[i][1])} stroke="var(--stage-fg)" strokeWidth="1" strokeDasharray="2 4" opacity=".7" />}
        {i > 2 && <text x={mx + 8} y={my - 6} fontSize="13" fill="var(--stage-fg)" className="num">{gap.toFixed(1)} yd</text>}
        <circle cx={X(e[i][0])} cy={Y(e[i][1])} r="8" fill={ELITE} />
        <circle cx={X(y[i][0])} cy={Y(y[i][1])} r="8" fill={YOU} />
      </motion.g>
    </svg>
  )
}

function AccelChart({ i, show }: { i: number; show: boolean }) {
  const W = 400, H = 140, px = 28, py = 24
  const tx = (k: number) => px + (k / (N - 1)) * (W - px - 8)
  const ty = (v: number) => py + (1 - (v - AMIN) / (AMAX - AMIN)) * (H - py - 22)
  const line = (a: number[]) => a.slice(0, i + 1).map((v, k) => `${tx(k).toFixed(1)},${ty(v).toFixed(1)}`).join(' ')
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Illustrative acceleration over 2.4 seconds for both receivers">
      <line x1={px} x2={W - 8} y1={ty(0)} y2={ty(0)} stroke="var(--stage-line)" />
      <line x1={px} x2={px} y1={py} y2={H - 22} stroke="var(--stage-line)" />
      <text x={px} y={H - 6} fontSize="10" fill="var(--stage-mute)">0 s</text>
      <text x={W - 8} y={H - 6} fontSize="10" fill="var(--stage-mute)" textAnchor="end">{((N - 1) * DT).toFixed(1)} s</text>
      <text x={px} y={12} fontSize="10" fill="var(--stage-mute)">acceleration, yd/s²</text>
      <g style={{ opacity: show ? 1 : 0, transition: 'opacity .6s' }}>
        <polyline points={line(MODEL.elite.a)} fill="none" stroke={ELITE} strokeWidth="2" strokeLinejoin="round" />
        <polyline points={line(MODEL.you.a)} fill="none" stroke={YOU} strokeWidth="2" strokeLinejoin="round" />
        <line x1={tx(i)} x2={tx(i)} y1={py} y2={H - 22} stroke="var(--stage-fg)" strokeWidth="1" opacity=".35" />
        <circle cx={tx(i)} cy={ty(MODEL.elite.a[i])} r="3.5" fill={ELITE} />
        <circle cx={tx(i)} cy={ty(MODEL.you.a[i])} r="3.5" fill={YOU} />
      </g>
    </svg>
  )
}

function Readouts({ i, show }: { i: number; show: boolean }) {
  const { elite: e, you: y } = MODEL
  const f = (v: number | null, d = 1) => (v === null ? '—' : v.toFixed(d))
  const gap = Math.hypot(e.pos[i][0] - y.pos[i][0], e.pos[i][1] - y.pos[i][1])
  const rows: [string, string, string][] = [
    ['Top speed, mph', f(y.top[i] * MPH), f(e.top[i] * MPH)],
    ['Peak acceleration, yd/s²', f(y.peak[i]), f(e.peak[i])],
    ['Speed through the break, mph', f(y.atBreak[i] === null ? null : y.atBreak[i]! * MPH), f(e.atBreak[i] === null ? null : e.atBreak[i]! * MPH)],
    ['Gap between the two, yd', f(i > 2 ? gap : null), ''],
  ]
  return (
    <table className="w-full border-collapse text-sm" style={{ opacity: show ? 1 : 0, transition: 'opacity .6s' }}>
      <thead>
        <tr className="text-left text-xs" style={{ color: 'var(--stage-mute)' }}>
          <th className="pb-2 font-normal" />
          <th className="w-24 pb-2 text-right font-medium" style={{ color: YOU }}>You</th>
          <th className="w-24 pb-2 text-right font-medium" style={{ color: ELITE }}>Elite receiver</th>
        </tr>
      </thead>
      <tbody>
        {rows.map(([label, a, b]) => (
          <tr key={label} className="border-t" style={{ borderColor: 'var(--stage-line)' }}>
            <td className="py-2.5 pr-3" style={{ color: 'var(--stage-mute)' }}>{label}</td>
            <td className="num py-2.5 text-right text-base">{a}</td>
            <td className="num py-2.5 text-right text-base">{b}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function UploadPanel({ phase, pct }: { phase: number; pct: ReturnType<typeof useTransform<number, string>> }) {
  return (
    <div className="pointer-events-auto w-[min(34rem,88%)]">
      <div className="relative border border-dashed" style={{ borderColor: 'var(--stage-mute)' }}>
        <AthleteClip level={phase >= 2 ? 2 : phase >= 1 ? 1 : 0} dim={phase === 0} />
        <div className="pointer-events-none absolute inset-0 grid place-items-center text-center transition-opacity duration-700" style={{ opacity: phase === 0 ? 1 : 0 }}>
          <div>
            <svg className="mx-auto" width="36" height="36" viewBox="0 0 40 40" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden><path d="M20 30V10M12 18l8-8 8 8M8 32h24" /></svg>
            <p className="mt-3 text-xl font-medium tracking-tight">Drop your game or practice film</p>
            <p className="mt-1 text-sm" style={{ color: 'var(--stage-mute)' }}>MP4 or MOV, one route per clip</p>
          </div>
        </div>
      </div>
      <div className="mt-5 flex items-baseline justify-between gap-4 text-sm"><span className="num">speed_out_practice.mp4</span><motion.span className="num" style={{ color: 'var(--stage-mute)' }}>{pct}</motion.span></div>
      <div className="mt-2 h-px" style={{ background: 'var(--stage-line)' }}><motion.div className="h-px origin-left" style={{ background: 'var(--stage-fg)', scaleX: useTransform(pct, (s) => parseInt(s) / 100) }} /></div>
      <ul className="mt-5 grid gap-1.5 text-sm" aria-live="off">
        {PHASES.map((t, k) => <li key={t} className="flex gap-3" style={{ color: phase > k ? 'var(--stage-fg)' : 'var(--stage-mute)', opacity: phase >= k ? 1 : 0.35 }}><span className="w-4">{phase > k ? '✓' : phase === k ? '…' : ''}</span>{t}</li>)}
      </ul>
      <p className="mt-4 text-xs leading-relaxed" style={{ color: 'var(--stage-mute)' }}>Sample clip: a regular phone-style training video of a non-professional athlete (<a className="underline" href="https://www.youtube.com/watch?v=k3G12bIqbus" target="_blank" rel="noreferrer">The Drill Factory</a>). Boxes and trail are real model output on this clip, a general-purpose person detector with camera-motion-compensated tracking. No speed or route numbers are computed from it.</p>
    </div>
  )
}

export function WhatsAhead({ scroller }: { scroller: RefObject<HTMLDivElement | null> }) {
  const reduce = useReducedMotion(), section = useRef<HTMLDivElement>(null), stage = useRef<HTMLDivElement>(null)
  const [compact, setCompact] = useState(() => window.innerWidth < 768)
  useEffect(() => { const mq = window.matchMedia('(max-width: 767px)'); const u = () => setCompact(mq.matches); mq.addEventListener('change', u); return () => mq.removeEventListener('change', u) }, [])
  const manual = !!reduce || compact
  const p = useMotionValue(reduce ? 1 : 0)
  // Progress is measured from the section's live position on every scroll event, so layout shifts above it cannot desync the choreography.
  useEffect(() => {
    const sc = scroller.current, el = section.current; if (!sc || !el || manual) return
    const onScroll = () => { const r = el.getBoundingClientRect(), nav = 56; p.set(clamp(-(r.top - nav) / Math.max(1, r.height - (sc.clientHeight - nav)))) }
    onScroll(); sc.addEventListener('scroll', onScroll, { passive: true }); window.addEventListener('resize', onScroll)
    return () => { sc.removeEventListener('scroll', onScroll); window.removeEventListener('resize', onScroll) }
  }, [scroller, manual, p])
  const seen = useInView(stage, { root: scroller, once: true, amount: 0.35 })
  useEffect(() => {
    if (reduce) { p.set(1); return }
    if (!manual || !seen) return
    const c = animate(p, 1, { duration: 12, ease: 'linear' }); return () => c.stop()
  }, [manual, seen, reduce, p])

  const [i, setI] = useState(reduce ? N - 1 : 0), [step, setStep] = useState(reduce ? 2 : 0), [phase, setPhase] = useState(0), [show, setShow] = useState(!!reduce)
  const sync = (v: number) => {
    setI(Math.round(clamp((v - 0.38) / 0.52) * (N - 1)))
    setStep(v < 0.3 ? 0 : v < 0.58 ? 1 : 2)
    setPhase(v < 0.12 ? 0 : v < 0.18 ? 1 : v < 0.24 ? 2 : 3)
    setShow(v > 0.34)
  }
  useMotionValueEvent(p, 'change', sync)
  const pct = useTransform(p, (v) => `${Math.round(clamp((v - 0.02) / 0.1) * 100)}%`)
  const upOpacity = useTransform(p, [0.3, 0.37], [1, 0]), upY = useTransform(p, [0.3, 0.37], [0, -28]), upScale = useTransform(p, [0.3, 0.37], [1, 0.96])
  const uiOpacity = useTransform(p, [0.31, 0.4], [0, 1])
  const bar = useTransform(p, [0, 1], [0, 1])

  return (
    <section id="whats-ahead" className="scroll-mt-[98px] md:scroll-mt-14" aria-label="What's ahead">
      <div className={`${sectionClass} grid items-end gap-x-16 gap-y-8 border-t border-line lg:grid-cols-[minmax(0,8fr)_minmax(0,5fr)]`}>
        <div>
          <p className="text-sm font-medium tracking-wide text-accent">THE FUTURE OF ROUTEVISION</p>
          <h2 className="display mt-6 text-[clamp(2.5rem,5.6vw,5.6rem)]"><Words text="You don't have to play on Sundays to train like it." /></h2>
        </div>
        <motion.p className="max-w-[46ch] leading-relaxed text-mute" initial={reduce ? false : { opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ root: scroller, once: true, amount: 0.5 }} transition={{ duration: 0.8, ease, delay: 0.3 }}>
          Imagine uploading your own game or practice footage and seeing how your performance stacks up against the world’s best receivers. From your first step off the line to the separation you create at the break, understand what sets elite athletes apart and where you can close the gap.
        </motion.p>
      </div>

      <div ref={section} style={{ height: manual ? 'auto' : '380vh' }}>
        <div ref={stage} className={`${manual ? '' : 'sticky top-14 h-[calc(100svh-3.5rem)]'} overflow-hidden`} style={{ background: 'var(--stage)', color: 'var(--stage-fg)' }}>
          <div className={`relative mx-auto flex max-w-[1440px] flex-col px-[clamp(20px,4vw,56px)] py-5 ${manual ? 'min-h-[44rem]' : 'h-full'}`}>
            <div className="flex flex-wrap items-center justify-between gap-x-8 gap-y-2 text-sm">
              <ol className="flex gap-6" aria-label="How it would work">
                {STEPS.map(([t], k) => <li key={t} className="num flex gap-2 transition-opacity duration-500" style={{ opacity: step === k ? 1 : 0.4 }} aria-current={step === k ? 'step' : undefined}><span style={{ color: step === k ? 'var(--stage-accent)' : undefined }}>0{k + 1}</span>{t}</li>)}
              </ol>
              <p className="text-xs" style={{ color: 'var(--stage-mute)' }}>Concept preview. Illustrative data, not a measured result, and not yet available.</p>
            </div>
            <div className="mt-3 h-px" style={{ background: 'var(--stage-line)' }}><motion.div className="h-px origin-left" style={{ background: 'var(--stage-accent)', scaleX: bar }} /></div>

            <div className="relative mt-4 grid min-h-0 flex-1 items-center gap-x-12 gap-y-6 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
              <motion.div className="mx-auto h-full max-h-[34rem] min-h-[18rem] w-full" style={{ opacity: uiOpacity }}><Field i={i} show={show} /></motion.div>
              <motion.div className="grid gap-5" style={{ opacity: uiOpacity }}>
                <div className="flex items-center gap-5 text-sm">
                  <span className="flex items-center gap-2"><i className="block size-2.5 rounded-full" style={{ background: YOU }} />You, practice film</span>
                  <span className="flex items-center gap-2"><i className="block size-2.5 rounded-full" style={{ background: ELITE }} />Elite receiver, same speed out</span>
                </div>
                <AccelChart i={i} show={show} />
                <Readouts i={i} show={show} />
              </motion.div>
              <motion.div className="pointer-events-none absolute inset-0 grid place-items-center" style={{ opacity: upOpacity, y: upY, scale: upScale }}>
                <UploadPanel phase={phase} pct={pct} />
              </motion.div>
            </div>

            <div className="mt-4 flex min-h-[3.5rem] items-end justify-between gap-6">
              <motion.p key={step} className="max-w-[52ch] text-[clamp(1.1rem,1.7vw,1.6rem)] font-medium leading-snug tracking-tight" initial={reduce ? false : { opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5, ease }}>
                {STEPS[step][1]}
              </motion.p>
            </div>
          </div>
        </div>
      </div>

      <div className={`${sectionClass} text-center`}>
        <p className="display text-[clamp(2.4rem,7vw,6rem)]"><Words text="Elite insights." /><br /><Words text="For every athlete." delay={0.25} /></p>
        <p className="mx-auto mt-10 max-w-[70ch] text-xs leading-relaxed text-dim">Concept preview. Uploading your own film and comparing it with elite receivers is a planned capability, not something RouteVision does today. The two routes, speeds, accelerations and gaps above come from a simple motion model written for this animation. They are illustrative, not measurements of any real athlete.</p>
      </div>
    </section>
  )
}

import { animate, motion, useInView, useReducedMotion } from 'motion/react'
import { createContext, useContext, useEffect, useRef, useState, type ReactNode, type RefObject } from 'react'
import { useEvaluation } from './data'

/* Page structure: five chapters with one repeated header, a fixed "On this page" rail with an active marker,
   a short evidence strip under the hero, and a shared scroll-reveal. Layout patterns follow Mobbin references
   (Steep docs side index, Hims "On this page" list, Intercom stat row). */

export const ScrollerCtx = createContext<RefObject<HTMLDivElement | null> | null>(null)
const ease = [0.22, 1, 0.36, 1] as const

export const CHAPTERS = [
  { id: 'ch-1', title: 'See it work', lead: 'One real play, processed end to end by the pipeline, with a second film to compare against.', items: [['route-demo', 'Route read from film'], ['featured-play', 'Reference game film']] },
  { id: 'ch-2', title: 'How it works', lead: 'Scroll through the five stages that turn raw footage into spatial data, on real model output.', items: [['how', 'Five-stage walkthrough']] },
  { id: 'ch-3', title: 'Tools', lead: 'Each part of the workflow as a small interactive example you can try.', items: [['features', 'Eight interactive examples']] },
  { id: 'ch-4', title: 'Evidence', lead: 'What the models learned from NFL tracking data, how they score, and where they fall short.', items: [['performance', 'Benchmarks and limits']] },
  { id: 'ch-5', title: 'The stack', lead: 'The pipeline, the libraries behind it, and what stays manual.', items: [['technology', 'Pipeline and stack']] },
] as const

export function Reveal({ children, delay = 0, y = 28, className = '' }: { children: ReactNode; delay?: number; y?: number; className?: string }) {
  const root = useContext(ScrollerCtx), ref = useRef<HTMLDivElement>(null), reduce = useReducedMotion()
  const seen = useInView(ref, { root: root ?? undefined, once: true, amount: 0.12 })
  if (reduce) return <div className={className}>{children}</div>
  return <motion.div ref={ref} className={className} initial={{ opacity: 0.25, y }} animate={seen ? { opacity: 1, y: 0 } : undefined} transition={{ duration: 0.7, ease, delay }}>{children}</motion.div>
}

export function ChapterHeader({ index }: { index: number }) {
  const c = CHAPTERS[index], root = useContext(ScrollerCtx), ref = useRef<HTMLDivElement>(null), reduce = useReducedMotion()
  const seen = useInView(ref, { root: root ?? undefined, once: true, amount: 0.5 })
  const jump = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' })
  return (
    <div id={c.id} ref={ref} className="scroll-mt-14">
      <div className="mx-auto max-w-[1440px] px-[clamp(20px,4vw,56px)] pt-[clamp(48px,7vw,104px)]">
        <motion.div className="h-px origin-left bg-fg" initial={{ scaleX: reduce ? 1 : 0 }} animate={{ scaleX: seen || reduce ? 1 : 0 }} transition={{ duration: 0.9, ease }} />
        <div className="grid gap-5 py-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-16">
          <div className="flex items-baseline gap-4">
            <span className="num text-sm text-accent">{index + 1} / {CHAPTERS.length}</span>
            <h2 className="display text-[clamp(1.75rem,3vw,2.75rem)]">{c.title}</h2>
          </div>
          <div className="flex flex-wrap items-start justify-between gap-x-10 gap-y-3">
            <p className="max-w-[48ch] text-mute leading-relaxed">{c.lead}</p>
            <ul className="grid gap-1 text-sm">{c.items.map(([id, label]) => <li key={id}><button onClick={() => jump(id)} className="border-0 bg-transparent p-0 text-left text-mute underline decoration-line2 underline-offset-4 transition-colors hover:text-fg hover:decoration-fg">{label}</button></li>)}</ul>
          </div>
        </div>
      </div>
    </div>
  )
}

export function SectionRail() {
  const root = useContext(ScrollerCtx)
  const [active, setActive] = useState(0), [progress, setProgress] = useState(0)
  useEffect(() => {
    const sc = root?.current; if (!sc) return
    const onScroll = () => {
      setProgress(sc.scrollTop / Math.max(1, sc.scrollHeight - sc.clientHeight))
      let a = -1
      CHAPTERS.forEach((c, i) => { const el = document.getElementById(c.id); if (el && el.getBoundingClientRect().top < sc.clientHeight * 0.45) a = i })
      setActive(a)
    }
    onScroll(); sc.addEventListener('scroll', onScroll, { passive: true }); return () => sc.removeEventListener('scroll', onScroll)
  }, [root])
  const reduce = useReducedMotion()
  return (
    <nav aria-label="On this page" className="fixed right-5 top-1/2 z-30 hidden -translate-y-1/2 min-[1500px]:block">
      <div className="relative border-l border-line pl-4">
        <motion.div className="absolute -left-px top-0 w-px bg-accent" style={{ height: `${Math.round(progress * 100)}%` }} />
        <p className="mb-3 text-xs text-dim">On this page</p>
        <ul className="grid gap-2.5">
          {CHAPTERS.map((c, i) => (
            <li key={c.id}>
              <button onClick={() => document.getElementById(c.id)?.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' })} aria-current={active === i ? 'true' : undefined}
                className={`flex items-center gap-2 border-0 bg-transparent p-0 text-sm transition-colors ${active === i ? 'text-fg' : 'text-dim hover:text-fg'}`}>
                <span className="num w-4 text-xs">{i + 1}</span>{c.title}
                {active === i && <motion.span layoutId="rail-dot" className="size-1.5 rounded-full bg-accent" transition={{ duration: 0.3, ease }} />}
              </button>
            </li>
          ))}
        </ul>
      </div>
    </nav>
  )
}

function Count({ to, decimals = 0, suffix = '' }: { to: number; decimals?: number; suffix?: string }) {
  const ref = useRef<HTMLSpanElement>(null), root = useContext(ScrollerCtx), seen = useInView(ref, { root: root ?? undefined, once: true, amount: 0.8 }), reduce = useReducedMotion()
  const [v, setV] = useState(reduce ? to : 0)
  useEffect(() => { if (!seen || reduce) return; const c = animate(0, to, { duration: 1.4, ease, onUpdate: (x) => setV(x) }); return () => c.stop() }, [seen, to, reduce])
  return <span ref={ref} className="num">{v.toLocaleString(undefined, { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}{suffix}</span>
}

export function EvidenceStrip() {
  const { ev } = useEvaluation()
  const ft = ev?.eval?.finetuned.mAP50, base = ev?.eval?.baseline.mAP50
  const stats: { n: number; d?: number; s?: string; label: string; note: string }[] = [
    ...(ft && base ? [{ n: ft * 100, d: 1, s: '%', label: 'mAP50 after fine-tuning', note: `from ${(base * 100).toFixed(1)}% pretrained, 28-image test split` }] : []),
    { n: 9535, label: 'labelled NFL routes', note: 'from two weeks of 2018 tracking data' },
    { n: 12, label: 'route types learned', note: 'only the labels present in the data' },
    { n: 14, label: 'tracker settings compared', note: 'on identical cached detections' },
  ]
  return (
    <section aria-label="Key figures" className="border-y border-line">
      <div className="mx-auto grid max-w-[1440px] px-[clamp(20px,4vw,56px)] sm:grid-cols-2 lg:grid-cols-4">
        {stats.map((s, i) => (
          <Reveal key={s.label} delay={i * 0.08} y={16} className={`py-7 sm:px-6 ${i > 0 ? 'lg:border-l lg:border-line' : 'lg:pr-6'} ${i % 2 ? 'sm:border-l sm:border-line lg:border-l' : ''}`}>
            <p className="display text-[clamp(2.2rem,3.6vw,3.4rem)]"><Count to={s.n} decimals={s.d} suffix={s.s} /></p>
            <p className="mt-2 text-sm font-medium">{s.label}</p>
            <p className="mt-1 text-xs leading-relaxed text-dim">{s.note}</p>
          </Reveal>
        ))}
      </div>
    </section>
  )
}

import { useEffect, useRef } from 'react'

import { RouteLearning } from './RouteLearning'
import { CvDemo } from './CvDemo'
import { FeaturedPlay } from './FeaturedPlay'
import { RouteDemo } from './RouteDemo'
import { ReplayPlayer } from './ReplayPlayer'
import { Features, sectionClass } from './Features'
import { Research, Technology } from './Research'
import { WhatsAhead } from './WhatsAhead'
import { ChapterHeader, EvidenceStrip, Reveal, ScrollerCtx, SectionRail } from './Structure'

type Launch = (origin?: { x: number; y: number }) => void

function scrollTo(id: string) { document.getElementById(id)?.scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' }) }

export function LaunchButton({ launch, children = 'Launch Workspace', size = 'md' }: { launch: Launch; children?: string; size?: 'md' | 'lg' }) {
  return (
    <button onClick={(e) => { const r = e.currentTarget.getBoundingClientRect(); launch({ x: r.left + r.width / 2, y: r.top + r.height / 2 }) }}
      className={`group inline-flex items-center gap-2 rounded-sm border border-fg bg-fg font-medium text-bg transition-colors hover:bg-accent hover:border-accent ${size === 'lg' ? 'h-12 px-6 text-base' : 'h-9 px-4 text-sm'}`}>
      {children}<span aria-hidden className="transition-transform duration-200 group-hover:translate-x-0.5">→</span>
    </button>
  )
}

function Nav({ launch }: { launch: Launch }) {
  const link = 'text-sm text-mute transition-colors hover:text-fg bg-transparent border-0 p-0'
  return (
    <header className="sticky top-0 z-40 border-b border-line bg-bg">
      <div className="mx-auto flex h-14 max-w-[1440px] items-center justify-between px-[clamp(20px,4vw,56px)]">
        <button onClick={() => scrollTo('overview')} aria-label="RouteVision" className="border-0 bg-transparent p-0"><img src="/brand/logo-on-light.png" alt="RouteVision" style={{ height: 19, width: 'auto' }} /></button>
        <nav aria-label="Primary" className="hidden items-center gap-7 md:flex">
          <button className={link} onClick={() => scrollTo('ch-1')}>See it work</button>
          <button className={link} onClick={() => scrollTo('ch-2')}>How it works</button>
          <button className={link} onClick={() => scrollTo('ch-3')}>Tools</button>
          <button className={link} onClick={() => scrollTo('ch-4')}>Evidence</button>
          <button className={link} onClick={() => scrollTo('whats-ahead')}>The future</button>
        </nav>
        <LaunchButton launch={launch} />
      </div>
      <nav aria-label="Sections" className="flex justify-between gap-2 border-t border-line px-5 py-3 text-xs md:hidden"><button onClick={() => scrollTo('ch-1')}>See it work</button><button onClick={() => scrollTo('ch-2')}>How it works</button><button onClick={() => scrollTo('ch-4')}>Evidence</button><button onClick={() => scrollTo('whats-ahead')}>The future</button></nav>
    </header>
  )
}

function Hero({ launch }: { launch: Launch }) {
  return (
    <section id="overview" className="mx-auto grid max-w-[1440px] items-center gap-[clamp(28px,4vw,64px)] px-[clamp(20px,4vw,56px)] py-[clamp(32px,6vw,88px)] lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <div>
        <h1 className="display text-[clamp(3rem,6.6vw,6rem)]">See the game differently.</h1>
        <p className="mt-8 max-w-[44ch] text-[clamp(1rem,1.3vw,1.2rem)] leading-relaxed text-mute">RouteVision transforms football footage into spatial intelligence through computer vision, deep learning and player tracking.</p>
        <div className="mt-9 flex flex-wrap items-center gap-3">
          <LaunchButton launch={launch} size="lg" />
          <button onClick={() => scrollTo('how')} className="inline-flex h-12 items-center rounded-sm border border-line2 bg-transparent px-6 text-base font-medium text-fg transition-colors hover:border-fg">Explore the Technology</button>
        </div>
      </div>
      <ReplayPlayer className="overflow-hidden rounded-sm border border-[var(--stage-line)] bg-[var(--stage)] text-[var(--stage-mute)]" controls />
    </section>
  )
}

export default function Landing({ launch }: { launch: Launch }) {
  const scroller = useRef<HTMLDivElement>(null)
  useEffect(() => { scroller.current?.scrollTo(0, 0) }, [])
  return (
    <ScrollerCtx.Provider value={scroller}>
    <div ref={scroller} className="landing fixed inset-0 overflow-y-auto overflow-x-hidden">
      <Nav launch={launch} />
      <SectionRail />
      <main>
        <Hero launch={launch} />
        <EvidenceStrip />
        <ChapterHeader index={0} />
        <Reveal><RouteDemo /></Reveal>
        <Reveal><FeaturedPlay /></Reveal>
        <ChapterHeader index={1} />
        <CvDemo scroller={scroller} />
        <ChapterHeader index={2} />
        <Features />
        <ChapterHeader index={3} />
        <Reveal><RouteLearning /></Reveal>
        <Reveal><Research /></Reveal>
        <ChapterHeader index={4} />
        <Reveal><Technology /></Reveal>
        <Reveal><section className="border-t border-line"><div className={`${sectionClass} flex flex-wrap items-end justify-between gap-8`}><div><h2 className="display text-[clamp(2.5rem,5vw,5rem)]">From film to insight.</h2><p className="mt-6 max-w-[55ch] leading-relaxed text-mute">Upload football footage, track players and explore the spatial dynamics behind every play.</p></div><LaunchButton launch={launch} size="lg" /></div></section></Reveal>
        <WhatsAhead scroller={scroller} />
      </main>
      <footer className="border-t border-line"><div className="mx-auto flex max-w-[1440px] flex-wrap justify-between gap-5 px-[clamp(20px,4vw,56px)] py-8 text-xs leading-relaxed text-dim"><img src="/brand/logo-on-light.png" alt="RouteVision" className="h-5 w-auto"/><p className="max-w-[80ch]">Featured footage: <a className="underline" href="https://www.youtube.com/watch?v=zxbz3DDQzHU">NFL’s official OBJ touchdown upload</a>, Giants–Cowboys, November 23, 2014. First 330 frames, trimmed and transcoded; actual model overlays in the demonstration. NFL/NBC broadcast footage, not Creative Commons. All footage and player paths use this excerpt. Experimental field estimates cover only the opening 3.2 seconds; no route is invented off-screen.</p></div></footer>
    </div>
    </ScrollerCtx.Provider>
  )
}

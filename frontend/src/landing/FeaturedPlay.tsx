import { ReplayPlayer } from './ReplayPlayer'
import { FEATURED_PLAY } from '../lib/featuredPlay'
export { FEATURED_PLAY } from '../lib/featuredPlay'

/** Official playback is deliberately separate from locally processed analyses. */
export function FeaturedPlay() {
  return <section id="featured-play" className="scroll-mt-14 border-y border-line bg-[var(--stage)] text-[var(--stage-fg)]">
    <div className="mx-auto max-w-[1440px] px-[clamp(20px,4vw,56px)] py-[clamp(40px,6vw,80px)]">
      <div className="mb-8 grid items-end gap-6 md:grid-cols-[1.2fr_1fr]">
        <div><p className="mb-3 text-sm text-[var(--stage-mute)]">{FEATURED_PLAY.matchup}</p><h2 className="display max-w-[18ch] text-[clamp(2rem,4vw,3.8rem)]">{FEATURED_PLAY.title}</h2></div>
        <div><p className="text-lg">{FEATURED_PLAY.player}</p><p className="mt-3 max-w-[48ch] text-sm leading-relaxed text-[var(--stage-mute)]">Start with the real play. Follow the release, the sideline and the coverage before the one-handed finish.</p></div>
      </div>
      <ReplayPlayer className="overflow-hidden rounded-sm" />
      <div className="mt-4 flex flex-wrap justify-between gap-4 text-xs leading-relaxed text-[var(--stage-mute)]"><p className="max-w-[80ch]">The live-play excerpt. Scroll down to inspect actual detector predictions and tracker output. Track IDs are model assignments, not verified player identities; field estimates cover only calibrated observations and remain experimental.</p><a href={`#${FEATURED_PLAY.route}`} className="shrink-0 border-b border-[var(--stage-mute)] pb-1 text-sm text-[var(--stage-fg)]">Open in Film Room →</a></div>
      <p className="mt-3 text-xs text-[var(--stage-mute)]">NFL/NBC broadcast · November 23, 2014 · <a href={FEATURED_PLAY.watchUrl} target="_blank" rel="noopener noreferrer" className="underline">Original NFL source ↗</a></p>
    </div>
  </section>
}

import { useRef, useState } from 'react'
import { clock } from '../lib/format'
import { Spark } from './charts'

/** Scrubber over the whole clip. Behind it: detections per frame. The bright span is the play window; its handles are draggable. */
export function Timeline({ n, fps, frame, win, onSeek, onWin, counts, marks = [] }:
  { n: number; fps: number; frame: number; win: [number, number]; onSeek: (f: number) => void; onWin: (w: [number, number]) => void; counts: number[]; marks?: number[] }) {
  const track = useRef<HTMLDivElement>(null)
  const [drag, setDrag] = useState<null | 'seek' | 'a' | 'b'>(null)
  const [live, setLive] = useState<[number, number] | null>(null)
  const at = (e: { clientX: number }) => { const r = track.current!.getBoundingClientRect(); return Math.round(Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * (n - 1)) }
  const w = live ?? win
  const pct = (f: number) => `${(f / Math.max(1, n - 1)) * 100}%`
  const move = (e: React.PointerEvent) => {
    if (!drag) return
    const f = at(e)
    if (drag === 'seek') onSeek(f)
    else setLive(drag === 'a' ? [Math.min(f, w[1] - 5), w[1]] : [w[0], Math.max(f, w[0] + 5)])
  }
  const up = () => { if (live) onWin(live); setLive(null); setDrag(null) }
  const ticks = Array.from({ length: Math.max(1, Math.floor(n / fps / 5)) + 1 }, (_, i) => i * 5).filter((s) => s * fps <= n)
  return (
    <div className="select-none">
      <div ref={track} className="relative h-9 cursor-pointer rounded-sm border border-line bg-bg" onPointerDown={(e) => { (e.target as HTMLElement).setPointerCapture?.(e.pointerId); setDrag('seek'); onSeek(at(e)) }} onPointerMove={move} onPointerUp={up}>
        <Spark values={counts} height={34} />
        <div className="pointer-events-none absolute inset-y-0 bg-accent/12 border-x border-accent/50" style={{ left: pct(w[0]), width: `calc(${pct(w[1])} - ${pct(w[0])})` }} />
        {marks.map((m) => <div key={m} className="pointer-events-none absolute inset-y-0 w-px bg-warn/70" style={{ left: pct(m) }} title={`Keyframe at frame ${m}`} />)}
        {(['a', 'b'] as const).map((k) => (
          <div key={k} role="slider" aria-label={k === 'a' ? 'Window start' : 'Window end'} aria-valuenow={k === 'a' ? w[0] : w[1]} tabIndex={0}
            className="absolute inset-y-0 z-10 w-2 -translate-x-1/2 cursor-ew-resize" style={{ left: pct(k === 'a' ? w[0] : w[1]) }}
            onPointerDown={(e) => { e.stopPropagation(); (e.target as HTMLElement).setPointerCapture?.(e.pointerId); setDrag(k) }}>
            <div className="mx-auto h-full w-0.5 bg-accent" />
          </div>
        ))}
        <div className="pointer-events-none absolute inset-y-0 z-20 w-px bg-fg" style={{ left: pct(frame) }}><div className="absolute -top-px left-1/2 size-1.5 -translate-x-1/2 rotate-45 bg-fg" /></div>
      </div>
      <div className="num relative mt-1 h-3 text-2xs text-dim">
        {ticks.map((s) => <span key={s} className={s === 0 ? "absolute" : "absolute -translate-x-1/2"} style={{ left: pct(s * fps) }}>{clock(s)}</span>)}
      </div>
    </div>
  )
}

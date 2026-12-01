import { useInView, useReducedMotion } from 'motion/react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { buildPlay, DURATION, MAN, PLAYERS, SNAP, T_CATCH, type V } from './sim/play'
import { fy, Pitch } from './Pitch'

const HOLD = 2.2
const ROUTE_OF: Record<string, string> = { X: 'Post', SLOT: 'Corner', Z: 'Curl' }
const RECEIVERS = ['X', 'SLOT', 'Z', 'TE', 'RB']
const TAGGED = PLAYERS.filter((p) => p.tag)
const appear: Record<string, number> = { X: 0.9, CB1: 1.0, SLOT: 1.15, NICK: 1.25, Z: 1.4, CB2: 1.5, QB: 0.8 }

/** The illustrative play. A deterministic simulation drives it; nothing here is tracking data. */
export function PlayDiagram({ className = '' }: { className?: string }) {
  const play = useMemo(() => buildPlay(), [])
  const reduce = useReducedMotion()
  const host = useRef<HTMLDivElement>(null)
  const inView = useInView(host, { amount: 0.25 })
  const [t, setT] = useState(reduce ? DURATION : 0)
  const [paused, setPaused] = useState(false)
  const elapsed = useRef(0)
  const [run, setRun] = useState(0)
  useEffect(() => {
    if (reduce) { setT(DURATION); return }
    if (!inView || paused) return
    let raf = 0, start = performance.now() - elapsed.current * 1000
    const tick = (now: number) => {
      const el = (now - start) / 1000
      elapsed.current = el
      if (el > DURATION + HOLD) { start = now; setT(0) } else setT(Math.min(el, DURATION))
      raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [inView, reduce, run, paused])

  const s = play.at(t)
  const trail = (id: string): V[] => { const out: V[] = []; for (let u = 0; u <= t; u += 0.04) out.push(play.at(u).pos[id]); out.push(s.pos[id]); return out }
  const dist = (a: V, b: V) => Math.hypot(a[0] - b[0], a[1] - b[1])
  const seps = [['X', 'CB1'], ['SLOT', 'NICK']] as const
  const showSep = t > 1.35 && t < T_CATCH + 0.9
  return (
    <div ref={host} className={`relative flex flex-col overflow-hidden rounded-md border border-[var(--stage-line)] bg-[var(--stage)] ${className}`}>
      <div className="min-h-0 flex-1">
        <Pitch x0={36} x1={84} y0={6.5} y1={48.5} label="Illustrative play: offensive routes, defenders and estimated separation">
          <line x1={50} x2={50} y1={fy(48.5)} y2={fy(6.5)} stroke="white" strokeOpacity={0.55} strokeWidth={0.12} strokeDasharray="0.5 0.5" />
          {RECEIVERS.map((id) => { const p = trail(id); return p.length > 1 ? <polyline key={id} points={p.map(([x, y]) => `${x},${fy(y)}`).join(' ')} fill="none" stroke="var(--color-teamA)" strokeWidth={id === 'X' ? 0.32 : 0.22} strokeLinecap="round" strokeLinejoin="round" opacity={id === 'X' ? 1 : 0.7} /> : null })}
          {showSep && seps.map(([r, d], i) => {
            const a = s.pos[r], b = s.pos[d], sep = dist(a, b), open = sep >= 3
            return (
              <g key={r} opacity={Math.min(1, (t - 1.35) * 3, (T_CATCH + 0.9 - t) * 3)}>
                <line x1={a[0]} y1={fy(a[1])} x2={b[0]} y2={fy(b[1])} stroke={open ? 'var(--stage-accent)' : 'white'} strokeWidth={0.14} strokeDasharray="0.45 0.35" opacity={0.9} />
                <g transform={`translate(${(a[0] + b[0]) / 2 + (i ? 1.6 : -1.1)},${fy((a[1] + b[1]) / 2) + (i ? -0.8 : 1.5)})`}>
                  <text fontSize={1.45} textAnchor="middle" fill={open ? 'var(--stage-accent)' : 'white'} className="num" style={{ paintOrder: 'stroke', stroke: 'oklch(0.19 0.005 150)', strokeWidth: 0.35 }}>{sep.toFixed(1)} yd</text>
                </g>
              </g>)
          })}
          {PLAYERS.map((p) => {
            const [x, y] = s.pos[p.id]; const lineman = p.role === 'OL' || p.role === 'DL'
            return <circle key={p.id} cx={x} cy={fy(y)} r={lineman ? 0.58 : 0.7} fill={p.side === 'off' ? 'var(--color-teamA)' : 'var(--color-teamB)'} stroke="oklch(0.19 0.005 150)" strokeWidth={0.12} />
          })}
          {TAGGED.map((p) => {
            const a = appear[p.id] ?? 1; if (t < a) return null
            const [x, y] = s.pos[p.id]; const k = Math.min(1, (t - a) / 0.25); const h = 1.15 + (1 - k) * 0.6
            return (
              <g key={`id-${p.id}`} opacity={k}>
                <path d={`M${x - h},${fy(y) - h + 0.5} v-0.5 h0.5 M${x + h},${fy(y) - h + 0.5} v-0.5 h-0.5 M${x - h},${fy(y) + h - 0.5} v0.5 h0.5 M${x + h},${fy(y) + h - 0.5} v0.5 h-0.5`} fill="none" stroke="white" strokeWidth={0.1} />
                <text x={x + h + 0.35} y={fy(y) - h + 0.55} fontSize={1.2} fill="white" className="num" style={{ paintOrder: 'stroke', stroke: 'oklch(0.19 0.005 150)', strokeWidth: 0.3 }}>#{p.tag}</text>
              </g>)
          })}
          {t > 0.9 && Object.entries(ROUTE_OF).map(([id, name]) => t > play.breakTime(id) + 0.5 && (
            <text key={name} x={s.pos[id][0] + 1.3} y={fy(s.pos[id][1]) + 2.1} fontSize={1.25} fill="white" opacity={0.7} style={{ paintOrder: 'stroke', stroke: 'oklch(0.19 0.005 150)', strokeWidth: 0.3 }}>{name}</text>))}
          <ellipse cx={s.ball[0]} cy={fy(s.ball[1])} rx={0.42 + s.ballLift * 0.22} ry={0.28 + s.ballLift * 0.15} fill="oklch(0.72 0.09 60)" stroke="oklch(0.19 0.005 150)" strokeWidth={0.1} />
          {t >= T_CATCH + 0.15 && (() => { const k = Math.min(1, (t - T_CATCH - 0.15) / 0.4), a = s.pos.X, d = s.pos.CB1, sep = dist(a, d); return (
            <g opacity={k}><circle cx={a[0]} cy={fy(a[1])} r={1.7} fill="none" stroke="var(--stage-accent)" strokeWidth={0.14} />
              <text x={a[0] - 2} y={fy(a[1]) - 2.3} textAnchor="end" fontSize={1.5} fill="var(--stage-accent)" className="num" style={{ paintOrder: 'stroke', stroke: 'oklch(0.19 0.005 150)', strokeWidth: 0.35 }}>{sep.toFixed(1)} yd at the catch</text></g>) })()}
        </Pitch>
      </div>
      <div className="flex min-h-9 flex-wrap gap-2 py-2 shrink-0 items-center justify-between border-t border-[var(--stage-line)] px-3 text-2xs text-[var(--stage-mute)]">
        <span>Illustrative play simulation. Not tracking data.</span>
        <span className="flex items-center gap-3"><span className="num">{(t < SNAP ? 'pre-snap' : `${(t - SNAP).toFixed(1)} s`)}</span>
          <button disabled={!!reduce} onClick={() => setPaused(!paused)} className="text-[var(--stage-fg)]">{reduce ? 'Static' : paused ? 'Play' : 'Pause'}</button>
          <button onClick={() => { elapsed.current = 0; setT(0); setRun((r) => r + 1) }} className="rounded-sm border border-[var(--stage-line)] bg-transparent px-2 py-0.5 text-2xs text-[var(--stage-fg)] hover:border-[var(--stage-mute)]">Replay</button></span>
      </div>
      <span hidden>{Object.keys(MAN).length}</span>
    </div>
  )
}

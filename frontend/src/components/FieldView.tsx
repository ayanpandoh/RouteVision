import { useMemo } from 'react'
import { teamVar } from '../lib/format'

export type Dot = { id: number; x: number; y: number; team: number }
export type Trail = { id: number; pts: [number, number][] }
const FW = 53.33

/** Top-down field in yards. y is flipped so the near sideline (y = 0) is at the bottom, matching the camera. */
export function FieldView({ dots, selected, onSelect, trails = [], xRange = [0, 120], showLabels = false, markEnds = false, className }:
  { dots: Dot[]; selected: number[]; onSelect?: (id: number, additive: boolean) => void; trails?: Trail[]; xRange?: [number, number]; showLabels?: boolean; markEnds?: boolean; className?: string }) {
  const [x0, x1] = xRange
  const sy = (y: number) => FW - y
  const lines = useMemo(() => Array.from({ length: 21 }, (_, i) => 10 + i * 5).filter((x) => x >= x0 - 1 && x <= x1 + 1), [x0, x1])
  const hashes = useMemo(() => { const out: number[] = []; for (let x = Math.max(10, Math.ceil(x0)); x <= Math.min(110, Math.floor(x1)); x++) out.push(x); return out }, [x0, x1])
  return (
    <svg viewBox={`${x0} 0 ${x1 - x0} ${FW}`} preserveAspectRatio="xMidYMid meet" className={className} role="img" aria-label="Top-down field, positions in yards" style={{ display: 'block', width: '100%', height: '100%' }}>
      <rect x={0} y={0} width={120} height={FW} fill="var(--color-field)" />
      <rect x={0} y={0} width={10} height={FW} fill="white" opacity={0.035} /><rect x={110} y={0} width={10} height={FW} fill="white" opacity={0.035} />
      {lines.map((x) => (<line key={x} x1={x} x2={x} y1={0} y2={FW} stroke="white" strokeOpacity={x % 10 === 0 ? 0.3 : 0.14} strokeWidth={0.12} />))}
      {hashes.map((x) => [23.58, 29.75].map((y) => (<line key={`${x}-${y}`} x1={x} x2={x} y1={sy(y) - 0.35} y2={sy(y) + 0.35} stroke="white" strokeOpacity={0.2} strokeWidth={0.1} />)))}
      {lines.filter((x) => x % 10 === 0 && x > 10 && x < 110).map((x) => (<text key={x} x={x} y={FW - 2.4} textAnchor="middle" fontSize={2.6} fill="white" opacity={0.35}>{x <= 60 ? x - 10 : 110 - x}</text>))}
      <rect x={0} y={0} width={120} height={FW} fill="none" stroke="white" strokeOpacity={0.3} strokeWidth={0.15} />
      {trails.map((t) => t.pts.length > 1 && (
        <g key={`t${t.id}`}>
          <polyline points={t.pts.map(([x, y]) => `${x},${sy(y)}`).join(' ')} fill="none" stroke="var(--color-route)" strokeWidth={0.45} strokeLinejoin="round" strokeLinecap="round" opacity={0.95} />
          {markEnds && <circle cx={t.pts[0][0]} cy={sy(t.pts[0][1])} r={0.7} fill="none" stroke="var(--color-route)" strokeWidth={0.25} />}
        </g>
      ))}
      {dots.map((d) => {
        const sel = selected.includes(d.id)
        return (
          <g key={d.id} onClick={(e) => onSelect?.(d.id, e.shiftKey || e.metaKey)} style={{ cursor: onSelect ? 'pointer' : 'default' }}>
            <title>{`#${d.id}`}</title>
            <circle cx={d.x} cy={sy(d.y)} r={sel ? 1.25 : 0.95} fill={teamVar(d.team)} stroke={sel ? 'var(--color-route)' : 'rgba(0,0,0,.55)'} strokeWidth={sel ? 0.35 : 0.18} />
            {(sel || showLabels) && <text x={d.x} y={sy(d.y) - 1.8} textAnchor="middle" fontSize={2.3} fill="white" style={{ paintOrder: 'stroke', stroke: 'rgba(0,0,0,.6)', strokeWidth: 0.4 }}>{d.id}</text>}
          </g>
        )
      })}
    </svg>
  )
}

/** Raw (lightly smoothed) path of one track inside [f0, f1], cut at `upTo`. Positions come from the calibrated payload. */
export function trackPath(frames: Record<string, (number | null)[][]>, id: number, f0: number, upTo: number, smooth = 5): [number, number][] {
  const pts: [number, number][] = []
  for (let f = f0; f <= upTo; f++) {
    const r = frames[String(f)]?.find((q) => q[0] === id)
    if (r && r[6] !== null && r[7] !== null) pts.push([r[6] as number, r[7] as number])
  }
  if (smooth <= 1 || pts.length < 3) return pts
  const h = Math.floor(smooth / 2)
  return pts.map((_, i) => { const a = pts.slice(Math.max(0, i - h), i + h + 1); return [a.reduce((s, p) => s + p[0], 0) / a.length, a.reduce((s, p) => s + p[1], 0) / a.length] as [number, number] })
}

export function fieldRange(frames: Record<string, (number | null)[][]> | undefined, f0: number, f1: number, ids?: number[], pad = 10, minSpan = 44): [number, number] {
  if (!frames) return [0, 120]
  let lo = Infinity, hi = -Infinity
  for (let f = f0; f <= f1; f++) for (const r of frames[String(f)] ?? []) if (r[6] !== null && (!ids?.length || ids.includes(r[0] as number))) { lo = Math.min(lo, r[6] as number); hi = Math.max(hi, r[6] as number) }
  if (!isFinite(lo)) return [0, 120]
  lo -= pad; hi += pad
  if (hi - lo < minSpan) { const mid = (lo + hi) / 2; lo = mid - minSpan / 2; hi = mid + minSpan / 2 }
  lo = Math.max(0, lo); hi = Math.min(120, hi)
  return hi - lo < minSpan ? (lo <= 0 ? [0, minSpan] : [120 - minSpan, 120]) : [lo, hi]
}

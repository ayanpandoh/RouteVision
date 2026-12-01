import { useEffect, useState, type ReactNode } from 'react'

/** Element size via ResizeObserver. Returns a callback ref, so it also attaches to elements that mount later (after data loads). */
export function useSize<T extends HTMLElement>() {
  const [el, setEl] = useState<T | null>(null)
  const [s, setS] = useState({ w: 0, h: 0 })
  useEffect(() => {
    if (!el) return
    const ro = new ResizeObserver(([e]) => setS({ w: Math.round(e.contentRect.width), h: Math.round(e.contentRect.height) }))
    ro.observe(el)
    return () => ro.disconnect()
  }, [el])
  return [setEl, s] as const
}

export function niceTicks(lo: number, hi: number, n = 4): number[] {
  if (hi <= lo) return [lo]
  const raw = (hi - lo) / n
  const mag = 10 ** Math.floor(Math.log10(raw))
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? raw
  const out: number[] = []
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(Number(v.toFixed(10)))
  return out
}

const tick = { fontSize: 10, fill: 'var(--color-dim)' } as const

type LineProps = {
  x: number[]; y: number[]; color?: string; height?: number; xLabel?: string; yLabel?: string
  playhead?: number | null; refLine?: { y: number; label: string; color?: string }; fill?: boolean; yMin?: number; xDomain?: [number, number]
  fmt?: (v: number) => string; xFmt?: (v: number) => string; emptyText?: string
}
/** Line chart with hairline grid, tabular ticks, optional reference line and playhead, crosshair readout on hover. */
export function LineChart({ x, y, color = 'var(--color-accent)', height = 110, xLabel, yLabel, playhead, refLine, fill, yMin = 0, xDomain, fmt = (v) => v.toFixed(1), xFmt = (v) => v.toFixed(1), emptyText = 'No data in this window' }: LineProps) {
  const [box, { w }] = useSize<HTMLDivElement>()
  const [hover, setHover] = useState<number | null>(null)
  const m = { l: 34, r: 8, t: 8, b: 20 }
  const H = height
  const body = (): ReactNode => {
    if (!w) return null
    if (!x.length) {
      const [d0, d1] = xDomain ?? [0, 1]
      const sx0 = (v: number) => m.l + ((v - d0) / (d1 - d0 || 1)) * (w - m.l - m.r)
      return (<>
        {[0, 1, 2].map((i) => <line key={i} x1={m.l} x2={w - m.r} y1={m.t + (i * (H - m.t - m.b)) / 2} y2={m.t + (i * (H - m.t - m.b)) / 2} stroke="var(--color-line)" />)}
        {niceTicks(d0, d1, Math.max(2, Math.floor(w / 90))).map((v) => <text key={v} x={sx0(v)} y={H - 6} textAnchor="middle" className="num" style={tick}>{xFmt(v)}</text>)}
        <text x={(w + m.l) / 2} y={H / 2} textAnchor="middle" style={{ ...tick, fontSize: 12 }}>{emptyText}</text>
      </>)
    }
    const [x0, x1] = xDomain ?? [Math.min(...x), Math.max(...x)]
    const ymax = Math.max(...y, refLine?.y ?? 0) * 1.08 || 1
    const sx = (v: number) => m.l + ((v - x0) / (x1 - x0 || 1)) * (w - m.l - m.r)
    const sy = (v: number) => H - m.b - ((v - yMin) / (ymax - yMin || 1)) * (H - m.t - m.b)
    const d = x.map((v, i) => `${i ? 'L' : 'M'}${sx(v).toFixed(1)},${sy(y[i]).toFixed(1)}`).join('')
    const yt = niceTicks(yMin, ymax, 3)
    const xt = niceTicks(x0, x1, Math.max(2, Math.floor(w / 90)))
    const hi = hover === null ? null : x.reduce((b, v, i) => (Math.abs(v - hover) < Math.abs(x[b] - hover) ? i : b), 0)
    return (
      <>
        {yt.map((t) => (<g key={t}><line x1={m.l} x2={w - m.r} y1={sy(t)} y2={sy(t)} stroke="var(--color-line)" strokeWidth={1} /><text x={m.l - 5} y={sy(t) + 3} textAnchor="end" className="num" style={tick}>{fmt(t)}</text></g>))}
        {xt.map((t) => (<text key={t} x={sx(t)} y={H - 6} textAnchor="middle" className="num" style={tick}>{xFmt(t)}</text>))}
        {refLine && (<g><line x1={m.l} x2={w - m.r} y1={sy(refLine.y)} y2={sy(refLine.y)} stroke={refLine.color ?? 'var(--color-bad)'} strokeDasharray="3 3" strokeWidth={1} /><text x={w - m.r} y={sy(refLine.y) - 3} textAnchor="end" style={{ ...tick, fill: refLine.color ?? 'var(--color-bad)' }}>{refLine.label}</text></g>)}
        {fill && <path d={`${d}L${sx(x[x.length - 1])},${sy(yMin)}L${sx(x[0])},${sy(yMin)}Z`} fill={color} opacity={0.1} />}
        <path d={d} fill="none" stroke={color} strokeWidth={1.5} strokeLinejoin="round" />
        {playhead !== null && playhead !== undefined && playhead >= x0 && playhead <= x1 && <line x1={sx(playhead)} x2={sx(playhead)} y1={m.t} y2={H - m.b} stroke="var(--color-fg)" strokeWidth={1} opacity={0.55} />}
        {hi !== null && (<g><line x1={sx(x[hi])} x2={sx(x[hi])} y1={m.t} y2={H - m.b} stroke="var(--color-mute)" strokeWidth={1} strokeDasharray="2 2" /><circle cx={sx(x[hi])} cy={sy(y[hi])} r={3} fill={color} />
          <g transform={`translate(${Math.min(sx(x[hi]) + 8, w - 96)},${m.t + 2})`}><rect width={88} height={30} rx={3} fill="var(--color-raised)" stroke="var(--color-line2)" /><text x={7} y={13} className="num" style={{ fontSize: 10.5, fill: 'var(--color-fg)' }}>{fmt(y[hi])}{yLabel ? ` ${yLabel}` : ''}</text><text x={7} y={25} className="num" style={tick}>{xFmt(x[hi])}{xLabel ? ` ${xLabel}` : ''}</text></g></g>)}
        <rect x={m.l} y={0} width={w - m.l - m.r} height={H} fill="transparent" onMouseMove={(e) => { const r = (e.currentTarget as SVGRectElement).getBoundingClientRect(); setHover(x0 + ((e.clientX - r.left) / r.width) * (x1 - x0)) }} onMouseLeave={() => setHover(null)} />
      </>
    )
  }
  return <div ref={box} style={{ height: H }} className="w-full"><svg width={w} height={H} role="img" aria-label={yLabel ?? 'chart'}>{body()}</svg></div>
}

/** Per-frame count with playhead and play-window shading. Used behind the timeline. */
export function Spark({ values, height = 28, color = 'var(--color-dim)' }: { values: number[]; height?: number; color?: string }) {
  const [box, { w }] = useSize<HTMLDivElement>()
  const max = Math.max(1, ...values)
  const d = w && values.length ? values.map((v, i) => `${i ? 'L' : 'M'}${((i / (values.length - 1 || 1)) * w).toFixed(1)},${(height - 1 - (v / max) * (height - 3)).toFixed(1)}`).join('') : ''
  return <div ref={box} style={{ height }} className="absolute inset-0"><svg width={w} height={height} className="block">{d && <><path d={`${d}L${w},${height}L0,${height}Z`} fill={color} opacity={0.18} /><path d={d} fill="none" stroke={color} strokeWidth={1} opacity={0.7} /></>}</svg></div>
}

type GBProps = { groups: { label: string; a: number; b: number }[]; names: [string, string]; colors?: [string, string]; height?: number; domain?: [number, number] }
/** Grouped bars with direct value labels (no legend lookup needed for values). */
export function GroupedBars({ groups, names, colors = ['var(--color-line2)', 'var(--color-accent)'], height = 220, domain = [0, 1] }: GBProps) {
  const [box, { w }] = useSize<HTMLDivElement>()
  const m = { l: 30, r: 8, t: 22, b: 22 }
  const H = height
  const gw = (w - m.l - m.r) / groups.length
  const bw = Math.min(34, gw * 0.28)
  const sy = (v: number) => H - m.b - ((v - domain[0]) / (domain[1] - domain[0])) * (H - m.t - m.b)
  return (
    <div ref={box} style={{ height: H }} className="w-full">
      <svg width={w} height={H} role="img" aria-label={`${names[0]} vs ${names[1]}`}>
        {niceTicks(domain[0], domain[1], 4).map((t) => (<g key={t}><line x1={m.l} x2={w - m.r} y1={sy(t)} y2={sy(t)} stroke="var(--color-line)" /><text x={m.l - 5} y={sy(t) + 3} textAnchor="end" className="num" style={tick}>{t.toFixed(1)}</text></g>))}
        {groups.map((g, i) => {
          const cx = m.l + gw * (i + 0.5)
          return (
            <g key={g.label}>
              {[g.a, g.b].map((v, j) => (<g key={j}><rect x={cx + (j ? 3 : -bw - 3)} y={sy(v)} width={bw} height={Math.max(0, sy(domain[0]) - sy(v))} fill={colors[j]} rx={1.5} />
                <text x={cx + (j ? 3 + bw / 2 : -bw / 2 - 3)} y={sy(v) - 5} textAnchor="middle" className="num" style={{ fontSize: 10.5, fill: j ? 'var(--color-fg)' : 'var(--color-mute)' }}>{v.toFixed(3)}</text></g>))}
              <text x={cx} y={H - 7} textAnchor="middle" style={{ fontSize: 11, fill: 'var(--color-mute)' }}>{g.label}</text>
            </g>
          )
        })}
        <g transform={`translate(${m.l},6)`}>{names.map((n, i) => (<g key={n} transform={`translate(${i * 92},0)`}><rect width={8} height={8} y={-5} rx={1} fill={colors[i]} /><text x={13} y={3} style={{ fontSize: 11, fill: 'var(--color-mute)' }}>{n}</text></g>))}</g>
      </svg>
    </div>
  )
}

/** Horizontal bars, one row per label, value printed at the bar end. */
export function HBars({ rows, highlight = [], height, unit = '' }: { rows: { label: string; value: number }[]; highlight?: string[]; height?: number; unit?: string }) {
  const [box, { w }] = useSize<HTMLDivElement>()
  const rh = 18
  const H = height ?? rows.length * rh + 22
  const lw = 168
  const max = Math.max(1, ...rows.map((r) => r.value))
  const sx = (v: number) => lw + (v / max) * (w - lw - 46)
  return (
    <div ref={box} style={{ height: H }} className="w-full">
      <svg width={w} height={H} role="img">
        {niceTicks(0, max, 4).map((t) => (<g key={t}><line x1={sx(t)} x2={sx(t)} y1={0} y2={H - 16} stroke="var(--color-line)" /><text x={sx(t)} y={H - 4} textAnchor="middle" className="num" style={tick}>{t}</text></g>))}
        {rows.map((r, i) => (
          <g key={r.label} transform={`translate(0,${i * rh + 2})`}>
            <text x={lw - 8} y={11} textAnchor="end" style={{ fontSize: 11, fill: highlight.includes(r.label) ? 'var(--color-fg)' : 'var(--color-mute)' }}>{r.label}</text>
            <rect x={lw} y={2} width={Math.max(1, sx(r.value) - lw)} height={11} rx={1.5} fill={highlight.includes(r.label) ? 'var(--color-accent)' : 'var(--color-line2)'} />
            <text x={sx(r.value) + 5} y={11} className="num" style={{ fontSize: 10.5, fill: 'var(--color-mute)' }}>{r.value}{unit}</text>
          </g>
        ))}
      </svg>
    </div>
  )
}

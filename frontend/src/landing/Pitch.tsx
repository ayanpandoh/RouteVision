import type { ReactNode } from 'react'

export const FIELD_W = 53.33
/** Top-down pitch in yards. y is flipped (y = 0 at the bottom). Children are drawn in yard coordinates, y already flipped via `fy`. */
export const fy = (y: number) => FIELD_W - y

export function Pitch({ x0, x1, y0, y1, children, label = 'Top-down football field', numbers = true, className }:
  { x0: number; x1: number; y0: number; y1: number; children?: ReactNode; label?: string; numbers?: boolean; className?: string }) {
  const lines: number[] = []
  for (let x = Math.ceil(x0 / 5) * 5; x <= x1; x += 5) if (x >= 10 && x <= 110) lines.push(x)
  const hashes: number[] = []
  for (let x = Math.ceil(x0); x <= x1; x++) if (x >= 10 && x <= 110) hashes.push(x)
  return (
    <svg viewBox={`${x0} ${fy(y1)} ${x1 - x0} ${y1 - y0}`} preserveAspectRatio="xMidYMid meet" role="img" aria-label={label} className={className} style={{ display: 'block', width: '100%', height: '100%' }}>
      <rect x={x0 - 40} y={fy(y1) - 40} width={x1 - x0 + 80} height={y1 - y0 + 80} fill="var(--color-field)" />
      {lines.map((x) => <line key={x} x1={x} x2={x} y1={fy(y1) - 40} y2={fy(y0) + 40} stroke="white" strokeOpacity={x % 10 === 0 ? 0.3 : 0.14} strokeWidth={0.1} />)}
      {hashes.map((x) => [23.58, 29.75].map((y) => <line key={`${x}-${y}`} x1={x} x2={x} y1={fy(y) - 0.32} y2={fy(y) + 0.32} stroke="white" strokeOpacity={0.22} strokeWidth={0.08} />))}
      {numbers && lines.filter((x) => x % 10 === 0 && x > 10 && x < 110).map((x) => (
        <text key={x} x={x} y={fy(y0) - 1.1} textAnchor="middle" fontSize={1.9} fill="white" opacity={0.32} className="num">{x <= 60 ? x - 10 : 110 - x}</text>))}
      {children}
    </svg>
  )
}

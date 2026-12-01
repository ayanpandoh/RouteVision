import { useEffect, useRef, useState } from 'react'

export type Box = [number, number, number, number]
export type Replay = { fps: number; n: number; width: number; height: number; first: number; last: number; dets: number[][][]; target: (Box | null)[]; cam: number[][]; meta: { source: string; assist: string[] } }
const ACCENT = 'rgb(104,203,132)'
let cache: Promise<Replay> | null = null
export const loadReplay = () => (cache ??= fetch('/demo/replay/replay.json').then((r) => { if (!r.ok) throw new Error('replay data missing'); return r.json() as Promise<Replay> }))

export const camApply = (m: number[], x: number, y: number): [number, number] => [m[0] * x + m[1] * y + m[2], m[3] * x + m[4] * y + m[5]]
export const camInv = (m: number[]) => { const det = m[0] * m[4] - m[1] * m[3]; return [m[4] / det, -m[1] / det, (m[1] * m[5] - m[4] * m[2]) / det, -m[3] / det, m[0] / det, (m[3] * m[2] - m[0] * m[5]) / det] }

/** The OBJ route-following replay with real detector boxes, a hand-assisted target box and a trail that is
 *  compensated for camera motion (optical flow), so the path stays attached to the field while the camera follows. */
export function ReplayPlayer({ controls = true, autoPlay = true, className = '', label = true }: { controls?: boolean; autoPlay?: boolean; className?: string; label?: boolean }) {
  const [d, setD] = useState<Replay | null>(null)
  const video = useRef<HTMLVideoElement>(null), canvas = useRef<HTMLCanvasElement>(null), wrap = useRef<HTMLDivElement>(null)
  const [frame, setFrame] = useState(0)
  useEffect(() => { loadReplay().then(setD).catch(() => setD(null)) }, [])
  useEffect(() => {
    if (!d) return
    const v = video.current, c = canvas.current, el = wrap.current; if (!v || !c || !el) return
    const ctx = c.getContext('2d'); if (!ctx) return
    let raf = 0, W = 0, H = 0, dpr = 1, last = -1
    const size = () => { dpr = Math.min(2, window.devicePixelRatio || 1); W = el.clientWidth; H = el.clientHeight; c.width = Math.round(W * dpr); c.height = Math.round(H * dpr); last = -1 }
    size(); const ro = new ResizeObserver(size); ro.observe(el)
    const A = (i: number) => d.cam[i]
    const apply = (m: number[], x: number, y: number): [number, number] => [m[0] * x + m[1] * y + m[2], m[3] * x + m[4] * y + m[5]]
    const inv = (m: number[]) => { const det = m[0] * m[4] - m[1] * m[3]; return [m[4] / det, -m[1] / det, (m[1] * m[5] - m[4] * m[2]) / det, -m[3] / det, m[0] / det, (m[3] * m[2] - m[0] * m[5]) / det] }
    const tick = () => {
      raf = requestAnimationFrame(tick)
      const f = Math.max(0, Math.min(d.n - 1, Math.round(v.currentTime * d.fps)))
      if (f === last) return
      last = f; setFrame(f)
      const sx = W / d.width, sy = H / d.height
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H)
      ctx.lineWidth = 1; ctx.strokeStyle = 'rgba(240,242,241,0.5)'
      for (const b of d.dets[f]) ctx.strokeRect(b[0] * sx, b[1] * sy, (b[2] - b[0]) * sx, (b[3] - b[1]) * sy)
      const t = d.target[f]
      if (t) {
        const back = inv(A(f)); ctx.strokeStyle = ACCENT; ctx.lineWidth = 2.4; ctx.lineJoin = 'round'; ctx.beginPath(); let st = false
        for (let k = d.first; k <= Math.min(f, d.last); k++) {
          const tk = d.target[k]; if (!tk) continue
          const w = apply(A(k), (tk[0] + tk[2]) / 2, tk[3]), p = apply(back, w[0], w[1])
          if (!st) { ctx.moveTo(p[0] * sx, p[1] * sy); st = true } else ctx.lineTo(p[0] * sx, p[1] * sy)
        }
        ctx.stroke(); ctx.lineWidth = 2; ctx.strokeRect(t[0] * sx, t[1] * sy, (t[2] - t[0]) * sx, (t[3] - t[1]) * sy)
        ctx.font = '11px "Geist Mono Variable", monospace'; ctx.fillStyle = 'rgba(14,18,16,0.85)'; ctx.fillRect(t[0] * sx, t[1] * sy - 17, 58, 16); ctx.fillStyle = ACCENT; ctx.fillText('TARGET', t[0] * sx + 4, t[1] * sy - 5)
      }
    }
    raf = requestAnimationFrame(tick)
    return () => { cancelAnimationFrame(raf); ro.disconnect() }
  }, [d])
  return (
    <div className={className}>
      <div ref={wrap} className="relative overflow-hidden bg-black" style={{ aspectRatio: d ? `${d.width} / ${d.height}` : '16 / 9' }}>
        <video ref={video} src="/demo/replay/clip.mp4" muted loop playsInline autoPlay={autoPlay} controls={controls} preload="auto" aria-label="Odell Beckham Jr. route-following replay with tracked players and the target receiver's path" className="absolute inset-0 h-full w-full" />
        <canvas ref={canvas} aria-hidden className="pointer-events-none absolute inset-0 h-full w-full" />
        {label && d && <span className="num pointer-events-none absolute left-3 top-3 rounded-[3px] bg-[oklch(0.15_0.004_150/0.86)] px-2 py-1 text-[11px] text-[oklch(0.92_0.004_150)]">{frame < d.first || frame > d.last ? 'Tracking ended' : 'Tracking'} · frame {frame}</span>}
      </div>
      {d && <p className="border-t border-[var(--stage-line)] px-4 py-3 text-xs leading-relaxed text-[var(--stage-mute)]">Beckham vs. Dallas · Week 12, 2014 · route-following replay. Grey boxes: fine-tuned YOLO11s detections. Green: target receiver followed with hand-placed keyframes, with a camera-compensated trail.</p>}
    </div>
  )
}

import { useEffect, useRef, useState } from 'react'
import { camApply, camInv, type Replay } from './ReplayPlayer'

/* Sample "upload": a regular phone-style practice video of a non-professional athlete, with precomputed person
   detections, an automatically followed athlete and a camera-compensated trail (scripts/build_athlete_demo.py). */
let cache: Promise<Replay> | null = null
const load = () => (cache ??= fetch('/demo/athlete/replay.json').then((r) => { if (!r.ok) throw new Error('athlete data missing'); return r.json() as Promise<Replay> }))

/** level 0: plain video, 1: person boxes, 2: boxes + followed athlete and trail */
export function AthleteClip({ level, dim = false }: { level: 0 | 1 | 2; dim?: boolean }) {
  const video = useRef<HTMLVideoElement>(null), canvas = useRef<HTMLCanvasElement>(null), lv = useRef(level)
  const [r, setR] = useState<Replay | null>(null)
  lv.current = level
  useEffect(() => { load().then(setR).catch(() => setR(null)) }, [])
  useEffect(() => {
    const v = video.current; if (!v) return
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) void v.play().catch(() => {}); else v.pause() }, { threshold: 0.1 })
    io.observe(v); return () => io.disconnect()
  }, [])
  useEffect(() => {
    const c = canvas.current, v = video.current; if (!c || !v || !r) return
    const ctx = c.getContext('2d'); if (!ctx) return
    let raf = 0, last = -1, ll = -1
    const tick = () => {
      raf = requestAnimationFrame(tick)
      const f = Math.min(r.n - 1, Math.max(0, Math.floor(v.currentTime * r.fps))), l = lv.current
      if (f === last && l === ll) return
      last = f; ll = l; ctx.clearRect(0, 0, r.width, r.height)
      if (l < 1) return
      ctx.lineWidth = 1.5; ctx.strokeStyle = 'rgba(230,230,230,.85)'
      for (const b of r.dets[f] ?? []) ctx.strokeRect(b[0], b[1], b[2] - b[0], b[3] - b[1])
      const t = r.target[f]
      if (t && l === 1) ctx.strokeRect(t[0], t[1], t[2] - t[0], t[3] - t[1])
      if (l < 2 || !t) return
      const back = camInv(r.cam[f]); ctx.strokeStyle = '#e8b45a'; ctx.lineWidth = 3; ctx.beginPath(); let st = false
      for (let k = r.first; k <= Math.min(f, r.last); k++) {
        const tk = r.target[k]; if (!tk) continue
        const w = camApply(r.cam[k], (tk[0] + tk[2]) / 2, tk[3]), p = camApply(back, w[0], w[1])
        if (!st) { ctx.moveTo(p[0], p[1]); st = true } else ctx.lineTo(p[0], p[1])
      }
      ctx.stroke(); ctx.lineWidth = 2.5; ctx.strokeRect(t[0], t[1], t[2] - t[0], t[3] - t[1])
      ctx.font = '13px sans-serif'; ctx.fillStyle = '#3a2a0c'; ctx.fillRect(t[0], t[1] - 20, 62, 19); ctx.fillStyle = '#f6e3b8'; ctx.fillText('ATHLETE', t[0] + 5, t[1] - 6)
    }
    tick(); return () => cancelAnimationFrame(raf)
  }, [r])
  return (
    <div className="relative overflow-hidden bg-black" style={{ aspectRatio: r ? `${r.width} / ${r.height}` : '16 / 9' }}>
      <video ref={video} src="/demo/athlete/clip.mp4" muted loop playsInline preload="auto" aria-label="Practice video of a non-professional athlete running a speed-out route" className="h-full w-full transition-opacity duration-700" style={{ opacity: dim ? 0.3 : 1 }} />
      <canvas ref={canvas} width={r?.width ?? 960} height={r?.height ?? 540} aria-hidden className="pointer-events-none absolute inset-0 h-full w-full" />
    </div>
  )
}

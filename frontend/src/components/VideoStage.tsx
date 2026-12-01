import { useCallback, useEffect, useImperativeHandle, useRef, useState, type Ref } from 'react'
import type { FramesPayload, Landmark } from '../lib/api'
import { api } from '../lib/api'

export type VideoHandle = { seek: (frame: number, resume?: boolean) => void; toggle: () => void; play: () => void; pause: () => void; step: (n: number) => void; setRate: (r: number) => void }
export type StageMode = 'review' | 'calibrate' | 'region'

type Props = {
  clip: string; frames: FramesPayload | null; fps: number; width: number; height: number
  selected: number[]; onSelect: (id: number, additive: boolean) => void
  onFrame: (f: number) => void; onPlaying: (p: boolean) => void
  mode: StageMode; showBoxes: boolean; showIds: boolean
  landmarks?: Landmark[]; pending?: { frame: number; x: number; y: number } | null; onPick?: (frame: number, x: number, y: number) => void
  roi?: [number, number][]; onRoiPoint?: (x: number, y: number) => void
  handle: Ref<VideoHandle>
}

const css = (name: string) => getComputedStyle(document.documentElement).getPropertyValue(name).trim()

export function VideoStage(p: Props) {
  const vid = useRef<HTMLVideoElement>(null)
  const cvs = useRef<HTMLCanvasElement>(null)
  const box = useRef<HTMLDivElement>(null)
  const hover = useRef<number | null>(null)
  const last = useRef(-1)
  const [still, setStill] = useState<string | null>(null)
  const props = useRef(p); props.current = p
  const colors = useRef<Record<string, string>>({})

  const frameOf = (t: number) => Math.max(0, Math.min(p.frames?.n_frames ?? 1e9, Math.round(t * p.fps)) )
  useImperativeHandle(p.handle, () => ({
    seek: (f, resume) => { const v = vid.current; if (v) { if (!resume) v.pause(); v.currentTime = Math.max(0, f) / p.fps + 0.0005 } },
    toggle: () => { const v = vid.current; if (v) (v.paused ? v.play() : v.pause()) },
    play: () => { vid.current?.play() }, pause: () => { vid.current?.pause() },
    step: (n) => { const v = vid.current; if (v) { v.pause(); v.currentTime = Math.max(0, frameOf(v.currentTime) + n) / p.fps + 0.0005 } },
    setRate: (r) => { if (vid.current) vid.current.playbackRate = r },
  }), [p.fps, p.frames?.n_frames])

  // geometry: where the video's pixels land inside the container (object-fit: contain)
  const geom = useCallback(() => {
    const c = box.current!
    const W = c.clientWidth, H = c.clientHeight
    const s = Math.min(W / p.width, H / p.height)
    return { W, H, s, ox: (W - p.width * s) / 2, oy: (H - p.height * s) / 2 }
  }, [p.width, p.height])

  const draw = useCallback(() => {
    const c = cvs.current, v = vid.current, box_ = box.current
    if (!c || !v || !box_) return
    const { W, H, s, ox, oy } = geom()
    const dpr = window.devicePixelRatio || 1
    if (c.width !== Math.round(W * dpr) || c.height !== Math.round(H * dpr)) { c.width = Math.round(W * dpr); c.height = Math.round(H * dpr); c.style.width = `${W}px`; c.style.height = `${H}px` }
    const g = c.getContext('2d')!
    g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, H)
    if (!Object.keys(colors.current).length) for (const k of ['--color-teamA', '--color-teamB', '--color-dim', '--color-route', '--color-accent', '--color-fg']) colors.current[k] = css(k)
    const col = colors.current
    const pr = props.current
    const f = frameOf(v.currentTime)
    if (pr.showBoxes && pr.frames && pr.mode === 'review') {
      g.font = '500 11px Geist Variable, sans-serif'; g.textBaseline = 'bottom'
      for (const r of pr.frames.frames[String(f)] ?? []) {
        const [id, x1, y1, x2, y2, team] = r
        const sel = pr.selected.includes(id), hov = hover.current === id
        g.lineWidth = sel ? 2.5 : hov ? 2 : 1.25
        g.strokeStyle = sel ? col['--color-route'] : team === 0 ? col['--color-teamA'] : team === 1 ? col['--color-teamB'] : col['--color-dim']
        g.globalAlpha = team < 0 && !sel && !hov ? 0.55 : 1
        g.strokeRect(ox + x1 * s, oy + y1 * s, (x2 - x1) * s, (y2 - y1) * s)
        if (sel || hov || pr.showIds) { g.fillStyle = g.strokeStyle; g.fillText(`${id}`, ox + x1 * s + 1, oy + y1 * s - 2) }
      }
      g.globalAlpha = 1
    }
    if (pr.mode === 'calibrate') {
      const pts = (pr.landmarks ?? []).filter((l) => l.frame === f)
      pts.forEach((l, i) => { const x = ox + l.pixel[0] * s, y = oy + l.pixel[1] * s; g.strokeStyle = '#fff'; g.lineWidth = 1.5; g.beginPath(); g.arc(x, y, 6, 0, 7); g.stroke(); g.fillStyle = col['--color-accent']; g.beginPath(); g.arc(x, y, 3, 0, 7); g.fill(); g.fillStyle = '#fff'; g.font = '11px Geist Variable'; g.fillText(`${i + 1}`, x + 9, y - 4) })
      if (pr.pending && pr.pending.frame === f) { const x = ox + pr.pending.x * s, y = oy + pr.pending.y * s; g.strokeStyle = col['--color-route']; g.lineWidth = 1.5; g.beginPath(); g.moveTo(x - 9, y); g.lineTo(x + 9, y); g.moveTo(x, y - 9); g.lineTo(x, y + 9); g.stroke() }
    }
    if (pr.mode === 'region' && pr.roi?.length) {
      g.strokeStyle = col['--color-accent']; g.lineWidth = 2; g.fillStyle = 'rgba(143,193,155,0.10)'
      g.beginPath(); pr.roi.forEach(([nx, ny], i) => { const x = ox + nx * pr.width * s, y = oy + ny * pr.height * s; i ? g.lineTo(x, y) : g.moveTo(x, y) }); if (pr.roi.length > 2) g.closePath(); g.fill(); g.stroke()
      pr.roi.forEach(([nx, ny]) => { g.fillStyle = col['--color-accent']; g.beginPath(); g.arc(ox + nx * pr.width * s, oy + ny * pr.height * s, 3.5, 0, 7); g.fill() })
    }
    if (f !== last.current) { last.current = f; pr.onFrame(f) }
  }, [geom])

  useEffect(() => {
    let raf = 0
    const loop = () => { draw(); raf = requestAnimationFrame(loop) }
    raf = requestAnimationFrame(loop)
    return () => cancelAnimationFrame(raf)
  }, [draw])

  // In calibrate / region mode the exact frame is shown as a still image: <video> seeking is approximate, a JPEG is not.
  const [stillFrame, setStillFrame] = useState(0)
  useEffect(() => { if (p.mode === 'review') { setStill(null); return } const f = last.current < 0 ? 0 : last.current; setStillFrame(f); setStill(api.frameUrl(p.clip, f, Math.min(p.width, 1600))) }, [p.mode, p.clip, p.width])
  useEffect(() => { if (p.mode !== 'review') { const t = setInterval(() => { const f = frameOf(vid.current?.currentTime ?? 0); if (f !== stillFrame) { setStillFrame(f); setStill(api.frameUrl(p.clip, f, Math.min(p.width, 1600))) } }, 120); return () => clearInterval(t) } }, [p.mode, stillFrame, p.clip, p.width])

  const toVideoPx = (e: React.MouseEvent) => {
    const r = cvs.current!.getBoundingClientRect(); const { s, ox, oy } = geom()
    return { x: (e.clientX - r.left - ox) / s, y: (e.clientY - r.top - oy) / s }
  }
  const hit = (e: React.MouseEvent) => {
    const { x, y } = toVideoPx(e); const f = frameOf(vid.current?.currentTime ?? 0)
    const rows = props.current.frames?.frames[String(f)] ?? []
    const hits = rows.filter((r) => x >= r[1] && x <= r[3] && y >= r[2] && y <= r[4])
    return hits.sort((a, b) => (a[3] - a[1]) * (a[4] - a[2]) - (b[3] - b[1]) * (b[4] - b[2]))[0]?.[0] ?? null
  }
  const onClick = (e: React.MouseEvent) => {
    const { x, y } = toVideoPx(e)
    if (p.mode === 'calibrate') { if (x >= 0 && y >= 0 && x <= p.width && y <= p.height) p.onPick?.(frameOf(vid.current?.currentTime ?? 0), x, y); return }
    if (p.mode === 'region') { if (x >= 0 && y >= 0 && x <= p.width && y <= p.height) p.onRoiPoint?.(x / p.width, y / p.height); return }
    const id = hit(e); if (id !== null) p.onSelect(id, e.shiftKey || e.metaKey)
  }
  return (
    <div ref={box} className="relative size-full overflow-hidden bg-black">
      <video ref={vid} src={api.videoUrl(p.clip)} className="absolute inset-0 size-full object-contain" playsInline muted preload="auto"
        onPlay={() => p.onPlaying(true)} onPause={() => p.onPlaying(false)} onLoadedMetadata={() => draw()} />
      {still && <img src={still} alt="" className="absolute inset-0 size-full object-contain" draggable={false} />}
      <canvas ref={cvs} className="absolute inset-0" style={{ cursor: p.mode === 'review' ? (hover.current !== null ? 'pointer' : 'default') : 'crosshair' }}
        onClick={onClick} onMouseMove={(e) => { if (p.mode === 'review') hover.current = hit(e) }} onMouseLeave={() => { hover.current = null }} />
    </div>
  )
}

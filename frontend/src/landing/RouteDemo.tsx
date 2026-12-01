import { useEffect, useMemo, useRef, useState } from 'react'
import { Pitch, fy } from './Pitch'

/* One real play, processed offline by the project's own pipeline (scripts/build_route_demo.py).
   Boxes and IDs: fine-tuned YOLO11s + BoT-SORT. Field positions: approximate hand-placed homography.
   Route type: trained GRU on 2018 NFL tracking data, ranking only. Nothing here is generated at view time. */

type Row = [number, number, number, number, number, number, number, number]
type Frame = { p: Row[]; r: [number, number, number, number]; f: [number, number]; v: number; s: number | null }
type Band = { time_s: number; n: number; p10: [number, number]; median: [number, number]; p90: [number, number] }
type Data = {
  meta: { receiver_team: number; title: string; player: string; source: string; calibration: { landmarks: number; mean_fit_residual_yd: number }; assist: string[]; warnings: string[] }
  fps: number; n: number; width: number; height: number; snap: number; end: number
  frames: Frame[]; trajectory: [number, number, number][]
  prediction: { top: { label: string; confidence: number }[]; threshold: number; note: string; breaks: { time_s: number; angle_deg: number; depth_yd: number }[] }
  metrics: Record<string, number>
  cohort: { label: string; n: number; games: number; stats: Record<string, { p10: number; median: number; p90: number }>; bands: Band[]; note: string }
  neighbors: { label: string; position: string; season: number; duration_s: number; depth_yd: number; dtw_yd: number }[]
}

const TEAM = ['rgb(236,138,88)', 'rgb(140,208,228)']
const ACCENT = 'rgb(104,203,132)', INK = 'rgb(240,242,241)'

function useRouteData() {
  const [d, setD] = useState<Data | null>(null)
  const [err, setErr] = useState('')
  useEffect(() => { fetch('/demo/route/route.json').then((r) => (r.ok ? r.json() : Promise.reject(new Error('route demo data missing')))).then(setD).catch((e: Error) => setErr(e.message)) }, [])
  return { d, err }
}

function pct(v: number, s: { p10: number; median: number; p90: number } | undefined) {
  if (!s) return null
  if (v <= s.p10) return '<10'
  if (v >= s.p90) return '>90'
  return v <= s.median ? '10–50' : '50–90'
}

export function RouteDemo({ embedded = false, part = 'all' }: { embedded?: boolean; part?: 'all' | 'spatial' | 'route' }) {
  const { d, err } = useRouteData()
  const video = useRef<HTMLVideoElement>(null), wrap = useRef<HTMLDivElement>(null), canvas = useRef<HTMLCanvasElement>(null)
  const [fi, setFi] = useState(0)
  const fiRef = useRef(0)
  const rteam = d?.meta.receiver_team ?? 0

  useEffect(() => {
    if (!d) return
    const v = video.current, c = canvas.current, el = wrap.current; if (!v || !c || !el) return
    const ctx = c.getContext('2d'); if (!ctx) return
    let raf = 0, W = 0, H = 0, dpr = 1, last = -1
    const size = () => { dpr = Math.min(2, window.devicePixelRatio || 1); W = el.clientWidth; H = el.clientHeight; c.width = Math.round(W * dpr); c.height = Math.round(H * dpr); last = -1 }
    size(); const ro = new ResizeObserver(size); ro.observe(el)
    const tick = () => {
      raf = requestAnimationFrame(tick)
      const f = Math.max(0, Math.min(d.n - 1, Math.round(v.currentTime * d.fps)))
      if (f === last) return
      last = f; fiRef.current = f; setFi(f)
      const sx = W / d.width, sy = H / d.height, fr = d.frames[f]
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H)
      ctx.lineWidth = 1
      for (const r of fr.p) { ctx.strokeStyle = 'rgba(240,242,241,0.55)'; ctx.strokeRect(r[1] * sx, r[2] * sy, (r[3] - r[1]) * sx, (r[4] - r[2]) * sy) }
      // progressive trail from the snap, in pixel space
      ctx.strokeStyle = ACCENT; ctx.lineWidth = 2.4; ctx.beginPath(); let started = false
      for (let k = d.snap; k <= f; k++) { const b = d.frames[k].r, x = ((b[0] + b[2]) / 2) * sx, y = b[3] * sy; if (!started) { ctx.moveTo(x, y); started = true } else ctx.lineTo(x, y) }
      ctx.stroke()
      const b = fr.r; ctx.strokeStyle = ACCENT; ctx.lineWidth = 2; ctx.strokeRect(b[0] * sx, b[1] * sy, (b[2] - b[0]) * sx, (b[3] - b[1]) * sy)
      ctx.font = '11px "Geist Mono Variable", monospace'; ctx.fillStyle = 'rgba(14,18,16,0.85)'; ctx.fillRect(b[0] * sx, b[1] * sy - 17, 74, 16); ctx.fillStyle = ACCENT; ctx.fillText('TARGET #18', b[0] * sx + 4, b[1] * sy - 5)
    }
    raf = requestAnimationFrame(tick)
    return () => { cancelAnimationFrame(raf); ro.disconnect() }
  }, [d])

  const view = useMemo(() => {
    if (!d) return null
    const pts = d.frames.flatMap((f) => [...f.p.map((r) => [r[6], r[7]]), f.f])
    const xs = pts.map((q) => q[0]), ys = pts.map((q) => q[1])
    const x0 = Math.min(...xs) - 3, x1 = Math.max(...xs) + 3, y0 = Math.min(...ys) - 3, y1 = Math.max(...ys) + 3
    return { x0, x1, y0, y1 }
  }, [d])

  if (err) return <section id="route-demo" className="border-t border-line"><p className="mx-auto max-w-[1440px] px-6 py-10 text-sm text-mute">{err}</p></section>
  if (!d || !view) return <section id="route-demo" className="border-t border-line"><div className="mx-auto h-[420px] max-w-[1440px]" /></section>

  const fr = d.frames[Math.min(fi, d.n - 1)]
  const live = fi >= d.snap && fi <= d.end
  const path = d.frames.slice(d.snap, Math.min(fi, d.end) + 1).map((f) => f.f)
  const traj = d.trajectory, t = Math.max(0, (fi - d.snap) / d.fps)
  const shown = traj.filter((p) => p[0] <= t + 1e-6)
  const bands = d.cohort.bands
  const bx = (v: number) => 8 + v * 10.5, by = (v: number) => 34 - v * 5
  const poly = (k: 'p10' | 'p90' | 'median', band = bands) => band.map((b) => `${bx(b[k][0])},${by(b[k][1])}`).join(' ')
  const top = d.prediction.top

  return (
    <section id={embedded ? undefined : 'route-demo'} className={embedded ? '' : 'scroll-mt-14 border-t border-line'}>
      <div className={embedded ? '' : 'mx-auto max-w-[1440px] px-[clamp(20px,4vw,56px)] py-[clamp(40px,6vw,88px)]'}>
        {!embedded && <div className="mb-8 grid items-end gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
          <h2 className="display text-[clamp(2rem,4vw,3.6rem)]">One play, read end to end.</h2>
          <p className="max-w-[56ch] text-mute leading-relaxed">Detection, tracking, a hand-guided field projection, route extraction, a route-type ranking from a model trained on NFL tracking data, and a comparison with real historical routes. All results below were computed ahead of time from this clip.</p>
        </div>}

        <div className="grid gap-5 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
          <div>
            <div ref={wrap} className="relative overflow-hidden rounded-[4px] bg-black" style={{ aspectRatio: `${d.width} / ${d.height}` }}>
              <video ref={video} src="/demo/route/clip.mp4" muted loop playsInline autoPlay controls preload="auto" aria-label="Football play with detected players and the target receiver's route" className="absolute inset-0 h-full w-full" />
              <canvas ref={canvas} aria-hidden className="pointer-events-none absolute inset-0 h-full w-full" />
              <span className="num pointer-events-none absolute left-3 top-3 rounded-[3px] bg-[oklch(0.15_0.004_150/0.86)] px-2 py-1 text-[11px] text-[oklch(0.92_0.004_150)]">{live ? 'Route' : fi < d.snap ? 'Pre-snap' : 'After route window'} · frame {fi}</span>
            </div>
            <p className="mt-2 text-xs leading-relaxed text-dim">{d.meta.source} Boxes are stored model output. Receiver chosen by hand; tracker IDs linked by hand across a detection gap.</p>
          </div>

          <div className="grid gap-5">
            {part !== 'route' && <div className="overflow-hidden rounded-[4px] border border-[var(--stage-line)] bg-[var(--stage)]">
              <div className="aspect-[1.6]"><Pitch x0={view.x0} x1={view.x1} y0={view.y0} y1={view.y1} label="Top-down reconstruction of the play">
                {fr.p.map((r) => <circle key={r[0]} cx={r[6]} cy={fy(r[7])} r={0.55} fill={r[5] === rteam ? TEAM[0] : TEAM[1]} opacity={0.85} />)}
                {path.length > 1 && <polyline points={path.map((q) => `${q[0]},${fy(q[1])}`).join(' ')} fill="none" stroke={ACCENT} strokeWidth={0.38} strokeLinejoin="round" />}
                <circle cx={fr.f[0]} cy={fy(fr.f[1])} r={0.95} fill={ACCENT} stroke={INK} strokeWidth={0.18} />
              </Pitch></div>
              <p className="num border-t border-[var(--stage-line)] px-3 py-2 text-[11px] text-[var(--stage-mute)]">Top-down view · approximate calibration, {d.meta.calibration.landmarks} landmarks, unvalidated</p>
            </div>}

            {part !== 'spatial' && <div className="overflow-hidden rounded-[4px] border border-[var(--stage-line)] bg-[var(--stage)] text-[var(--stage-fg)]">
              <svg viewBox="0 0 120 64" className="block w-full" role="img" aria-label="Extracted route over the historical middle range for the model's top-ranked route type">
                <line x1={bx(0)} x2={bx(10.5)} y1={by(0)} y2={by(0)} stroke="white" strokeOpacity={0.14} strokeWidth={0.3} />
                {[0, 2, 4, 6, 8, 10].map((v) => <text key={v} x={bx(v)} y={62} fontSize={3} fill="white" opacity={0.4} textAnchor="middle" className="num">{v}</text>)}
                <polyline points={poly('p10')} fill="none" stroke="white" strokeOpacity={0.22} strokeWidth={0.4} />
                <polyline points={poly('p90')} fill="none" stroke="white" strokeOpacity={0.22} strokeWidth={0.4} />
                <polyline points={poly('median')} fill="none" stroke="white" strokeOpacity={0.6} strokeWidth={0.7} strokeDasharray="1.6 1.2" />
                {shown.length > 1 && <polyline points={shown.map((p) => `${bx(p[1])},${by(p[2])}`).join(' ')} fill="none" stroke={ACCENT} strokeWidth={1.2} strokeLinejoin="round" />}
                {shown.length > 0 && <circle cx={bx(shown[shown.length - 1][1])} cy={by(shown[shown.length - 1][2])} r={1.5} fill={ACCENT} />}
                <text x={116} y={7} fontSize={3} fill="white" opacity={0.7} textAnchor="end">yards downfield → · dashed: historical median · faint lines: 10th and 90th percentile</text>
              </svg>
              <p className="num border-t border-[var(--stage-line)] px-3 py-2 text-[11px] text-[var(--stage-mute)]">Route vs {d.cohort.n.toLocaleString()} {d.cohort.label} routes · {d.cohort.games} games, 2018 season</p>
            </div>}
          </div>
        </div>

        {part !== 'spatial' && <div className="mt-6 grid gap-x-10 gap-y-6 border-t border-line pt-6 md:grid-cols-3">
          <div>
            <h3 className="text-base font-medium">Route ranking</h3>
            <ul className="mt-3 grid gap-2">
              {top.map((p) => <li key={p.label} className="grid grid-cols-[4.5rem_1fr_3rem] items-center gap-3 text-sm"><span>{p.label}</span><span className="h-1.5 bg-raised"><span className="block h-full bg-accent" style={{ width: `${p.confidence * 100}%` }} /></span><span className="num text-right text-mute">{(p.confidence * 100).toFixed(0)}%</span></li>)}
            </ul>
            <p className="mt-3 text-xs leading-relaxed text-dim">{d.prediction.note} Only about 2 seconds of the route are visible, so this is not a verdict.</p>
          </div>
          <div>
            <h3 className="text-base font-medium">Measured from this clip <span className="ml-1 rounded-[3px] bg-[oklch(0.81_0.11_85)] px-1.5 py-0.5 text-[11px] font-medium text-[oklch(0.2_0.02_85)]">Approximate</span></h3>
            <dl className="num mt-3 grid grid-cols-[1fr_auto_auto] gap-x-4 gap-y-1 text-sm">
              {([['depth_yd', 'Depth', 'yd'], ['width_yd', 'Width', 'yd'], ['peak_speed_yps', 'Peak speed', 'yd/s'], ['break_angle_deg', 'Break angle', '°']] as const).map(([k, l, u]) => (
                <div key={k} className="contents"><dt className="text-mute">{l}</dt><dd className="text-right">{d.metrics[k]?.toFixed(1)} {u}</dd><dd className="w-14 text-right text-xs text-dim">{pct(d.metrics[k], d.cohort.stats[k]) ? `p${pct(d.metrics[k], d.cohort.stats[k])}` : ''}</dd></div>
              ))}
              <div className="contents"><dt className="text-mute">Speed now</dt><dd className="text-right">{live ? fr.v.toFixed(1) : '–'} yd/s</dd><dd /></div>
              <div className="contents"><dt className="text-mute">Nearest opponent now</dt><dd className="text-right">{live && fr.s != null ? fr.s.toFixed(1) : '–'} yd</dd><dd /></div>
            </dl>
            <p className="mt-3 text-xs leading-relaxed text-dim">Percentiles compare with the historical {d.cohort.label} routes. Separation uses detected opponents only, and a defender hidden from the detector is missed. Yard values depend on an unvalidated calibration.</p>
          </div>
          <div>
            <h3 className="text-base font-medium">Closest historical routes</h3>
            <ul className="num mt-3 grid gap-1 text-sm">
              {d.neighbors.map((n, i) => <li key={i} className="grid grid-cols-[1fr_auto_auto] gap-3"><span>{n.label} · {n.position} · {n.season}</span><span className="text-mute">{n.depth_yd.toFixed(1)} yd</span><span className="text-dim">dtw {n.dtw_yd.toFixed(2)}</span></li>)}
            </ul>
            <p className="mt-3 text-xs leading-relaxed text-dim">Nearest by dynamic time warping among {d.cohort.label} routes. {d.cohort.note}</p>
          </div>
        </div>}

        {!embedded && <details className="mt-6 border-t border-line pt-4 text-sm text-mute">
          <summary className="cursor-pointer text-fg">What was done by hand</summary>
          <ul className="mt-3 list-disc pl-5 leading-relaxed">{d.meta.assist.map((a) => <li key={a}>{a}</li>)}</ul>
        </details>}
      </div>
    </section>
  )
}

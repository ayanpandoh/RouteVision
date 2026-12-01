import { useEffect, useMemo, useRef, useState } from 'react'
import type { Demo } from './data'

/** Image coordinates only. Never join gaps or convert a broadcast pan into a route. */
export function trackSegments(d: Demo, id: number, end: number) {
  const segments: [number, number][][] = []
  let segment: [number, number][] = []
  for (let f = 0; f <= end; f++) {
    const row = d.frames[f]?.find(r => r[0] === id)
    if (!row) { if (segment.length) segments.push(segment); segment = []; continue }
    segment.push([(row[1] + row[3]) / 2, row[4]])
  }
  if (segment.length) segments.push(segment)
  return segments
}

export function ClipSpatial({ d, mode = 'path' }: { d: Demo; mode?: 'points' | 'path' }) {
  const video = useRef<HTMLVideoElement>(null)
  const [frame, setFrame] = useState(0)
  const tracks = useMemo(() => {
    const count = new Map<number, number>()
    d.frames.forEach(rows => rows.forEach(r => count.set(r[0], (count.get(r[0]) ?? 0) + 1)))
    return [...count].sort((a, b) => b[1] - a[1])
  }, [d])
  const [selected, setSelected] = useState(tracks[0]?.[0] ?? 0)
  const rows = d.frames[frame] ?? [], current = rows.find(r => r[0] === selected)
  const segments = useMemo(() => trackSegments(d, selected, frame), [d, selected, frame])
  useEffect(() => {
    const v = video.current
    if (!v) return
    let raf = 0
    const sync = () => { setFrame(Math.min(d.n - 1, Math.floor(v.currentTime * d.fps))); raf = requestAnimationFrame(sync) }
    sync()
    const observer = new IntersectionObserver(([entry]) => { if (!entry.isIntersecting) v.pause() })
    observer.observe(v)
    return () => { cancelAnimationFrame(raf); observer.disconnect() }
  }, [d])
  return <div>
    <div className="relative aspect-video overflow-hidden rounded-sm bg-black">
      <video ref={video} src="/demo/play.mp4" controls playsInline preload="auto" aria-label="OBJ spatial inspection video" className="h-full w-full" />
      <svg viewBox={`0 0 ${d.width} ${d.height}`} aria-hidden className="pointer-events-none absolute inset-0 h-full w-full">
        {rows.map(r => <circle key={r[0]} cx={(r[1]+r[3])/2} cy={r[4]} r={r[0]===selected?5:3} fill={r[0]===selected?'#ffe7a0':'#a6e6b7'} stroke="#102719" strokeWidth="1" />)}
        {mode==='path' && segments.map((points,i)=><polyline key={i} points={points.map(p=>p.join(',')).join(' ')} fill="none" stroke="#ffe7a0" strokeWidth="2" />)}
      </svg>
    </div>
    <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
      <span>{mode==='points'?'Tracked foot points':'Selected track in camera pixels'} · Frame {frame}</span>
      <label>Track <select aria-label="Spatial inspection track" value={selected} onChange={e=>setSelected(+e.target.value)} className="ml-2 rounded-sm border border-line2 bg-bg px-2 py-1">{tracks.map(([id,n])=><option key={id} value={id}>#{id} · {n} frames</option>)}</select></label>
    </div>
    <svg viewBox={`0 0 ${d.width} ${d.height}`} role="img" aria-label="Image-plane projection of the same OBJ frame, not a calibrated football field" className="mt-3 hidden max-h-40 w-full sm:block rounded-sm bg-[var(--stage)]">
      {[.25,.5,.75].map(k=><g key={k} stroke="#ffffff" strokeOpacity=".12"><line x1={d.width*k} x2={d.width*k} y1="0" y2={d.height}/><line x1="0" x2={d.width} y1={d.height*k} y2={d.height*k}/></g>)}
      {mode==='path' && segments.map((points,i)=><polyline key={i} points={points.map(p=>p.join(',')).join(' ')} fill="none" stroke="#ffe7a0" strokeWidth="2"/>)}
      {rows.map(r=><circle key={r[0]} cx={(r[1]+r[3])/2} cy={r[4]} r={r[0]===selected?5:3} fill={r[0]===selected?'#ffe7a0':'#a6e6b7'}/>)}
    </svg>
    <p className="mt-2 text-xs leading-relaxed text-dim">{current ? `Track #${selected}: x ${((current[1]+current[3])/2).toFixed(0)}, y ${current[4].toFixed(0)} px.` : `Track #${selected} is absent in this frame; no position is invented.`} Image coordinates, not field yards. Camera motion contributes to the path; gaps remain disconnected. Tracker IDs do not identify Beckham.</p>
  </div>
}

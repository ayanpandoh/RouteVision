import { useEffect, useRef, useState } from 'react'
import type { Demo } from './data'

type Player = [number, number, number, number]
export type SpatialFrame = { players: Player[]; separation: number | null; H: number[][] } | null
export type Spatial = { frames: SpatialFrame[]; receiver_track: number; defender_track: number; valid_range: [number, number] }
export function fieldFrame(data: Spatial, frame: number): SpatialFrame {
  return frame < data.valid_range[0] || frame > data.valid_range[1] ? null : data.frames[frame] ?? null
}

/** Only stored, bounded homographies and observed tracks; missing frames stay missing. */
export function FieldPlay({ d }: { d: Demo; mode?: string }) {
  const [spatial, setSpatial] = useState<Spatial | null>(null), [error, setError] = useState(false)
  const [frame, setFrame] = useState(0)
  const video = useRef<HTMLVideoElement>(null)
  useEffect(() => { let live=true; fetch('/demo/spatial.json').then(r=>{if(!r.ok)throw Error();return r.json()}).then(s=>{if(live)setSpatial(s)}).catch(()=>{if(live)setError(true)});return()=>{live=false} }, [])
  useEffect(()=>{const v=video.current;if(!v)return;let raf=0
    const tick=()=>{setFrame(Math.min(d.n-1,Math.floor(v.currentTime*d.fps)));raf=requestAnimationFrame(tick)};tick()
    const observer=new IntersectionObserver(([e])=>{if(!e.isIntersecting)v.pause()});observer.observe(v)
    return()=>{cancelAnimationFrame(raf);observer.disconnect()}
  },[d])
  const current=spatial?fieldFrame(spatial,frame):null
  const rx=current?.players.find(p=>p[0]===spatial?.receiver_track), cb=current?.players.find(p=>p[0]===spatial?.defender_track)
  const X=(x:number)=>(x-35)*16, Y=(y:number)=>12+y*6
  function trail(id:number) {
    const paths:string[]=[]; let path=''
    for(let f=0;f<=frame;f++) {const p=spatial && fieldFrame(spatial,f)?.players.find(p=>p[0]===id)
      if(!p){if(path)paths.push(path);path='';continue}path+=`${path?' L':'M'}${X(p[1])},${Y(p[2])}`}
    if(path)paths.push(path);return paths
  }
  return <div>
    <video ref={video} src="/demo/play.mp4" controls playsInline preload="metadata" aria-label="OBJ video synchronized to estimated field" className="max-h-[280px] w-full rounded-sm bg-black"/>
    <div className="mt-3 overflow-hidden rounded-sm border border-line bg-[#193b2a] text-[#e5efe7]">
      <div className="flex flex-wrap justify-between gap-2 border-b border-white/15 px-3 py-2 text-xs"><span>OBJ play · estimated field position</span><span>Experimental · { (frame/d.fps).toFixed(2)}s</span></div>
      <svg viewBox="0 0 640 345" className="max-h-[270px] w-full" role="img" aria-label="Green football field with projected player positions and estimated pair separation">
        <rect x="0" y="12" width="640" height="320" fill="none" stroke="#d7e8d9" strokeWidth="1"/>
        {[35,40,45,50,55,60,65,70,75].map(x=><g key={x}><line x1={X(x)} x2={X(x)} y1="12" y2="332" stroke="white" strokeOpacity=".25"/><text x={X(x)+4} y="325" fill="#d7e8d9" fontSize="10">{x<=60?x-10:110-x}</text></g>)}
        {Array.from({length:40},(_,i)=>36+i).map(x=><g key={x} stroke="white" strokeOpacity=".3">{[23.5833,29.75].map(y=><line key={y} x1={X(x)} x2={X(x)} y1={Y(y)-2} y2={Y(y)+2}/>)}</g>)}
        {current && spatial && <>
          {[spatial.receiver_track,spatial.defender_track].map((id,i)=>trail(id).map((path,k)=><path key={`${id}-${k}`} d={path} stroke={i?'#a6c7ec':'#ffd58d'} fill="none" strokeWidth="2"/>))}
          {current.players.map(p=><g key={p[0]}><circle cx={X(p[1])} cy={Y(p[2])} r={p[0]===spatial.receiver_track||p[0]===spatial.defender_track?5:3} fill={p[0]===spatial.receiver_track?'#ffd58d':p[0]===spatial.defender_track?'#a6c7ec':'#d1e0d4'} opacity={p[0]===spatial.receiver_track||p[0]===spatial.defender_track?1:.5}/></g>)}
          {rx&&cb&&<><line x1={X(rx[1])} y1={Y(rx[2])} x2={X(cb[1])} y2={Y(cb[2])} stroke="#fff" strokeDasharray="3 3"/><text x={(X(rx[1])+X(cb[1]))/2} y={Math.max(24,Math.min(Y(rx[2]),Y(cb[2]))-10)} textAnchor="middle" fill="white" fontSize="12">≈ {current.separation?.toFixed(1)} yd</text></>}
        </>}
        {!current&&<text x="320" y="165" textAnchor="middle" fill="#e5efe7" fontSize="15">{error?'Calibration data unavailable':spatial?'Outside calibrated view':'Loading field projection…'}</text>}
      </svg>
      <div className="flex flex-wrap justify-between gap-2 border-t border-white/15 px-3 py-2 text-xs"><span><span className="text-[#ffd58d]">Receiver track #1</span> / <span className="text-[#a6c7ec]">Defender track #13</span></span><span>{current?.separation!=null?`≈ ${current.separation.toFixed(1)} yd pair separation`:'Separation unavailable'}</span></div>
    </div>
    <label className="mt-3 flex items-center gap-3 text-xs">Play position<input aria-label="Field play frame" type="range" min="0" max={d.n-1} value={frame} onChange={e=>{const f=+e.target.value;if(video.current){video.current.pause();video.current.currentTime=f/d.fps}setFrame(f)}} className="min-w-0 flex-1 accent-accent"/><span>{frame}/{d.n-1}</span></label>
    <p className="mt-2 text-xs leading-relaxed text-dim">Manual field landmarks + per-frame camera registration. Estimates available for frames 0–95 only (opening 3.2s). Pair separation is not nearest-defender separation or validated tracking accuracy. No route is invented while the receiver is off-screen.</p>
  </div>
}

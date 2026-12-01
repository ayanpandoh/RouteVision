import { useEffect, useId, useRef, useState } from 'react'
import type { Graphic, Sample } from '../lib/routeProject'

export function RouteGraphic({data,showVideo=true}:{data:Graphic;showVideo?:boolean}) {
 const clipId=useId()
 const end=Math.max(0,...data.samples.map(s=>s.time),...(data.views??[]).flatMap(v=>v.anchors.map(a=>a.time))),[time,setTime]=useState<number|null>(null),t=time??Math.max(0,...data.samples.map(s=>s.time))
 const [playing,setPlaying]=useState(false)
 const observedEnd=Math.max(0,...data.samples.map(s=>s.time))
 useEffect(()=>{
  if(!playing)return
  let raf=0,last=performance.now()
  const tick=(now:number)=>{const dt=(now-last)/1000;last=now;setTime(old=>{const next=(old??0)+dt;if(next>=observedEnd){setPlaying(false);return observedEnd}return next});raf=requestAnimationFrame(tick)}
  raf=requestAnimationFrame(tick);return()=>cancelAnimationFrame(raf)
 },[playing,observedEnd])
 const video=useRef<HTMLVideoElement>(null)
 const [viewId,setViewId]=useState(data.views?.[0]?.id??'')
 const [clips,setClips]=useState<{name:string;fps:number}[]>([])
 useEffect(()=>{fetch('/api/clips').then(r=>r.json()).then(setClips).catch(()=>{})},[])
 const view=data.views?.find(v=>v.id===viewId),fps=clips.find(c=>c.name===view?.clip)?.fps
 const anchors=view?[...view.anchors].sort((a,b)=>a.time-b.time):[]
 const sourceFrame=(()=>{for(let i=0;i<anchors.length-1;i++){const a=anchors[i],b=anchors[i+1];if(t>=a.time&&t<=b.time)return a.frame+(t-a.time)/(b.time-a.time)*(b.frame-a.frame)}return null})()
 useEffect(()=>{if(video.current&&fps&&sourceFrame!=null&&Math.abs(video.current.currentTime-sourceFrame/fps)>.12)video.current.currentTime=sourceFrame/fps},[sourceFrame,fps,viewId])
 const [role,setRole]=useState<'receiver'|'defender'>('receiver')
 const samples=data.samples.filter(s=>s.time<=t)
 const nearest=new Map<string,Sample>()
 for(const s of data.samples){const key=s.view+':'+s.role,old=nearest.get(key);if(Math.abs(s.time-t)<.06&&(!old||Math.abs(s.time-t)<Math.abs(old.time-t)))nearest.set(key,s)}
 const dots=[...nearest.values()]
 const views=[...new Set(samples.map(s=>s.view))]
 const pairMap=new Map<string,Graphic['separation'][number]>()
 for(const p of data.separation){const old=pairMap.get(p.view);if(Math.abs(p.time-t)<.06&&(!old||Math.abs(p.time-t)<Math.abs(old.time-t)))pairMap.set(p.view,p)}
 const pairs=[...pairMap.values()]
 const conflict=data.conflicts.some(c=>Math.abs(c.time-t)<.06)
 const centerX=data.samples.length?(Math.min(...data.samples.map(s=>s.x))+Math.max(...data.samples.map(s=>s.x)))/2:60
 const spread=data.samples.length?Math.max(...data.samples.map(s=>s.x))-Math.min(...data.samples.map(s=>s.x)):0
 const fieldWidth=Math.max(44,spread+20)
 const minX=Math.max(0,Math.min(120-fieldWidth,centerX-fieldWidth/2)),maxX=Math.min(120,minX+fieldWidth)
 const centerY=data.samples.length?(Math.min(...data.samples.map(s=>s.y))+Math.max(...data.samples.map(s=>s.y)))/2:26.6667
 const bottom=Math.max(0,Math.min(53.3333-24,centerY-12))
 const y0=(53.3333-bottom-24)*6,y1=144
 const color=(r:string)=>r==='receiver'?'#e8f2e9':'#e2ba7c'
 const xy=(s:Sample)=>`${s.x*6},${(53.3333-s.y)*6}`
 const segments=(view:string,r:string)=>{const groups:Sample[][]=[];let group:Sample[]=[];for(const s of samples.filter(s=>s.view===view&&s.role===r)){if(group.length&&(s.time-group[group.length-1].time>.15||s.method.includes('manual'))){groups.push(group);group=[]}group.push(s)}if(group.length)groups.push(group);return groups}
 return <div>
  {view&&showVideo&&<><div className="mb-2 flex flex-wrap justify-between gap-2 text-xs"><label>Camera <select aria-label="Graphic camera" className="border border-line bg-bg px-2 py-1" value={viewId} onChange={e=>setViewId(e.target.value)}>{data.views?.map(v=><option key={v.id} value={v.id}>{v.name}</option>)}</select></label><span>{view.alignment_confirmed?'Alignment reviewed':'Alignment needs review'}</span></div>{sourceFrame!=null?<video key={view.clip} ref={video} src={`/api/clips/${encodeURIComponent(view.clip)}/video`} controls playsInline preload="metadata" onLoadedMetadata={()=>{if(video.current&&fps&&sourceFrame!=null)video.current.currentTime=sourceFrame/fps}} onTimeUpdate={()=>{if(!video.current||!fps)return;const f=video.current.currentTime*fps;for(let i=0;i<anchors.length-1;i++){const a=anchors[i],b=anchors[i+1];if(f>=a.frame&&f<=b.frame){setTime(a.time+(f-a.frame)/(b.frame-a.frame)*(b.time-a.time));break}}}} className="max-h-52 w-full bg-black" aria-label="Source angle for generated route"/>:<p className="border border-line p-4 text-xs">This angle does not cover the selected play time.</p>}</>}

  <div className="flex flex-wrap justify-between gap-3 py-3 text-xs"><span>Calibration preview · Independent review pending</span><label>Emphasis <select className="border border-line bg-bg px-2 py-1" value={role} onChange={e=>setRole(e.target.value as typeof role)}><option value="receiver">Receiver</option><option value="defender">Defender</option></select></label></div>
  <div className="overflow-hidden rounded border border-[#355343] bg-[#13291f] text-[#e8f2e9]">
   <div className="flex items-center justify-between border-b border-[#355343] px-4 py-3 text-xs">
    <span>Field view <span className="ml-2 text-[#b5c9bc]">· Observed route</span></span>
    <span className="font-mono tabular-nums">{t.toFixed(2)} s</span>
   </div>
   <svg viewBox={`${minX*6} ${y0} ${(maxX-minX)*6} ${y1}`} preserveAspectRatio="xMidYMid meet" role="img" aria-label="Multi-angle route graphic in estimated field yards" className="w-full" style={{height:'clamp(260px,30vw,360px)',background:'#1e3c2c'}}>
   <defs><clipPath id={clipId}><rect x={minX*6} y={y0} width={(maxX-minX)*6} height={y1}/></clipPath></defs><g clipPath={`url(#${clipId})`}>
   {Array.from({length:24},(_,i)=>i*5).map(x=><rect key={x} x={x*6} y="0" width="30" height="320" fill="white" opacity={x%10===0?.022:0}/>)}
   <path d="M0 1H720 M0 319H720" stroke="#d4e3d8" strokeWidth="1"/>
   {Array.from({length:21},(_,i)=>10+i*5).map(x=><g key={x}>
    <line x1={x*6} x2={x*6} y1="0" y2="320" stroke="#d4e3d8" strokeOpacity={x%10===0?.34:.18} strokeWidth=".5"/>
    {x%10===0&&x>minX+2&&x<maxX-2&&[y0+18,y0+y1-12].map(y=><text key={y} x={x*6} y={y} textAnchor="middle" fontSize="10" fontFamily="Geist Mono, monospace" fill="#b7cabb" opacity=".65">{x<=60?x-10:110-x}</text>)}
   </g>)}
   {Array.from({length:101},(_,i)=>10+i).flatMap(x=>[23.5833,29.75].map(y=><line key={x+':'+y} x1={x*6} x2={x*6} y1={(53.3333-y)*6-1.3} y2={(53.3333-y)*6+1.3} stroke="#d4e3d8" strokeOpacity=".35" strokeWidth=".5"/>))}
   {views.flatMap(v=>['receiver','defender'].flatMap(r=>segments(v,r).map((g,i)=><g key={v+r+i}>
    <polyline points={g.map(xy).join(' ')} fill="none" stroke={color(r)} opacity={r===role?.95:.48} strokeWidth={r===role?1.2:.8} strokeLinejoin="round" strokeLinecap="round" strokeDasharray={r==='defender'?'2 2':undefined}/>
    {g.length>1&&<circle cx={g[0].x*6} cy={(53.3333-g[0].y)*6} r="1.8" fill="#1e3c2c" stroke={color(r)} strokeWidth=".7"/>}
   </g>)))}
   {data.quality_validated&&!conflict&&pairs.map(p=>{const r=dots.find(s=>s.view===p.view&&s.role==='receiver'&&s.frame===p.frame),d=dots.find(s=>s.view===p.view&&s.role==='defender'&&s.frame===p.frame);if(!r||!d)return null;const x=(r.x+d.x)*3,y=(53.3333-(r.y+d.y)/2)*6;return <g key={p.view}>
    <line x1={r.x*6} y1={(53.3333-r.y)*6} x2={d.x*6} y2={(53.3333-d.y)*6} stroke="#e2ba7c" strokeWidth=".8" strokeDasharray="1.5 1.5"/>
    <rect x={x+7} y={y-5} width="29" height="10" rx="1.5" fill="#101f18" stroke="#54705b" strokeWidth=".4"/>
    <text x={x+21.5} y={y+1.8} textAnchor="middle" fontSize="5" fill="#f2dbb6">≈ {p.yards.toFixed(1)} yd</text>
   </g>})}
   {samples.filter(s=>s.method.includes('manual')).map((s,i)=><circle key={'m'+i} cx={s.x*6} cy={(53.3333-s.y)*6} r="1.8" fill="none" stroke={color(s.role)} strokeWidth=".7"><title>{s.view}: manual field estimate</title></circle>)}
   {dots.map((s,i)=>{const x=s.x*6,y=(53.3333-s.y)*6;return <g key={i}>
    <circle cx={x} cy={y} r="4.3" fill="none" stroke={color(s.role)} strokeWidth=".5" opacity=".55"/>
    <circle cx={x} cy={y} r="2.6" fill={s.method.includes('manual')?'#1e3c2c':color(s.role)} stroke={color(s.role)} strokeWidth=".6"/>
    <text x={x-7} y={y+(s.role==='receiver'?10:-7)} textAnchor="end" fontSize="5" fill={color(s.role)}>{s.role==='receiver'?'REC':'DEF'}</text>
    <title>{s.view} · {s.method}</title>
   </g>})}
   {!dots.length&&<text x={(minX+maxX)*3} y="300" textAnchor="middle" fontSize="5" fill="#d4e3d8">{data.samples.length?'No observed positions at this time':'Add calibrated observations to generate the route'}</text>}
   </g></svg>
   <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#355343] px-4 py-3 text-xs">
    <span><span className="mr-4">○ Receiver</span><span className="text-[#e2ba7c]">○ Defender</span></span>
    <button className="rounded border border-[#54705b] px-3 py-1 hover:bg-[#294735]" onClick={()=>{video.current?.pause();if(playing)setPlaying(false);else{setTime(0);setPlaying(true)}}}>{playing?'Pause route':'Replay observed route'}</button>
   </div>
  </div>
  <label className="mt-3 flex items-center gap-3 text-xs">Play time<input aria-label="Combined play time" className="min-w-0 flex-1 accent-accent" type="range" min="0" max={end||1} step=".01" value={t} onChange={e=>{video.current?.pause();setPlaying(false);setTime(+e.target.value)}}/><span>{t.toFixed(2)}s</span></label>
  <p className="mt-3 text-sm">{conflict?'Views disagree; separation withheld.':pairs.length&&!data.quality_validated?'Separation requires independent calibration review.':pairs.length?pairs.map(p=>`${p.view}: ≈ ${p.yards.toFixed(1)} yd (${p.method})`).join(' · '):'No simultaneous observed pair at this time.'}</p>
  <details className="mt-3 text-xs leading-relaxed text-mute"><summary className="cursor-pointer">How to read this graphic · Experimental estimates</summary><p className="mt-2">Hollow points are manual field estimates, not model measurements. Lines connect only observations ≤0.15s apart within one view. Blank intervals remain gaps. Distances are selected-pair separation, not nearest-defender distance.</p></details>
  {data.conflicts.length>0&&<p className="mt-2 text-xs text-amber-500">{data.conflicts.length} overlapping observations disagree by more than 3 yd. Review alignment and calibration.</p>}
  {data.warnings.map(w=><p key={w} className="mt-2 text-xs text-mute">{w}</p>)}
 </div>
}

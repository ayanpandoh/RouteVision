import { useEffect, useState } from 'react'
import { sectionClass } from './Features'

type Demo={available:boolean;reference:{label:string;gameId:number;playId:number;nflId:number;points:[number,number,number,boolean][]};classification:{label:string}}
type Status={trained:boolean;model:null|{selected:string;counts:{test:number};test:Record<string,{accuracy:number;macro_f1:number}>}}
export function RouteLearning(){
 const [label,setLabel]=useState('POST'),[d,setD]=useState<Demo|null>(null),[status,setStatus]=useState<Status|null>(null),[error,setError]=useState(''),[fraction,setFraction]=useState(1)
 useEffect(()=>{fetch('/api/routes/status').then(r=>r.ok?r.json():null).then(setStatus).catch(()=>{})},[])
 useEffect(()=>{let live=true;setD(null);setError('');fetch('/api/routes/demo?label='+label).then(r=>{if(!r.ok)throw Error('Historical sample unavailable');return r.json()}).then(v=>{if(live){setD(v);setFraction(1)}}).catch(e=>{if(live)setError(e.message)});return()=>{live=false}},[label])
 const points=d?.reference?.points.filter(p=>p[3])??[],xs=points.map(p=>p[1]),ys=points.map(p=>p[2])
 const loX=Math.min(-3,...xs)-3,hiX=Math.max(25,...xs)+3,loY=Math.min(-10,...ys)-3,hiY=Math.max(10,...ys)+3
 const width=680,height=350,pad=35
 const scale=Math.min((width-2*pad)/(hiY-loY),(height-2*pad)/(hiX-loX)),ox=(width-(hiY-loY)*scale)/2
 const x=(v:number)=>ox+(v-loY)*scale,y=(v:number)=>height-pad-(v-loX)*scale
 const upto=Math.max(1,Math.ceil(points.length*fraction)),last=points[upto-1],score=status?.model?.test[status.model.selected]
 return <section className={sectionClass} aria-label="NFL trajectory learning"><div className="grid gap-8 lg:grid-cols-[1fr_1.35fr] lg:gap-16">
  <div><h2 className="display text-[clamp(2rem,4vw,3.8rem)]">Learn the route.<br/>Measure the uncertainty.</h2>
   <p className="mt-6 max-w-[45ch] leading-relaxed text-mute">Historical NFL tracking supplies actual movement and source route labels. Templates, dynamic time warping, Random Forests and a recurrent network compete on games excluded from training.</p>
   {score&&<p className="mt-5 border-y border-line py-4 text-sm leading-relaxed"><strong>{(score.accuracy*100).toFixed(1)}% accuracy</strong> · {score.macro_f1.toFixed(3)} macro F1<br/><span className="text-mute">{status?.model?.selected.toUpperCase()} · {status?.model?.counts.test} held-out routes · Week 1, 2018</span></p>}
   <p className="mt-5 text-sm leading-relaxed text-mute">This historical sample is a separate play from the featured film. Camera-derived recognition requires checked calibration; its accuracy is still unmeasured. Early partial routes and coordinate noise remain difficult.</p>
   <a href="#/workspace/research" className="mt-6 inline-block border-b border-line2 pb-1 text-sm">Explore the route library and research →</a>
  </div>
  <div className="min-w-0"><div className="mb-4 flex items-center justify-between gap-3 text-sm"><span>Historical tracking sample</span><select aria-label="Historical demo route" value={label} onChange={e=>setLabel(e.target.value)} className="rounded-sm border border-line2 bg-bg px-3 py-2">{['POST','CORNER','SLANT','OUT','GO','CROSS','HITCH'].map(s=><option key={s}>{s}</option>)}</select></div>
   {d?.available?<><div className="overflow-hidden rounded border border-line bg-[#1e3c2c]"><svg viewBox={'0 0 '+width+' '+height} className="w-full" role="img" aria-label={'Actual '+d.reference.label+' historical receiver trajectory'}>
    {Array.from({length:12},(_,i)=>i*5-10).filter(v=>v>=loX&&v<=hiX).map(v=><g key={v}><line x1="0" x2={width} y1={y(v)} y2={y(v)} stroke="#b2c7b7" opacity=".2"/><text x="10" y={y(v)-5} fill="#b2c7b7" fontSize="10">{v} yd</text></g>)}
    <polyline points={points.slice(0,upto).map(p=>x(p[2])+','+y(p[1])).join(' ')} fill="none" stroke="#c1e4c8" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/>
    {points[0]&&<circle cx={x(points[0][2])} cy={y(points[0][1])} r="5" fill="#1e3c2c" stroke="#c1e4c8"/>}
    {last&&<g><circle cx={x(last[2])} cy={y(last[1])} r="5" fill="#c1e4c8"/><text x={x(last[2])+12} y={y(last[1])+4} fontSize="12" fill="#eef4ef">Receiver</text></g>}
   </svg></div><label className="mt-3 flex items-center gap-4 text-xs">Observed window<input className="min-w-0 flex-1 accent-accent" type="range" aria-label="Historical route progress" min=".05" max="1" step=".01" value={fraction} onChange={e=>setFraction(+e.target.value)}/><span className="num">{last?.[0].toFixed(1)} s</span></label>
   <div className="mt-4 flex flex-wrap justify-between gap-3 border-y border-line py-3 text-sm"><span>Source label <strong>{d.reference.label}</strong></span><span>Full-window prediction <strong>{d.classification.label}</strong></span></div>
   <p className="mt-3 text-xs leading-relaxed text-dim">Game {d.reference.gameId} · Play {d.reference.playId} · NFL ID {d.reference.nflId}. Scrubbing reveals stored positions; the prediction uses the full window. Yards and elapsed time retain their physical scale.</p></>:<div className="flex min-h-64 items-center justify-center border-y border-line text-sm text-mute" role="status">{error||'Loading actual historical trajectory…'}</div>}
  </div>
 </div></section>
}

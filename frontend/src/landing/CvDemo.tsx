import { useEffect, useRef, useState, type RefObject } from 'react'
import { useMotionValueEvent, useReducedMotion, useScroll } from 'motion/react'
import { useDemo, type Demo } from './data'
import { RouteDemo } from './RouteDemo'
import { camApply, camInv, loadReplay, type Replay } from './ReplayPlayer'

const STAGES = [
  ['Raw footage','The route-following replay of Beckham’s 2014 touchdown against Dallas: a moving camera that tracks the receiver down the sideline. Local excerpt, unlabelled.'],
  ['Player detection','Stored predictions from the football-fine-tuned YOLO11s model at 0.25 confidence or higher. Boxes are detections, not verified identities; coaches and sideline staff may also be boxed, and the blur and motion cost recall.'],
  ['Multi-object tracking','Automatic tracking breaks on this blurred replay, so the target receiver is followed with hand-placed keyframes and the green trail is compensated for camera motion (optical flow). Grey boxes are the detector’s own output. This is manual-assisted tracking, not a tracker result.'],
  ['Spatial transformation','Field stages use a second clip, a fixed all-22 style camera, because the replay’s moving camera cannot be calibrated. Eight hand-placed yard-line and hash landmarks give a homography, and every player is projected onto a flat field. Approximate, unvalidated.'],
  ['Route intelligence','The target receiver’s smoothed path is extracted in field coordinates, compared with 1,400+ historical routes of the model’s top-ranked type, and measured for depth, width, speed and break angle. Rankings only; confidence is not validated on video.'],
]
function Footage({stage,paused}:{d:Demo;stage:number;paused:boolean}) {
  const video=useRef<HTMLVideoElement>(null),canvas=useRef<HTMLCanvasElement>(null),[r,setR]=useState<Replay|null>(null)
  useEffect(()=>{loadReplay().then(setR).catch(()=>setR(null))},[])
  useEffect(()=>{const v=video.current;if(!v)return;if(paused)v.pause();else void v.play().catch(()=>{});const io=new IntersectionObserver(([e])=>{if(e.isIntersecting&&!paused)void v.play().catch(()=>{});else v.pause()},{threshold:.1});io.observe(v);return()=>io.disconnect()},[paused])
  useEffect(()=>{const c=canvas.current,v=video.current;if(!c||!v||!r)return;const ctx=c.getContext('2d');if(!ctx)return;let raf=0,last=-1,ls=-1
    const tick=()=>{raf=requestAnimationFrame(tick);const f=Math.min(r.n-1,Math.max(0,Math.floor(v.currentTime*r.fps)));if(f===last&&ls===stage)return;last=f;ls=stage;ctx.clearRect(0,0,r.width,r.height);if(stage===0)return
      ctx.lineWidth=1.5;ctx.strokeStyle='#a6e6b7'
      for(const b of r.dets[f]??[])ctx.strokeRect(b[0],b[1],b[2]-b[0],b[3]-b[1])
      if(stage<2)return
      const t=r.target[f];if(!t)return
      const back=camInv(r.cam[f]);ctx.strokeStyle='#68cb84';ctx.lineWidth=2.5;ctx.beginPath();let st=false
      for(let k=r.first;k<=Math.min(f,r.last);k++){const tk=r.target[k];if(!tk)continue;const w=camApply(r.cam[k],(tk[0]+tk[2])/2,tk[3]),p=camApply(back,w[0],w[1]);if(!st){ctx.moveTo(p[0],p[1]);st=true}else ctx.lineTo(p[0],p[1])}
      ctx.stroke();ctx.lineWidth=2.2;ctx.strokeRect(t[0],t[1],t[2]-t[0],t[3]-t[1]);ctx.font='12px sans-serif';ctx.fillStyle='#12241a';ctx.fillRect(t[0],t[1]-18,50,17);ctx.fillStyle='white';ctx.fillText('TARGET',t[0]+4,t[1]-5)
    };tick();return()=>cancelAnimationFrame(raf)
  },[r,stage])
  return <div className="relative overflow-hidden rounded-sm bg-black" style={{aspectRatio:r?`${r.width} / ${r.height}`:'16 / 9'}}><video ref={video} src="/demo/replay/clip.mp4" muted loop playsInline preload="auto" aria-label="OBJ route-following replay" className="h-full w-full"/><canvas ref={canvas} width={r?.width??640} height={r?.height??360} aria-hidden className="pointer-events-none absolute inset-0 h-full w-full"/></div>
}
export function CvDemo({scroller}:{scroller:RefObject<HTMLDivElement|null>}) {
  const {demo,error}=useDemo(),section=useRef<HTMLElement>(null),reduced=useReducedMotion()
  const [stage,setStage]=useState(0),[paused,setPaused]=useState(false)
  const [compact,setCompact]=useState(() => window.innerWidth < 768)
  useEffect(() => { const mq=window.matchMedia('(max-width: 767px)'); const update=()=>setCompact(mq.matches); mq.addEventListener('change',update); return()=>mq.removeEventListener('change',update) }, [])
  const manual = reduced || compact
  const {scrollYProgress}=useScroll({target:section,container:scroller,offset:['start start','end end']})
  useMotionValueEvent(scrollYProgress,'change',p=>{if(!manual)setStage(Math.max(0,Math.min(4,Math.floor(p*5))))})
  const go=(i:number)=>{setStage(i);if(manual)return;const sc=scroller.current,s=section.current;if(sc&&s)sc.scrollTo({top:s.offsetTop+(s.offsetHeight-sc.clientHeight)*(i+.5)/5,behavior:'smooth'})}
  return <section id="how" className="scroll-mt-[98px] md:scroll-mt-14" ref={section} style={{height:manual?'auto':'460vh'}} aria-label="How RouteVision processes a play"><div className={`${manual?'py-12':'sticky top-[98px] md:top-14 min-h-[calc(100svh-98px)] md:min-h-[calc(100svh-3.5rem)]'} flex items-center border-y border-line`}><div className="mx-auto grid w-full max-w-[1440px] gap-4 px-[clamp(20px,4vw,56px)] py-4 md:gap-8 md:py-8 lg:grid-cols-[4fr_7fr] lg:gap-14"><div><h2 className="display text-[clamp(1.8rem,3.2vw,3rem)]">From pixels to a play.</h2><ol className="mt-4 md:mt-7">{STAGES.map(([title,text],i)=><li key={title} className="border-t border-line"><button onClick={()=>go(i)} aria-current={stage===i?'step':undefined} className="flex w-full gap-4 py-3 text-left"><span className="num text-xs text-dim pt-1">0{i+1}</span><span><span className={`text-sm font-medium ${stage===i?'text-fg':'text-dim'}`}>{title}</span>{stage===i&&<span className="mt-2 block text-sm leading-relaxed text-mute">{text}</span>}</span></button></li>)}</ol></div><div className="self-center min-w-0">{demo?stage<3?<Footage d={demo} stage={stage} paused={paused||!!reduced}/>:<RouteDemo embedded part={stage===3?'spatial':'route'}/>:<div className="aspect-video bg-line p-6">{error??'Loading current sample…'}</div>}<div className="mt-3 flex flex-wrap items-start justify-between gap-3"><p className="max-w-[65ch] text-xs leading-relaxed text-dim">{stage<3?<>NFL official upload of Odell Beckham Jr.’s one-handed touchdown vs. Dallas, November 23, 2014 (not Creative Commons). Stored detector output; hand-assisted target; no tracking-accuracy claim.</>:<>Experimental estimates from precomputed model output and a hand-placed calibration. Yard values are approximate, not measurements.</>}</p>{stage<3&&<button className="shrink-0 rounded-sm border border-line2 px-3 py-1 text-xs" onClick={()=>setPaused(!paused)} disabled={!!reduced}>{reduced?'Motion reduced':paused?'Play clip':'Pause clip'}</button>}</div></div></div></div></section>
}

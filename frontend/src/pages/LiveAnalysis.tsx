import { useCallback, useEffect, useRef, useState } from 'react'
import { Btn, Empty, Section, Tag } from '../components/ui'
import { ADVISORY, checkFile, deleteMyData, fetchResult, liveConfigured, listJobs, sha256Hex, signIn, signOut, submitVideo, supabase, videoDuration, type JobRow, type Result, type Step } from '../lib/live'

const STEP_TEXT: Record<Step, string> = { hashing: 'Fingerprinting the file…', uploading: 'Uploading…', queueing: 'Queueing…', queued: 'Queued' }
const ACCENT = 'rgb(104,203,132)'
const input = 'h-8 min-w-0 rounded-sm border border-line2 bg-bg px-2 text-xs outline-none focus-visible:border-accent'

function Overlay({ file, result }: { file: File; result: Result }) {
  const video = useRef<HTMLVideoElement>(null), canvas = useRef<HTMLCanvasElement>(null), [url] = useState(() => URL.createObjectURL(file))
  const [sel, setSel] = useState<number | null>(null)
  const byFrame = useRef(new Map<number, number[][]>())
  useEffect(() => { const m = new Map<number, number[][]>(); for (const r of result.tracks) { const a = m.get(r[0]); if (a) a.push(r); else m.set(r[0], [r]) } byFrame.current = m }, [result])
  useEffect(() => () => URL.revokeObjectURL(url), [url])
  useEffect(() => {
    const v = video.current, c = canvas.current; if (!v || !c) return
    const ctx = c.getContext('2d'); if (!ctx) return
    let raf = 0
    const tick = () => {
      raf = requestAnimationFrame(tick)
      const w = v.clientWidth, h = v.clientHeight; if (c.width !== w || c.height !== h) { c.width = w; c.height = h }
      const f = Math.round(v.currentTime * result.fps), sx = w / result.width, sy = h / result.height
      ctx.clearRect(0, 0, w, h); ctx.font = '11px monospace'
      for (const r of byFrame.current.get(f) ?? []) {
        const on = r[1] === sel; ctx.strokeStyle = on ? ACCENT : 'rgba(240,242,241,0.6)'; ctx.lineWidth = on ? 2.4 : 1
        ctx.strokeRect(r[2] * sx, r[3] * sy, (r[4] - r[2]) * sx, (r[5] - r[3]) * sy); ctx.fillStyle = on ? ACCENT : 'rgba(240,242,241,0.85)'; ctx.fillText(`#${r[1]}`, r[2] * sx + 2, r[3] * sy - 3)
      }
      if (sel != null) {
        ctx.strokeStyle = ACCENT; ctx.lineWidth = 2; ctx.beginPath(); let st = false
        for (let k = 0; k <= f; k++) { const r = byFrame.current.get(k)?.find((q) => q[1] === sel); if (!r) { st = false; continue } const x = ((r[2] + r[4]) / 2) * sx, y = r[5] * sy; if (!st) { ctx.moveTo(x, y); st = true } else ctx.lineTo(x, y) }
        ctx.stroke()
      }
    }
    raf = requestAnimationFrame(tick); return () => cancelAnimationFrame(raf)
  }, [result, sel])
  const pick = (e: React.MouseEvent) => {
    const v = video.current!, rect = v.getBoundingClientRect(), x = ((e.clientX - rect.left) / rect.width) * result.width, y = ((e.clientY - rect.top) / rect.height) * result.height
    const f = Math.round(v.currentTime * result.fps); const hit = (byFrame.current.get(f) ?? []).find((r) => x >= r[2] && x <= r[4] && y >= r[3] && y <= r[5]); setSel(hit ? hit[1] : null)
  }
  return <div>
    <div className="relative max-w-[900px] overflow-hidden rounded-md border border-line bg-black" style={{ aspectRatio: `${result.width} / ${result.height}` }}>
      <video ref={video} src={url} controls muted loop playsInline className="absolute inset-0 h-full w-full" />
      <canvas ref={canvas} className="absolute inset-0 h-full w-full cursor-crosshair" style={{ pointerEvents: 'none' }} />
      <div className="absolute inset-0" onClick={pick} style={{ bottom: 44 }} aria-label="Click a player to follow them" />
    </div>
    <p className="mb-0 mt-2 text-2xs text-dim">Boxes and IDs come from the stored analysis (pixel space). Click a player to draw their path. Field projection, speed and separation need a calibration, set up in Film Room. IDs are tracker assignments, not verified identities.</p>
  </div>
}

export default function LiveAnalysis({ go }: { go: (p: string) => void }) {
  const configured = liveConfigured()
  const [email, setEmail] = useState(''), [sent, setSent] = useState(false), [user, setUser] = useState<string | null>(null)
  const [file, setFile] = useState<File | null>(null), [err, setErr] = useState(''), [step, setStep] = useState<{ s: Step; pct?: number } | null>(null)
  const [jobs, setJobs] = useState<JobRow[]>([]), [view, setView] = useState<{ file: File; result: Result } | null>(null), [note, setNote] = useState('')
  const abort = useRef<AbortController | null>(null)
  const refresh = useCallback(() => { listJobs().then(setJobs).catch(() => undefined) }, [])
  useEffect(() => {
    if (!configured) return
    const sb = supabase(); sb.auth.getSession().then(({ data }) => setUser(data.session?.user.email ?? null))
    const { data: sub } = sb.auth.onAuthStateChange((_e, s) => setUser(s?.user.email ?? null)); return () => sub.subscription.unsubscribe()
  }, [configured])
  useEffect(() => {   // a refresh recovers the user's analyses; active jobs are polled every 4 s
    if (!user) return; refresh()
    const t = window.setInterval(() => { if (jobs.some((j) => j.status === 'queued' || j.status === 'processing')) refresh() }, 4000); return () => clearInterval(t)
  }, [user, refresh, jobs])

  if (!configured) return <div className="p-6"><Empty title="Live analysis is not connected in this deployment">This site is running in demo mode, which needs no account or GPU. The demo shows a complete analysis of a real play.<div className="mt-3"><Btn variant="primary" onClick={() => go('research')}>Open the demo play</Btn></div></Empty></div>

  const choose = async (f: File | undefined) => {
    setErr(''); setNote(''); setFile(null); if (!f) return
    const d = await videoDuration(f), bad = checkFile(f, d); if (bad) { setErr(bad); return } setFile(f)
  }
  const run = async () => {
    if (!file) return; setErr(''); abort.current = new AbortController()
    try {
      const r = await submitVideo(file, (s, pct) => setStep({ s, pct }), abort.current.signal)
      if (r.error) setNote(`${r.error} The interactive demo is always available.`); else setNote('Queued. You can close this tab; your analysis will be here when you return.')
      setFile(null); refresh()
    } catch (e) { setErr((e as Error).message) } finally { setStep(null) }
  }
  const open = async (j: JobRow, f: File | undefined) => {
    if (!f) return; setErr('')
    try {
      if (!j.video_key.includes(await sha256Hex(f))) { setErr('That is not the video you analysed. Choose the original file.'); return }
      setView({ file: f, result: await fetchResult(j.id) })
    } catch (e) { setErr((e as Error).message) }
  }
  return (
    <div className="h-full space-y-5 overflow-auto p-4">
      <Section title="Live analysis" meta={user ? user : 'Sign in required'}>
        <p className="mb-3 mt-0 max-w-[80ch] text-xs text-mute">Upload a short football clip (up to {ADVISORY.maxSeconds} s and {Math.round(ADVISORY.maxBytes / 1048576)} MB). Detection and tracking run on a GPU in the background; your video stays private and is deleted after 24 hours. Daily and monthly limits apply, and when they are reached the interactive demo is still available.</p>
        {!user ? <form onSubmit={async (e) => { e.preventDefault(); setErr(''); const { error } = await signIn(email); if (error) setErr('Could not send the sign-in link.'); else setSent(true) }} className="flex flex-wrap items-end gap-3">
          <label className="text-2xs text-dim">Email<input className={`${input} mt-1 block w-64`} type="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></label>
          <Btn type="submit" variant="primary">Email me a sign-in link</Btn>{sent && <span className="text-xs text-mute">Check your inbox.</span>}
        </form> : <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-3">
            <input type="file" accept="video/mp4,video/quicktime,video/webm,.mp4,.mov,.webm" onChange={(e) => choose(e.target.files?.[0])} className="text-xs" aria-label="Video file" />
            <Btn variant="primary" disabled={!file || !!step} onClick={run}>{step ? STEP_TEXT[step.s] + (step.pct != null ? ` ${Math.round(step.pct * 100)}%` : '') : 'Analyze video'}</Btn>
            {step && <Btn onClick={() => abort.current?.abort()}>Cancel</Btn>}
            <button className="ml-auto border-0 bg-transparent p-0 text-xs text-dim underline" onClick={() => signOut()}>Sign out</button>
          </div>
          {file && !step && <p className="m-0 text-2xs text-dim">{file.name} · {(file.size / 1048576).toFixed(1)} MB · these checks are advisory; the server validates the real file.</p>}
        </div>}
        {err && <p className="mb-0 mt-3 text-xs text-bad" role="alert">{err}</p>}{note && <p className="mb-0 mt-3 text-xs text-mute">{note}</p>}
      </Section>
      {user && <Section title="Your analyses" meta="Recovered from your account">
        {!jobs.length ? <p className="m-0 text-xs text-dim">No analyses yet.</p> : <ul className="m-0 list-none space-y-2 p-0">{jobs.map((j) => <li key={j.id} className="flex flex-wrap items-center gap-3 border-b border-line pb-2 text-xs">
          <span className="num text-dim">{new Date(j.created_at).toLocaleString()}</span>
          <Tag tone={j.status === 'done' ? 'ok' : j.status === 'failed' ? 'bad' : 'warn'}>{j.status}</Tag>{(j.status === 'processing' || j.status === 'queued') && <span className="num text-dim">{j.progress}%</span>}
          {j.error && <span className="text-bad">{j.error}</span>}
          {j.status === 'done' && <label className="ml-auto cursor-pointer text-accent underline">Open results<input type="file" accept="video/*" hidden onChange={(e) => open(j, e.target.files?.[0])} /></label>}
        </li>)}</ul>}
      </Section>}
      {view && <Section title="Analysis"><Overlay file={view.file} result={view.result} /></Section>}
      {user && <p className="m-0 text-2xs text-dim"><button className="border-0 bg-transparent p-0 underline" onClick={async () => { if (confirm('Delete all your uploads, results and analysis records?')) { try { const r = await deleteMyData(); setNote(`Deleted ${r.deleted_objects} files and your analysis records.`); setView(null); refresh() } catch (e) { setErr((e as Error).message) } } }}>Delete all my data</button></p>}
    </div>
  )
}

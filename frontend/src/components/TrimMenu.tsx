import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { clock } from '../lib/format'
import { useApp } from '../state/AppContext'
import { Btn } from './ui'

const input = 'h-7 min-w-0 rounded-sm border border-line2 bg-bg px-2 text-xs num outline-none focus-visible:border-accent'

/** Cut the current footage to the play. Start and end come from the playhead or the route window, then a new clip is created and opened. */
export function TrimMenu({ frame, fps, n }: { frame: number; fps: number; n: number }) {
  const app = useApp()
  const [open, setOpen] = useState(false)
  const [a, setA] = useState(0), [b, setB] = useState(n - 1)
  const [name, setName] = useState(''), [busy, setBusy] = useState(false), [err, setErr] = useState('')
  useEffect(() => { setA(0); setB(Math.max(1, n - 1)); setErr('') }, [app.clip?.name, n])
  const secs = (f: number) => f / fps
  const length = Math.max(0, secs(b) - secs(a))
  const ok = b > a && length <= 120 && !!app.clip
  const go = async () => {
    if (!app.clip || !ok) return
    setBusy(true); setErr('')
    try {
      const c = await api.trim(app.clip.name, secs(a), secs(b), name.trim() || undefined)
      app.reloadClips(); app.setClip(c.name); setOpen(false); setName('')
    } catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
  }
  return <div className="relative">
    <Btn variant="ghost" onClick={() => setOpen((v) => !v)} aria-expanded={open} title="Cut the footage down to the play">Trim</Btn>
    {open && <div role="dialog" aria-label="Trim footage" className="absolute bottom-full right-0 z-30 mb-1 w-[340px] rounded-md border border-line2 bg-panel p-3 shadow-none">
      <p className="m-0 text-xs text-mute">Cut {app.clip?.name} to the play. A new clip is created and opened; the original is kept.</p>
      <div className="mt-3 grid grid-cols-[auto_1fr_auto] items-center gap-x-2 gap-y-2 text-2xs text-dim">
        <span>Start frame</span><input className={input} type="number" min={0} max={b - 1} value={a} onChange={(e) => setA(Number(e.target.value))} aria-label="Start frame" /><Btn onClick={() => setA(Math.min(frame, b - 1))}>Use playhead</Btn>
        <span>End frame</span><input className={input} type="number" min={a + 1} max={n - 1} value={b} onChange={(e) => setB(Number(e.target.value))} aria-label="End frame" /><Btn onClick={() => setB(Math.max(frame, a + 1))}>Use playhead</Btn>
      </div>
      <div className="mt-2 flex items-center gap-2"><Btn onClick={() => { setA(app.win[0]); setB(app.win[1]) }}>Use route window</Btn><span className="num text-2xs text-dim">{clock(secs(a))} → {clock(secs(b))} · {length.toFixed(1)} s</span></div>
      <label className="mt-3 block text-2xs text-dim">New clip name (optional)<input className={`${input} mt-1 block w-full`} value={name} placeholder={`${app.clip?.name.replace(/\.[^.]+$/, '')}_trim`} onChange={(e) => setName(e.target.value)} /></label>
      {err && <p className="mb-0 mt-2 text-2xs text-bad">{err}</p>}
      <div className="mt-3 flex justify-end gap-2"><Btn onClick={() => setOpen(false)}>Cancel</Btn><Btn variant="primary" disabled={!ok || busy} onClick={go}>{busy ? 'Trimming…' : 'Create clip'}</Btn></div>
    </div>}
  </div>
}

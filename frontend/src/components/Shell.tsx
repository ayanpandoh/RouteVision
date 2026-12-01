import { useRef, useState } from 'react'
import { api } from '../lib/api'
import { clock, cn } from '../lib/format'
import { useApp } from '../state/AppContext'
import { Btn, Icon, Select, Tag } from './ui'

export const NAV = [
  { id: 'film', label: 'Film Room' },
  { id: 'builder', label: 'Route Builder' },
  { id: 'research', label: 'Route Lab' },
  { id: 'live', label: 'Live analysis' },
  { id: 'players', label: 'Player Analysis' },
  { id: 'evaluation', label: 'Model Evaluation' },
  { id: 'settings', label: 'Settings' },
] as const

export function Sidebar({ route, go, home }: { route: string; go: (r: string) => void; home: () => void }) {
  const { device } = useApp()
  return (
    <nav className="flex w-[176px] shrink-0 flex-col border-r border-line bg-side">
      <div className="flex h-11 items-center border-b border-line px-3">
        <button onClick={home} aria-label="RouteVision welcome page" title="Welcome page" className="flex items-center border-0 bg-transparent p-0">
          <img src="/brand/logo-on-dark.png" alt="RouteVision" height={18} style={{ height: 18, width: 'auto' }} />
        </button>
      </div>
      <ul className="m-0 flex list-none flex-col gap-px p-2">
        {NAV.map((n) => (
          <li key={n.id}>
            <button onClick={() => go(n.id)} aria-current={route === n.id ? 'page' : undefined}
              className={cn('flex h-7 w-full items-center rounded-sm px-2 text-left text-xs transition-colors', route === n.id ? 'bg-raised text-fg' : 'text-mute hover:bg-raised/60 hover:text-fg')}>
              {n.label}
            </button>
          </li>
        ))}
      </ul>
      <div className="mt-auto border-t border-line px-3 py-2 text-2xs text-dim">{device ? `Compute: ${device}` : 'Connecting'}</div>
    </nav>
  )
}

export function Toolbar() {
  const a = useApp()
  const fileRef = useRef<HTMLInputElement>(null)
  const [upErr, setUpErr] = useState<string | null>(null)
  const [menu, setMenu] = useState(false)
  const busy = a.job?.state === 'queued' || a.job?.state === 'running'
  const upload = async (f: File | undefined) => {
    if (!f) return
    setUpErr(null)
    try { const c = await api.upload(f); a.reloadClips(); a.setClip(c.name) } catch (e) { setUpErr((e as Error).message) }
  }
  const [f0, f1] = a.win
  const rx = a.selected
  return (
    <header className="flex h-11 shrink-0 items-center gap-3 border-b border-line bg-bg px-3">
      <div className="flex min-w-0 items-center gap-2">
        <Select aria-label="Footage" value={a.clip?.name ?? ''} onChange={(e) => a.setClip(e.target.value)} className="w-[210px] font-medium" disabled={!a.clips.length}>
          {!a.clips.length && <option>No footage</option>}
          {a.clips.map((c) => <option key={c.name} value={c.name}>{c.name}</option>)}
        </Select>
        {a.clip && <span className="num hidden text-2xs text-dim min-[1700px]:inline">{a.clip.width}×{a.clip.height} · {clock(a.clip.duration_s)} · {a.clip.fps.toFixed(0)} fps</span>}
        <input ref={fileRef} type="file" accept=".mp4,.mov,.webm,video/*" hidden onChange={(e) => upload(e.target.files?.[0])} />
        <Btn onClick={() => fileRef.current?.click()}>Upload</Btn>
        {a.demoAvailable && <Btn onClick={a.loadDemo} title="Open the stored demo play with its receiver and route window">Demo play</Btn>}
        {upErr && <span className="text-2xs text-bad">{upErr}</span>}
      </div>
      <div className="mx-1 h-5 w-px bg-line" />
      <div className="flex items-center gap-2">
        <Select aria-label="Detector" value={a.detector} onChange={(e) => a.setDetector(e.target.value)} className="w-[158px]">
          {a.models?.detectors.map((d) => <option key={d.id} value={d.id}>{d.label}</option>)}
        </Select>
        <Select aria-label="Tracker" value={a.preset} onChange={(e) => a.setPreset(e.target.value)} className="w-[138px]">
          {a.models?.trackers.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}
        </Select>
        <label className={cn('flex items-center gap-1.5 text-xs', a.roi ? 'text-mute' : 'text-dim')} title={a.roi ? 'Drop detections outside the saved region' : 'No region saved for this clip'}>
          <input type="checkbox" checked={a.useRoi && !!a.roi} disabled={!a.roi} onChange={(e) => a.setUseRoi(e.target.checked)} className="size-3 accent-[var(--color-accent)]" />
          Region
        </label>
        <Btn variant="primary" onClick={a.run} disabled={!a.clip || busy}>{busy ? 'Processing' : 'Run'}</Btn>
      </div>
      <div className="mx-1 h-5 w-px bg-line" />
      <div className="flex min-w-0 flex-1 items-center justify-end gap-2 text-xs">
        {a.job && a.job.state !== 'done' ? (
          <Tag tone={a.job.state === 'error' ? 'bad' : 'warn'}>{a.job.state === 'error' ? a.job.message : 'Detecting and tracking'}</Tag>
        ) : a.runError ? <Tag tone="bad">{a.runError}</Tag>
        : a.analysis ? <Tag tone="measured">Tracked</Tag> : <Tag>Not tracked</Tag>}
        {a.analyses.length > 0 && (
          <Select aria-label="Analysis" value={a.analysisId ?? ''} onChange={(e) => a.setAnalysisId(e.target.value)} className="w-[226px]">
            {a.analyses.map((x) => <option key={x.id} value={x.id}>{x.tracker}{x.roi ? ' + region' : ''} · {x.tracks} tracks</option>)}
          </Select>
        )}
      </div>
      <div className="relative">
        <Btn onClick={() => setMenu((m) => !m)} disabled={!a.analysisId} aria-expanded={menu}>Export <span className="ml-1 inline-block align-middle">{Icon.chevron}</span></Btn>
        {menu && a.analysisId && (
          <div className="absolute right-0 top-8 z-20 w-56 rounded-md border border-line2 bg-panel py-1 text-xs" onMouseLeave={() => setMenu(false)}>
            <MenuLink href={api.exportFieldUrl(a.analysisId)} disabled={!a.frames?.calibrated}>Field coordinates (CSV)</MenuLink>
            <MenuLink href={api.exportMetricsUrl(a.analysisId, rx, f0, f1)} disabled={!rx.length || !a.frames?.calibrated}>Selected player metrics (CSV)</MenuLink>
            <MenuLink href={api.exportVideoUrl(a.analysisId, f0, f1, rx)}>Annotated clip, play window (MP4)</MenuLink>
          </div>
        )}
      </div>
    </header>
  )
}

function MenuLink({ href, disabled, children }: { href: string; disabled?: boolean; children: string }) {
  return disabled
    ? <span className="block cursor-default px-3 py-1.5 text-dim" title="Needs a calibrated field and a selected player">{children}</span>
    : <a href={href} className="block px-3 py-1.5 text-mute no-underline hover:bg-raised hover:text-fg" download>{children}</a>
}

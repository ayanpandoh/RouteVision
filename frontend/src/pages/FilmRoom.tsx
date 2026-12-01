import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../lib/api'
import { clock, cn, fmt, signed, TEAM_NAME, teamVar } from '../lib/format'
import { useFetch } from '../lib/hooks'
import { useApp } from '../state/AppContext'
import { LineChart, useSize } from '../components/charts'
import { FieldView, fieldRange, trackPath, type Dot, type Trail } from '../components/FieldView'
import { SettingsPanel } from '../components/SettingsPanel'
import { Timeline } from '../components/Timeline'
import { TrimMenu } from '../components/TrimMenu'
import { Btn, Empty, Icon, Label, Section, Segmented, Select, Tag } from '../components/ui'
import { VideoStage, type StageMode, type VideoHandle } from '../components/VideoStage'

const CHROME = 28 + 32 + 58 + 8 * 4   // header, transport, timeline, gaps
const MIN_CHARTS = 132

export default function FilmRoom() {
  const a = useApp()
  const handle = useRef<VideoHandle>(null)
  const [frame, setFrame] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [mode, setModeState] = useState<StageMode>('review')
  const [panel, setPanel] = useState(false)
  const [rate, setRate] = useState(1)
  const [showBoxes, setBoxes] = useState(true)
  const [showIds, setIds] = useState(false)
  const [pending, setPending] = useState<{ frame: number; x: number; y: number } | null>(null)
  const [roiDraft, setRoiDraft] = useState<[number, number][]>([])
  const [fullField, setFullField] = useState(false)

  const clip = a.clip
  const [colRef, col] = useSize<HTMLDivElement>()
  const fps = clip?.fps ?? 30
  const n = clip?.frames ?? 0
  const [f0, f1] = a.win
  const ratio = clip ? clip.width / clip.height : 16 / 9
  const stageH = Math.max(160, Math.min(col.w / ratio, col.h - CHROME - MIN_CHARTS))
  const stage = col.w ? { w: Math.round(stageH * ratio), h: Math.round(stageH) } : { w: 0, h: 240 }
  const chartsH = Math.min(196, Math.max(MIN_CHARTS, col.h - CHROME - stage.h))
  const setMode = (m: StageMode) => { handle.current?.pause(); setModeState(m); if (m !== 'calibrate') setPending(null); if (m === 'region') setRoiDraft((a.roi?.include as [number, number][] | undefined) ?? []); if (m !== 'review') setPanel(true) }

  // ---- keep playback inside the play window
  const onFrame = useCallback((f: number) => { setFrame(f) }, [])
  useEffect(() => { if (playing && frame > f1) handle.current?.seek(f0, true) }, [frame, playing, f0, f1])

  // ---- keyboard: space, arrows (shift = 1 s), [ ] window edges
  useEffect(() => {
    const on = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement
      if (['INPUT', 'SELECT', 'TEXTAREA'].includes(t.tagName)) return
      if (e.code === 'Space') { e.preventDefault(); handle.current?.toggle() }
      else if (e.key === 'ArrowRight') handle.current?.step(e.shiftKey ? Math.round(fps) : 1)
      else if (e.key === 'ArrowLeft') handle.current?.step(-(e.shiftKey ? Math.round(fps) : 1))
      else if (e.key === '[') a.setWin([Math.min(frame, f1 - 5), f1])
      else if (e.key === ']') a.setWin([f0, Math.max(frame, f0 + 5)])
    }
    window.addEventListener('keydown', on); return () => window.removeEventListener('keydown', on)
  }, [fps, frame, f0, f1])

  // ---- data for the current frame
  const rows = a.frames?.frames[String(frame)] ?? []
  const calibrated = !!a.frames?.calibrated
  const dots: Dot[] = useMemo(() => rows.filter((r) => r[6] !== null && (r[6] as number) > -2 && (r[6] as number) < 122 && (r[7] as number) > -2 && (r[7] as number) < 55.3 && r[5] >= 0).map((r) => ({ id: r[0], x: r[6] as number, y: r[7] as number, team: r[5] })), [rows])
  const counts = useMemo(() => Array.from({ length: n }, (_, i) => a.frames?.frames[String(i)]?.length ?? 0), [a.frames, n])
  const xr = useMemo<[number, number]>(() => (fullField ? [0, 120] : fieldRange(a.frames?.frames, f0, f1, undefined)), [a.frames, f0, f1, fullField])
  const trails: Trail[] = useMemo(() => (a.frames && calibrated ? a.selected.map((id) => ({ id, pts: trackPath(a.frames!.frames, id, f0, Math.min(frame, f1)) })) : []), [a.frames, calibrated, a.selected, f0, frame, f1])
  const lead = a.selected[0]
  const recvF = useFetch(a.analysisId && calibrated && lead !== undefined ? () => api.receiver(a.analysisId!, lead, f0, f1) : null, `${a.analysisId}:${lead}:${f0}:${f1}:${a.rev}`)
  const keyframes = a.calibration?.saved.mode === 'keyframes' ? [...new Set(a.calibration.saved.points.map((p) => p.frame))] : []

  if (!clip) return <div className="p-6"><Empty title="No footage">Upload an MP4, MOV or WebM clip from the toolbar to begin.</Empty></div>

  const saveRegion = async () => { await api.saveRoi(clip.name, roiDraft.length >= 3 ? roiDraft : null); a.reloadRoi(); if (roiDraft.length >= 3) a.setUseRoi(true); setModeState('review') }
  const pick = a.tracks?.filter((t) => a.selected.includes(t.id)) ?? []

  return (
    <div className="flex h-full min-h-0">
      <div className="flex min-w-0 flex-1 gap-3 p-3">
        {/* ---------- video column ---------- */}
        <div ref={colRef} className="flex min-w-0 flex-1 flex-col gap-2">
          <div className="flex h-7 shrink-0 items-center justify-between gap-2">
            <Segmented value={mode} onChange={setMode} options={[{ id: 'review', label: 'Review' }, { id: 'calibrate', label: 'Calibrate' }, { id: 'region', label: 'Region' }]} />
            <div className="flex items-center gap-3 text-xs text-mute">
              {mode === 'region' && <div className="flex items-center gap-1.5"><span className="num text-2xs text-dim">{roiDraft.length} vertices</span>
                <Btn onClick={() => setRoiDraft((d) => d.slice(0, -1))} disabled={!roiDraft.length}>Undo</Btn><Btn onClick={() => setRoiDraft([])} disabled={!roiDraft.length}>Clear</Btn><Btn variant="primary" onClick={saveRegion}>{roiDraft.length < 3 && a.roi ? 'Delete region' : 'Save region'}</Btn></div>}
              {mode === 'calibrate' && <span className="text-2xs text-dim">Click a landmark on the frame, then set its lines in the panel</span>}
              {mode === 'review' && (<>
                <label className="flex items-center gap-1.5"><input type="checkbox" checked={showBoxes} onChange={(e) => setBoxes(e.target.checked)} className="size-3 accent-[var(--color-accent)]" />Boxes</label>
                <label className="flex items-center gap-1.5"><input type="checkbox" checked={showIds} onChange={(e) => setIds(e.target.checked)} className="size-3 accent-[var(--color-accent)]" />IDs</label></>)}
              <Btn variant="ghost" onClick={() => setPanel((p) => !p)} active={panel} aria-pressed={panel} title="Detection, tracking and calibration settings"><span className="mr-1 inline-block align-middle">{Icon.panel}</span>Settings</Btn>
            </div>
          </div>

          <div className="relative shrink-0" style={{ height: stage.h }}>
           <div className="absolute left-1/2 top-0 -translate-x-1/2 overflow-hidden rounded-md border border-line" style={{ width: stage.w, height: stage.h }}>
            <VideoStage clip={clip.name} frames={a.frames} fps={fps} width={clip.width} height={clip.height} selected={a.selected} onSelect={a.toggleSelect} onFrame={onFrame} onPlaying={setPlaying}
              mode={mode} showBoxes={showBoxes} showIds={showIds} landmarks={a.calibration?.saved.points} pending={pending} onPick={(f, x, y) => setPending({ frame: f, x, y })}
              roi={roiDraft} onRoiPoint={(x, y) => setRoiDraft((d) => [...d, [x, y]])} handle={handle} />
            {!a.analysis && <div className="pointer-events-none absolute left-3 top-3 rounded-sm border border-line2 bg-bg/85 px-2 py-1 text-xs text-mute">Not tracked yet. Press Run in the toolbar.</div>}
           </div>
          </div>

          <div className="flex h-8 items-center gap-1">
            <Btn variant="ghost" onClick={() => handle.current?.step(-1)} aria-label="Previous frame" title="Previous frame (←)">{Icon.stepBack}</Btn>
            <Btn onClick={() => handle.current?.toggle()} aria-label={playing ? 'Pause' : 'Play'} title="Play / pause (Space)" className="w-9">{playing ? Icon.pause : Icon.play}</Btn>
            <Btn variant="ghost" onClick={() => handle.current?.step(1)} aria-label="Next frame" title="Next frame (→)">{Icon.stepFwd}</Btn>
            <Btn variant="ghost" onClick={() => handle.current?.step(-Math.round(fps))} title="Back 1 s (Shift+←)">−1s</Btn>
            <Btn variant="ghost" onClick={() => handle.current?.step(Math.round(fps))} title="Forward 1 s (Shift+→)">+1s</Btn>
            <span className="num ml-2 text-xs">{clock(frame / fps)}<span className="text-dim"> / {clock(n / fps)}</span></span>
            <span className="num ml-2 text-2xs text-dim">frame {frame}</span>
            <div className="ml-auto flex items-center gap-2">
              <span className="num text-2xs text-dim">Window {f0}–{f1} · {clock((f1 - f0) / fps)}</span>
              <TrimMenu frame={frame} fps={fps} n={n} />
              <Select aria-label="Playback speed" value={rate} onChange={(e) => { const r = Number(e.target.value); setRate(r); handle.current?.setRate(r) }}>{[0.25, 0.5, 1, 2].map((r) => <option key={r} value={r}>{r}×</option>)}</Select>
            </div>
          </div>
          <Timeline n={n} fps={fps} frame={frame} win={a.win} onSeek={(f) => handle.current?.seek(f)} onWin={a.setWin} counts={counts} marks={keyframes} />
          <div className="grid min-h-0 flex-1 grid-cols-2 gap-4 border-t border-line pt-2" style={{ minHeight: MIN_CHARTS }}>
            {calibrated && lead !== undefined ? (<>
              <div><div className="mb-0.5 flex items-baseline justify-between"><Label>Separation from nearest opponent, #{lead}</Label><Tag tone="bad">Experimental</Tag></div>
                <LineChart x={(recvF.data?.separation ?? []).map((s) => s[0] / fps)} y={(recvF.data?.separation ?? []).map((s) => s[1])} playhead={frame / fps} height={chartsH - 28} yLabel="yd" xLabel="s" fill /></div>
              <div><div className="mb-0.5 flex items-baseline justify-between"><Label>Speed, #{lead}</Label><span className="num text-2xs text-dim">{recvF.data ? `max ${fmt(recvF.data.metrics.max_speed_yps)} yd/s` : ''}</span></div>
                <LineChart x={(recvF.data?.speed ?? []).map((s) => s[0] / fps)} y={(recvF.data?.speed ?? []).map((s) => s[1])} playhead={frame / fps} height={chartsH - 28} yLabel="yd/s" xLabel="s" color="var(--color-measured)" refLine={{ y: 12, label: '12 yd/s' }} /></div>
            </>) : (<>
              <div><div className="mb-0.5"><Label>Separation from nearest opponent</Label></div>
                <LineChart x={[]} y={[]} height={chartsH - 28} xDomain={[0, (f1 - f0) / fps]} emptyText={calibrated ? 'Select a player' : 'Calibrate the field first'} /></div>
              <div><div className="mb-0.5"><Label>Speed</Label></div>
                <LineChart x={[]} y={[]} height={chartsH - 28} xDomain={[0, (f1 - f0) / fps]} emptyText={calibrated ? 'Select a player' : 'Calibrate the field first'} /></div>
            </>)}
          </div>
        </div>

        {/* ---------- field + selection column ---------- */}
        <div className="flex w-[30%] min-w-[330px] max-w-[480px] flex-col gap-3">
          <Section title="Field" meta={<>{calibrated ? <Tag tone="bad">Estimated positions</Tag> : <Tag>Not calibrated</Tag>}
            {calibrated && <button className="text-2xs text-mute underline-offset-2 hover:text-fg hover:underline" onClick={() => setFullField((v) => !v)}>{fullField ? 'Zoom to players' : 'Full field'}</button>}</>}>
            <div className="aspect-[1.9] w-full overflow-hidden rounded-md border border-line bg-panel">
              {calibrated ? <FieldView dots={dots} selected={a.selected} onSelect={a.toggleSelect} trails={trails} xRange={xr} />
                : <div className="flex size-full flex-col items-start justify-center gap-2 p-4 text-xs text-mute"><b className="text-sm font-medium text-fg">Field needs calibration</b>
                  <span className="max-w-[40ch]">Mark at least four known yard-line landmarks to place players on the field.</span>
                  <Btn onClick={() => setMode('calibrate')} disabled={!a.analysisId}>Calibrate field</Btn></div>}
            </div>
            <div className="mt-1.5 flex items-center gap-3 text-2xs text-dim"><span className="flex items-center gap-1.5"><i className="inline-block size-2 rounded-full" style={{ background: teamVar(0) }} />Team A</span><span className="flex items-center gap-1.5"><i className="inline-block size-2 rounded-full" style={{ background: teamVar(1) }} />Team B</span><span className="ml-auto num">{dots.length} on field</span></div>
          </Section>

          <Section title="Selection" meta={a.selected.length > 0 && <button className="text-2xs text-mute hover:text-fg" onClick={() => a.setSelected([])}>Clear</button>}>
            {a.selected.length === 0 ? <p className="m-0 text-xs text-dim">Click a player in the video or on the field. Shift-click to add more.</p> : (
              <div className="flex flex-col gap-3">
                {pick.slice(0, 4).map((t) => (
                  <div key={t.id} className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5 text-xs">
                    <span className="flex items-center gap-1.5 font-medium"><i className="inline-block size-2 rounded-full" style={{ background: teamVar(t.team) }} /><span className="num">#{t.id}</span></span>
                    <span className="text-dim">{t.role ? `${TEAM_NAME[t.team]} · ${t.role}` : 'ignored'}</span>
                    <span className="num text-mute">depth {signed(t.depth_yd)} yd</span><span className="num text-mute">max {fmt(t.max_speed_yps)} yd/s</span><span className="num text-mute">sep {fmt(t.min_sep_yd)} yd</span>
                  </div>
                ))}
                {calibrated && <p className="m-0 text-2xs text-dim"><Tag tone="bad">Experimental</Tag> <span className="ml-1">Estimates over the play window.</span></p>}
              </div>)}
          </Section>

          <div className="flex min-h-0 flex-1 flex-col">
            <Section title="In frame" meta={<span className="num">{rows.length} tracked</span>}>
              <ul className="num m-0 max-h-full list-none overflow-y-auto p-0 text-xs" style={{ maxHeight: 'calc(100vh - 640px)', minHeight: 72 }}>
                {[...rows].sort((x, y) => (y[3] - y[1]) * (y[4] - y[2]) - (x[3] - x[1]) * (x[4] - x[2])).map((r) => {
                  const info = a.tracks?.find((q) => q.id === r[0]); const on = a.selected.includes(r[0])
                  return (
                    <li key={r[0]}><button onClick={(e) => a.toggleSelect(r[0], e.shiftKey || e.metaKey)} className={cn('flex h-6 w-full items-center gap-2 rounded-sm px-1.5 text-left', on ? 'bg-accent-soft' : 'hover:bg-panel')}>
                      <i className="inline-block size-2 shrink-0 rounded-full" style={{ background: teamVar(r[5]) }} /><span className="w-10 font-medium">#{r[0]}</span>
                      <span className="w-20 text-mute">{r[5] < 0 ? 'ignored' : `${TEAM_NAME[r[5]]} ${info?.role ?? ''}`}</span>
                      <span className="ml-auto text-dim">{r[6] !== null ? `${(r[6] as number).toFixed(0)}, ${(r[7] as number).toFixed(0)} yd` : `${Math.round(r[3] - r[1])}×${Math.round(r[4] - r[2])} px`}</span></button></li>)
                })}
              </ul>
            </Section>
          </div>
        </div>
      </div>
      {panel && <SettingsPanel mode={mode} setMode={setMode} pending={pending} clearPending={() => setPending(null)} frame={frame} />}
    </div>
  )
}
export { cn }

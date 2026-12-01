import { useState } from 'react'
import { api, type Landmark } from '../lib/api'
import { fmt } from '../lib/format'
import { useApp } from '../state/AppContext'
import { FieldView } from './FieldView'
import { Btn, Kv, Label, Section, Segmented, Select, Tag } from './ui'
import type { StageMode } from './VideoStage'

const LAT = [['near_sideline', 0], ['near_hash', 23.58], ['far_hash', 29.75], ['far_sideline', 53.33]] as const
const YARDS = Array.from({ length: 21 }, (_, i) => 10 + i * 5)

export function SettingsPanel({ mode, setMode, pending, clearPending, frame }: { mode: StageMode; setMode: (m: StageMode) => void; pending: { frame: number; x: number; y: number } | null; clearPending: () => void; frame: number }) {
  const a = useApp()
  const [yl, setYl] = useState(60)
  const [lat, setLat] = useState<(typeof LAT)[number][0]>('near_sideline')
  const [err, setErr] = useState<string | null>(null)
  const cal = a.calibration
  const pts = cal?.saved.points ?? []
  const save = async (mode_: 'fixed' | 'keyframes', points: Landmark[]) => {
    if (!a.analysisId) return
    setErr(null)
    try { await api.putCalibration(a.analysisId, mode_, points); a.bump() } catch (e) { setErr((e as Error).message) }
  }
  const add = async () => {
    if (!pending) return
    await save(cal?.saved.mode ?? 'fixed', [...pts, { frame: pending.frame, pixel: [pending.x, pending.y], field: [yl, LAT.find((l) => l[0] === lat)![1]] }])
    clearPending()
  }
  const errs = cal ? Object.values(cal.status.errors) : []
  const mean = errs.length ? errs.reduce((s, e) => s + e.mean, 0) / errs.length : null
  return (
    <aside className="flex w-[292px] shrink-0 flex-col gap-4 overflow-y-auto border-l border-line bg-bg p-3">
      <Section title="Detection">
        <div className="grid grid-cols-[88px_1fr] items-center gap-x-2 gap-y-2">
          <Label>Detector</Label><Select value={a.detector} onChange={(e) => a.setDetector(e.target.value)}>{a.models?.detectors.map((d) => <option key={d.id} value={d.id}>{d.label}</option>)}</Select>
          <Label>Image size</Label><Select value={a.imgsz} onChange={(e) => a.setImgsz(Number(e.target.value))}>{[640, 960, 1280, 1600].map((s) => <option key={s}>{s}</option>)}</Select>
          <Label>Max frames</Label><input type="number" min={0} value={a.maxFrames} onChange={(e) => a.setMaxFrames(Math.max(0, Number(e.target.value)))} className="num h-7 rounded-sm border border-line2 bg-bg px-2 text-xs" aria-label="Max frames (0 = all)" />
        </div>
      </Section>
      <Section title="Tracking" meta={a.drift && <Tag tone={a.drift.is_fixed ? 'measured' : 'warn'}>{a.drift.is_fixed ? 'Camera fixed' : `Camera moves ${(a.drift.span_frac_of_width * 100).toFixed(0)}%`}</Tag>}>
        <div className="grid grid-cols-[88px_1fr] items-center gap-x-2 gap-y-2">
          <Label>Tracker</Label><Select value={a.preset} onChange={(e) => a.setPreset(e.target.value)}>{a.models?.trackers.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}</Select>
          <Label>Region</Label>
          <div className="flex items-center gap-2"><span className="text-xs text-mute">{a.roi ? `${a.roi.include.length} vertices` : 'None'}</span><Btn onClick={() => setMode(mode === 'region' ? 'review' : 'region')} active={mode === 'region'}>{mode === 'region' ? 'Done' : 'Edit'}</Btn></div>
        </div>
        <p className="mb-0 mt-2 text-2xs leading-snug text-dim">Detections are cached: changing the tracker or region does not run the detector again.</p>
      </Section>
      <Section title="Calibration" meta={<Tag tone="bad">Experimental</Tag>}>
        <div className="mb-2 flex items-center justify-between">
          <Segmented small value={cal?.saved.mode ?? 'fixed'} onChange={(m) => save(m, pts)} options={[{ id: 'fixed', label: 'Fixed' }, { id: 'keyframes', label: 'Keyframes' }]} />
          <Btn onClick={() => setMode(mode === 'calibrate' ? 'review' : 'calibrate')} active={mode === 'calibrate'} disabled={!a.analysisId}>{mode === 'calibrate' ? 'Done' : 'Calibrate'}</Btn>
        </div>
        {a.drift && !a.drift.is_fixed && cal?.saved.mode !== 'keyframes' && <p className="mb-2 mt-0 text-2xs leading-snug text-warn">The camera moves, so one homography is invalid away from the calibrated view. Use keyframes.</p>}
        {mode === 'calibrate' && (
          <div className="mb-3 rounded-md border border-line bg-panel p-2">
            <div className="grid grid-cols-2 gap-2"><div><Label>Yard line</Label><Select className="w-full" value={yl} onChange={(e) => setYl(Number(e.target.value))}>{YARDS.map((y) => <option key={y} value={y}>{y === 60 ? '60 (midfield)' : y}</option>)}</Select></div>
              <div><Label>Lateral</Label><Select className="w-full" value={lat} onChange={(e) => setLat(e.target.value as typeof lat)}>{LAT.map((l) => <option key={l[0]} value={l[0]}>{l[0].replace('_', ' ')}</option>)}</Select></div></div>
            <div className="mt-2 h-[72px]"><FieldView dots={[{ id: 0, x: yl, y: LAT.find((l) => l[0] === lat)![1], team: -1 }]} selected={[]} /></div>
            <div className="mt-2 flex items-center gap-2"><Btn variant="primary" onClick={add} disabled={!pending}>Add landmark</Btn>
              <span className="num text-2xs text-dim">{pending ? `pixel ${pending.x.toFixed(0)}, ${pending.y.toFixed(0)} · f${pending.frame}` : 'Click the frame, then pick its lines'}</span></div>
          </div>
        )}
        <Kv rows={[['Landmarks', String(pts.length)], ['Reprojection error', mean === null ? '–' : `${fmt(mean, 2)} yd`], ['Homography', cal?.status.fitted ? 'Fitted' : 'Not fitted']]} />
        {(cal?.status.message || err) && <p className="mb-0 mt-2 text-2xs text-warn">{err ?? cal?.status.message}</p>}
        <p className="mb-0 mt-2 text-2xs leading-snug text-dim">Error is measured at your clicked points only. Not validated on real footage.</p>
        {pts.length > 0 && (
          <ul className="num m-0 mt-2 max-h-40 list-none overflow-y-auto p-0 text-2xs text-mute">
            {pts.map((l, i) => (
              <li key={i} className="flex items-center justify-between gap-2 border-t border-line py-1">
                <span>{i + 1} · f{l.frame}</span><span className="text-dim">{l.field[0]}, {l.field[1].toFixed(1)} yd</span>
                <button className="text-dim hover:text-bad" onClick={() => save(cal!.saved.mode, pts.filter((_, j) => j !== i))} aria-label={`Remove landmark ${i + 1}`}>remove</button>
              </li>
            ))}
          </ul>
        )}
        <span hidden>{frame}</span>
      </Section>
    </aside>
  )
}

import { api } from '../lib/api'
import { base, clock, when } from '../lib/format'
import { useApp } from '../state/AppContext'
import { Btn, Empty, Kv, Section, Tag } from '../components/ui'

export default function SettingsPage({ go }: { go: (r: string) => void }) {
  const a = useApp()
  const th = 'border-b border-line px-2 py-1.5 text-left text-2xs font-medium text-dim'
  const td = 'border-b border-line/60 px-2 py-1.5'
  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto flex max-w-[1080px] flex-col gap-8 px-8 py-6">
        <h1 className="m-0 text-sm font-semibold">Settings</h1>
        <Section title="Analyses" meta={<span className="num">{a.analyses.length} for this clip</span>}>
          {!a.analyses.length ? <Empty title="No analyses recorded">Run detection and tracking from the toolbar. Each run is recorded here with the detector, tracker and region used.</Empty> : (
            <table className="w-full border-collapse text-xs"><thead><tr><th className={th}>Tracker</th><th className={th}>Region</th><th className={th}>Detector</th><th className={`${th} text-right`}>Tracks</th><th className={`${th} text-right`}>Frames</th><th className={th}>Created</th><th className={th} /></tr></thead>
              <tbody>{a.analyses.map((r) => (
                <tr key={r.id} className={r.id === a.analysisId ? 'bg-accent-soft' : 'hover:bg-panel'}><td className={`${td} font-medium`}>{r.tracker}</td><td className={td}>{r.roi ? 'Yes' : 'No'}</td><td className={`${td} text-mute`}>{base(r.weights)}</td>
                  <td className={`${td} num text-right`}>{r.tracks}</td><td className={`${td} num text-right text-mute`}>{r.frames}</td><td className={`${td} num text-mute`}>{when(r.created)}</td>
                  <td className={`${td} text-right`}>{r.id === a.analysisId ? <Tag tone="measured">Open</Tag> : <Btn onClick={() => { a.setAnalysisId(r.id); go('film') }}>Open</Btn>}</td></tr>))}</tbody></table>)}
        </Section>
        <div className="grid grid-cols-2 gap-10">
          <Section title="Footage">
            <table className="w-full border-collapse text-xs"><thead><tr><th className={th}>Clip</th><th className={`${th} text-right`}>Size</th><th className={`${th} text-right`}>Length</th><th className={`${th} text-right`}>Runs</th><th className={`${th} text-right`}>Landmarks</th></tr></thead>
              <tbody>{a.clips.map((c) => (<tr key={c.name} className="hover:bg-panel"><td className={`${td} max-w-[200px] truncate`} title={c.name}>{c.name}</td><td className={`${td} num text-right text-mute`}>{c.width}×{c.height}</td><td className={`${td} num text-right text-mute`}>{clock(c.duration_s)}</td><td className={`${td} num text-right`}>{c.analyses}</td><td className={`${td} num text-right`}>{c.landmarks}</td></tr>))}</tbody></table>
          </Section>
          <div className="flex flex-col gap-6">
            <Section title="Models">
              <Kv rows={[...(a.models?.detectors.map((d): [string, string] => [d.label, base(d.id)]) ?? []), ...(a.models?.trackers.map((t): [string, string] => [t.label, `${t.type}, ${t.gmc === 'none' ? 'no GMC' : 'GMC ' + t.gmc}, buffer ${t.buffer}`]) ?? [])]} />
            </Section>
            <Section title="System">
              <Kv rows={[['Compute', a.device ?? '–'], ['Footage folder', a.paths?.videos ?? '–'], ['Cache folder', a.paths?.cache ?? '–'], ['Regions folder', a.paths?.rois ?? '–']]} />
              <p className="mb-0 mt-2 text-2xs text-dim">Detections and tracks are cached by clip, detector and tracker settings; deleting the cache folder only forces a re-run.</p>
            </Section>
          </div>
        </div>
      </div>
    </div>
  )
}
export { api }

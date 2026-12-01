import { useState, type ReactNode } from 'react'
import { api, type BenchRow } from '../lib/api'
import { cn, signed } from '../lib/format'
import { useFetch } from '../lib/hooks'
import { GroupedBars, HBars } from '../components/charts'
import { Empty, Kv, LEVEL_TONE, Tag } from '../components/ui'

const bold = (s: string): ReactNode[] => s.split(/\*\*(.+?)\*\*/g).map((p, i) => (i % 2 ? <b key={i} className="font-semibold text-fg">{p}</b> : p))

function Block({ id, n, title, children }: { id: string; n: number; title: string; children: ReactNode }) {
  return (
    <section id={id} className="scroll-mt-4 border-t border-line pt-4">
      <h2 className="mb-3 mt-0 flex items-baseline gap-2 text-sm font-semibold"><span className="num text-dim">{n}</span>{title}</h2>
      {children}
    </section>
  )
}

export default function ModelEvaluation() {
  const { data: ev, error } = useFetch(() => api.evaluation(), 'eval')
  const [sort, setSort] = useState<{ k: keyof BenchRow; dir: 1 | -1 }>({ k: 'tracks', dir: 1 })
  if (error) return <div className="p-6"><Empty title="Could not load results">{error}</Empty></div>
  if (!ev) return <div className="p-6 text-xs text-dim">Loading</div>
  const e = ev.eval, bench = ev.benchmark.filter((r) => !r.config.includes('TOO_TIGHT'))
  const rows = [...bench].sort((a, b) => (((a[sort.k] as number) ?? 0) - ((b[sort.k] as number) ?? 0)) * sort.dir)
  const best = bench.filter((r) => !r.config.includes('ROI')).sort((a, b) => a.tracks - b.tracks)[0]
  const bth = (k: keyof BenchRow, label: string, right = true) => (
    <th className={cn('cursor-pointer select-none border-b border-line px-2 py-1.5 text-2xs font-medium text-dim hover:text-fg', right ? 'text-right' : 'text-left')} onClick={() => setSort((s) => ({ k, dir: s.k === k ? (-s.dir as 1 | -1) : 1 }))}>{label}{sort.k === k ? (sort.dir === 1 ? ' ↑' : ' ↓') : ''}</th>)
  const nav = [['detector', 'Detector'], ['tracking', 'Tracking'], ['dataset', 'Dataset'], ['limits', 'Limitations'], ['status', 'Validation status']]

  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto grid max-w-[1180px] grid-cols-[132px_1fr] gap-8 px-8 py-6">
        <aside className="sticky top-0 self-start pt-1 text-xs">
          <h1 className="m-0 mb-3 text-sm font-semibold">Model Evaluation</h1>
          <ul className="m-0 flex list-none flex-col gap-0.5 p-0">{nav.map(([id, l]) => <li key={id}><a href={`#${id}`} onClick={(ev_) => { ev_.preventDefault(); document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' }) }} className="block rounded-sm px-1.5 py-1 text-mute no-underline hover:bg-raised hover:text-fg">{l}</a></li>)}</ul>
        </aside>

        <div className="flex min-w-0 flex-col gap-8">
          <Block id="detector" n={1} title="Detector: pretrained vs fine-tuned">
            {!e ? <Empty title="No evaluation results">Run train.py to produce results/eval.json. Nothing is shown until real numbers exist.</Empty> : (
              <>
                <p className="mb-3 mt-0 max-w-[80ch] text-xs leading-relaxed text-mute">Both models were scored on the same held-out <b className="text-fg">{e.baseline.split}</b> split at image size {e.baseline.imgsz}. The pretrained model is <span className="num">{e.baseline.weights}</span> (COCO, person class only); the fine-tuned model has the same architecture with the backbone frozen then unfrozen. Best checkpoint chosen on the validation split; the test split was used once.</p>
                <div className="grid grid-cols-[1.35fr_1fr] gap-8">
                  <GroupedBars groups={ev.metrics.map(([k, l]) => ({ label: l, a: e.baseline[k as 'precision'], b: e.finetuned[k as 'precision'] }))} names={['Pretrained', 'Fine-tuned']} />
                  <table className="h-fit w-full border-collapse text-xs">
                    <thead><tr>{['Metric', 'Pretrained', 'Fine-tuned', 'Change'].map((h, i) => <th key={h} className={cn('border-b border-line px-2 py-1.5 text-2xs font-medium text-dim', i ? 'text-right' : 'text-left')}>{h}</th>)}</tr></thead>
                    <tbody>{ev.metrics.map(([k, l]) => { const A = e.baseline[k as 'precision'], B = e.finetuned[k as 'precision']; return (
                      <tr key={k}><td className="border-b border-line/60 px-2 py-1.5">{l}</td><td className="num border-b border-line/60 px-2 text-right text-mute">{A.toFixed(3)}</td><td className="num border-b border-line/60 px-2 text-right font-medium">{B.toFixed(3)}</td><td className="num border-b border-line/60 px-2 text-right text-ok">{signed(B - A, 3)}</td></tr>) })}</tbody>
                  </table>
                </div>
                <p className="mb-0 mt-3 max-w-[90ch] text-2xs leading-relaxed text-dim">Precision and recall are at the confidence that maximises F1. mAP50 uses IoU 0.50; mAP50-95 averages IoU 0.50 to 0.95, which rewards tighter boxes and is therefore always lower. Read with the limitations below: the test set is small and the baseline is penalised for detecting spectators the dataset does not label.</p>
              </>)}
          </Block>

          <Block id="tracking" n={2} title="Tracker benchmark">
            {!bench.length ? <Empty title="No tracker benchmark">Run scripts/benchmark_trackers.py to produce results/tracker_benchmark.jsonl.</Empty> : (
              <>
                <p className="mb-3 mt-0 max-w-[80ch] text-xs leading-relaxed text-mute"><Tag tone="warn">Not accuracy</Tag> <span className="ml-1">Every configuration replays the same cached detections from one handheld clip. These are behavioural counts: there are no ground-truth identities, so fewer tracks can mean fewer ID switches or players merged. About 22 players are on the field.</span></p>
                <div className="grid grid-cols-[1fr_1fr] gap-8">
                  <div><div className="mb-1 text-2xs text-dim">Tracks created (lower looks less fragmented)</div>
                    <HBars rows={[...bench].sort((a, b) => a.tracks - b.tracks).map((r) => ({ label: r.config, value: r.tracks }))} highlight={['byte_legacy_conf0.25', best?.config ?? '']} /></div>
                  <div className="max-h-[470px] overflow-auto">
                    <table className="w-full border-collapse text-xs"><thead className="sticky top-0 bg-bg"><tr>{bth('config', 'Config', false)}{bth('tracks', 'Tracks')}{bth('median_track_len', 'Median len')}{bth('tracks_ge_100f', '≥100 f')}{bth('median_concurrent', 'Concurrent')}{bth('tracker_ms_per_frame', 'ms/frame')}</tr></thead>
                      <tbody>{rows.map((r) => <tr key={r.config} className="hover:bg-panel"><td className="border-b border-line/60 px-2 py-1">{r.config}</td><td className="num border-b border-line/60 px-2 text-right">{r.tracks}</td><td className="num border-b border-line/60 px-2 text-right text-mute">{r.median_track_len.toFixed(0)}</td><td className="num border-b border-line/60 px-2 text-right text-mute">{r.tracks_ge_100f}</td><td className="num border-b border-line/60 px-2 text-right text-mute">{r.median_concurrent.toFixed(0)}</td><td className="num border-b border-line/60 px-2 text-right text-mute">{r.tracker_ms_per_frame.toFixed(1)}</td></tr>)}</tbody></table>
                  </div>
                </div>
                <p className="mb-0 mt-3 max-w-[90ch] text-2xs leading-relaxed text-dim">Highlighted: the original ByteTrack baseline (detections scored 0.25 or higher, so its low-score second pass never ran) and the configuration with the fewest tracks. Rows marked ROI used a static region of interest, which is only approximate on a moving camera.</p>
              </>)}
          </Block>

          <Block id="dataset" n={3} title="Dataset">
            {ev.manifest ? (
              <div className="grid grid-cols-[1fr_1.2fr] gap-8">
                <Kv rows={[['Train images', `${ev.manifest.images.train} (${ev.manifest.player_boxes.train.toLocaleString()} boxes)`], ['Validation images', `${ev.manifest.images.val} (${ev.manifest.player_boxes.val.toLocaleString()} boxes)`], ['Test images', `${ev.manifest.images.test} (${ev.manifest.player_boxes.test.toLocaleString()} boxes)`], ['Scene groups', String(ev.manifest.n_groups)]]} />
                <p className="m-0 text-xs leading-relaxed text-mute">{ev.manifest.source}. Collapsed to one <span className="num">player</span> class and re-split by scene group so no scene appears in two splits.</p>
              </div>) : <Empty title="No dataset manifest">Run the dataset preparation to produce data/datasets/aflb_player/manifest.json.</Empty>}
          </Block>

          <Block id="limits" n={4} title="Limitations">
            <ol className="m-0 flex max-w-[92ch] list-decimal flex-col gap-2 pl-5 text-xs leading-relaxed text-mute marker:text-dim">{ev.limitations.map((l, i) => <li key={i}>{bold(l)}</li>)}</ol>
          </Block>

          <Block id="status" n={5} title="Validation status">
            <table className="w-full max-w-[920px] border-collapse text-xs"><tbody>{ev.status.map((s) => (
              <tr key={s.stage}><td className="w-36 border-b border-line/60 py-2 pr-4 align-top"><Tag tone={LEVEL_TONE[s.level]}>{s.level[0].toUpperCase() + s.level.slice(1)}</Tag></td><td className="w-52 border-b border-line/60 py-2 pr-4 align-top font-medium">{s.stage}</td><td className="border-b border-line/60 py-2 text-mute">{s.detail}</td></tr>))}</tbody></table>
          </Block>
        </div>
      </div>
    </div>
  )
}

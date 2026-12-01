import { RouteDemo } from '../landing/RouteDemo'
import { LineChart } from '../components/charts'
import { useEffect, useId, useMemo, useRef, useState, type ReactNode } from 'react'
import { Btn, Empty, Kv, Label, Section, Select, Stat, Tag } from '../components/ui'
import { niceTicks } from '../components/charts'
import { api } from '../lib/api'
import { cn } from '../lib/format'
import {
  FEATURE_LABELS, links, parseHoldouts, research, researchQuery, researchRequest, routeSegments,
  type Cohort, type EndpointEvent, type Features, type Inference, type LibraryResponse, type ModelReport,
  type QualityInput, type QualityResponse, type ResearchStatus, type RouteBreak,
  type RoutePoint, type RouteReference, type Score,
} from '../lib/research'
import { useApp } from '../state/AppContext'

const input = 'h-7 min-w-0 rounded-sm border border-line2 bg-bg px-2 text-xs outline-none focus-visible:border-accent'
const cell = 'border-b border-line/60 px-3 py-2'
const heading = 'sticky top-0 z-10 border-b border-line bg-panel px-3 py-2 text-left text-2xs font-medium text-dim'
const number = (value: number | null | undefined, digits = 1) => typeof value === 'number' && Number.isFinite(value) ? value.toLocaleString(undefined, { maximumFractionDigits: digits, minimumFractionDigits: digits }) : '—'
const count = (value: number | null | undefined) => number(value, 0)
const percent = (value: number | null | undefined, digits = 1) => typeof value === 'number' && Number.isFinite(value) ? `${number(value * 100, digits)}%` : '—'
const latency = (value: number | null | undefined) => typeof value === 'number' && Number.isFinite(value) && value > 0 && value < .01 ? '<0.01' : number(value, 2)
const labelName = (value: string | null | undefined) => !value || value === 'UNLABELED' ? 'Unlabeled' : value.replaceAll('_', ' ')

/** Local request lifecycle: changing filters clears old evidence and aborts its request. */
function useResource<T>(path: string | null, revision = 0) {
  const [state, setState] = useState<{ key: string; data: T | null; error: string | null; loading: boolean }>({ key: '', data: null, error: null, loading: false })
  const key = `${path}:${revision}`
  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    researchRequest<T>(path, { signal: controller.signal }).then(data => {
      if (!controller.signal.aborted) setState({ key, data, error: null, loading: false })
    }).catch((e: Error) => {
      if (!controller.signal.aborted) setState({ key, data: null, error: e.message, loading: false })
    })
    return () => controller.abort()
  }, [path, key])
  const current = state.key === key && path ? state : { data: null, error: null, loading: !!path }
  return { ...current, previousData: state.data }
}

function Loading({ text = 'Loading stored evidence…' }: { text?: string }) {
  return <div role="status" aria-live="polite" className="space-y-3 py-5">
    <p className="m-0 text-xs text-dim">{text}</p>
    {[80, 100, 65].map(width => <div key={width} className="h-3 rounded-sm bg-raised" style={{ width: `${width}%` }} />)}
  </div>
}

function ErrorNotice({ children }: { children: ReactNode }) {
  return <p role="alert" className="m-0 border-l-2 border-bad bg-panel px-3 py-2 text-xs leading-relaxed text-bad">{children}</p>
}

function FeatureTable({ features }: { features: Features }) {
  return <dl className="m-0 grid grid-cols-[1fr_auto] gap-x-5 text-xs">
    {Object.entries(features).map(([key, value]) => {
      const [label, unit] = FEATURE_LABELS[key] ?? [key.replaceAll('_', ' '), '']
      return <div className="contents" key={key}><dt className="border-b border-line/60 py-1.5 text-mute">{label}</dt>
        <dd className="num m-0 border-b border-line/60 py-1.5 text-right">{key === 'valid_fraction' ? percent(value) : number(value, unit === '' ? 0 : 2)} <span className="text-dim">{unit === 'fraction' ? '' : unit}</span></dd></div>
    })}
  </dl>
}

function BreakTable({ breaks }: { breaks: RouteBreak[] }) {
  return breaks.length ? <div className="overflow-x-auto"><table className="w-full text-xs"><thead><tr>
    {['Time · s', 'Depth · yd', 'Turn · °', 'Speed · yd/s'].map(text => <th key={text} className={`${heading} text-right`}>{text}</th>)}
  </tr></thead><tbody>{breaks.map((cut, i) => <tr key={`${cut.time_s}:${i}`}>
    {[cut.time_s, cut.depth_yd, cut.angle_deg, cut.speed_yps].map((v, j) => <td className={`${cell} num text-right`} key={j}>{number(v)}</td>)}
  </tr>)}</tbody></table></div> : <p className="my-2 text-xs text-dim">No breaks detected in the observed segment.</p>
}

/** Upfield vertical, inward horizontal, with an equal yard scale on both axes. */
function RoutePlot({ points, breaks = [], variation, title = 'Observed relative trajectory' }: {
  points: RoutePoint[]; breaks?: RouteBreak[]; variation?: Cohort['variation']; title?: string
}) {
  const [elapsed, setElapsed] = useState<number | null>(null)
  const [playing, setPlaying] = useState(false)
  const animationStart = useRef(0)
  const valid = points.filter(p => p[3] && p.slice(0, 3).every(Number.isFinite))
  const end = points.length ? points[points.length - 1][0] : 0
  const time = Math.min(elapsed ?? end, end)
  useEffect(() => {
    if (!playing) return
    let handle = 0, prior: number | null = null
    let progress = animationStart.current
    const step = (stamp: number) => {
      const dt = prior === null ? 0 : Math.min((stamp - prior) / 1000, .2)
      prior = stamp
      progress = Math.min(end, progress + dt)
      setElapsed(progress)
      if (progress >= end) setPlaying(false)
      else handle = requestAnimationFrame(step)
    }
    handle = requestAnimationFrame(step)
    return () => cancelAnimationFrame(handle)
  }, [playing, end])
  if (!valid.length) return <Empty title="No valid trajectory samples">The stored route has no usable positions to plot.</Empty>
  const ranges = variation?.filter(v => v.n >= 5 && v.time_s <= time) ?? []
  const coordinates = [...valid.map(p => [p[1], p[2]]), ...ranges.flatMap(v => [v.p10, v.p90])]
  const x0 = Math.min(-3, ...coordinates.map(p => p[1])) - 1
  const x1 = Math.max(8, ...coordinates.map(p => p[1])) + 1
  const y0 = Math.min(-3, ...coordinates.map(p => p[0])) - 1
  const y1 = Math.max(15, ...coordinates.map(p => p[0])) + 2
  const width = 640, height = 350, margin = { l: 50, r: 22, t: 18, b: 38 }
  const scale = Math.min((width - margin.l - margin.r) / (x1 - x0), (height - margin.t - margin.b) / (y1 - y0))
  const ox = margin.l + ((width - margin.l - margin.r) - (x1 - x0) * scale) / 2
  const oy = margin.t + ((height - margin.t - margin.b) - (y1 - y0) * scale) / 2
  const sx = (inward: number) => ox + (inward - x0) * scale
  const sy = (upfield: number) => height - margin.b - (upfield - y0) * scale - (oy - margin.t)
  const path = (segment: RoutePoint[]) => segment.map((p, i) => `${i ? 'L' : 'M'}${sx(p[2]).toFixed(2)},${sy(p[1]).toFixed(2)}`).join(' ')
  const current = valid.filter(p => p[0] <= time).at(-1)
  const tickStyle = { fontSize: 10, fill: 'var(--color-dim)' }
  return <div>
    <div className="border border-line bg-panel">
      <svg viewBox={`0 0 ${width} ${height}`} className="block w-full" style={{ maxHeight: 420 }} role="img" aria-label={`${title}. Horizontal axis inward yards; vertical axis upfield yards. Invalid samples split the path.`}>
        <title>{title}</title>
        {niceTicks(x0, x1, 5).map(v => <g key={`x${v}`}><line x1={sx(v)} x2={sx(v)} y1={sy(y0)} y2={sy(y1)} stroke="var(--color-line)" strokeDasharray={v === 0 ? undefined : '2 5'} /><text x={sx(v)} y={height - 21} textAnchor="middle" className="num" style={tickStyle}>{v}</text></g>)}
        {niceTicks(y0, y1, 6).map(v => <g key={`y${v}`}><line x1={sx(x0)} x2={sx(x1)} y1={sy(v)} y2={sy(v)} stroke="var(--color-line)" /><text x={sx(x0) - 9} y={sy(v) + 3} textAnchor="end" className="num" style={tickStyle}>{v}</text></g>)}
        <text x={width / 2} y={height - 5} textAnchor="middle" style={tickStyle}>Inward from start · yd</text>
        <text transform={`translate(14 ${height / 2}) rotate(-90)`} textAnchor="middle" style={tickStyle}>Upfield from start · yd</text>
        {ranges.map(v => <rect key={v.time_s} x={sx(v.p10[1])} y={sy(v.p90[0])} width={Math.max(1, (v.p90[1] - v.p10[1]) * scale)} height={Math.max(1, (v.p90[0] - v.p10[0]) * scale)} fill="var(--color-measured)" opacity={.035} />)}
        {routeSegments(points).map((s, i) => <path key={`whole${i}`} d={path(s)} fill="none" stroke="var(--color-line2)" strokeWidth={1.5} strokeDasharray="3 4" />)}
        {routeSegments(points, time).map((s, i) => <path key={`seen${i}`} d={path(s)} fill="none" stroke="var(--color-accent)" strokeWidth={2} strokeLinejoin="round" />)}
        {breaks.filter(b => b.time_s <= time).map((b, i) => {
          const p = valid.find(p => Math.abs(p[0] - b.time_s) < .051)
          return p ? <g key={i}><circle cx={sx(p[2])} cy={sy(p[1])} r={5} fill="var(--color-bg)" stroke="var(--color-warn)" /><title>{`Break at ${number(b.time_s)} s · ${number(b.angle_deg)}°`}</title></g> : null
        })}
        <circle cx={sx(valid[0][2])} cy={sy(valid[0][1])} r={5} fill="var(--color-panel)" stroke="var(--color-fg)" strokeWidth={1.5} />
        {current && <circle cx={sx(current[2])} cy={sy(current[1])} r={4} fill="var(--color-accent)" />}
      </svg>
    </div>
    <div className="mt-2 flex items-center gap-3">
      <Btn disabled={end <= 0} onClick={() => {
        if (playing) { setPlaying(false); return }
        animationStart.current = time >= end ? 0 : time
        setElapsed(animationStart.current); setPlaying(true)
      }}>{playing ? 'Pause' : 'Play route'}</Btn>
      <input className="min-w-0 flex-1" aria-label="Route elapsed time" type="range" min={0} max={end || 1} step={.1} value={time} onChange={e => { setElapsed(Number(e.target.value)); setPlaying(false) }} />
      <span className="num w-24 text-right text-2xs text-mute">{number(time)} / {number(end)} s</span>
    </div>
    <p className="mb-0 mt-2 text-2xs text-dim">Start ring · current position dot · detected breaks in amber · gaps stay disconnected. Dashed path is the complete stored segment.</p>
  </div>
}

function CohortPanel({ cohort }: { cohort: Cohort }) {
  if (!cohort.available || (cohort.n ?? 0) < 5) return <Empty title="Cohort comparison unavailable">{cohort.reason ?? 'At least five source-labeled comparable routes are required.'}</Empty>
  return <div className="space-y-3">
    <div className="flex flex-wrap gap-x-5 gap-y-2"><Stat label="Source-labeled routes" value={count(cohort.n)} /><Stat label="Games" value={count(cohort.games)} /><Tag tone="measured">{labelName(cohort.label)}</Tag></div>
    {cohort.representative && <RoutePlot points={cohort.representative.points} breaks={cohort.representative.breaks} variation={cohort.variation} title="Actual representative route with cohort coordinate ranges" />}
    <p className="m-0 max-w-[80ch] text-2xs leading-relaxed text-dim">{cohort.interpretation ?? 'Coordinate-wise percentiles are statistical ranges, not actual player routes.'} The solid path is one stored representative. Shading requires five valid observations at each elapsed time.</p>
    {cohort.statistics && <div className="overflow-auto"><table className="w-full text-xs"><caption className="sr-only">Cohort feature distribution</caption><thead><tr><th className={heading}>Feature</th>{['10th percentile', 'Median', '90th percentile'].map(v => <th className={`${heading} text-right`} key={v}>{v}</th>)}</tr></thead><tbody>
      {Object.entries(cohort.statistics).map(([key, values]) => <tr key={key}><th scope="row" className={`${cell} text-left font-normal text-mute`}>{FEATURE_LABELS[key]?.[0] ?? key.replaceAll('_', ' ')} <span className="text-dim">{FEATURE_LABELS[key]?.[1]}</span></th>
        {[values.p10, values.median, values.p90].map((v, i) => <td key={i} className={`${cell} num text-right`}>{number(v, 2)}</td>)}</tr>)}
    </tbody></table></div>}
  </div>
}

function LibraryTab({ revision, labels, positions }: { revision: number; labels: string[]; positions: string[] }) {
  const [label, setLabel] = useState(''), [position, setPosition] = useState(''), [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState<string | null>(null)
  const listing = useResource<LibraryResponse>(researchQuery('/api/routes/library', { label, position, offset, limit: 100 }), revision)
  const options = listing.data ?? listing.previousData
  const rows = listing.data?.rows ?? []
  const selectedId = rows.some(r => r.id === selected) ? selected : rows[0]?.id ?? null
  const detail = useResource<RouteReference>(selectedId ? researchQuery('/api/routes/reference', { id: selectedId }) : null, revision)
  const route = detail.data
  const cohort = useResource<Cohort>(route?.label && route.label !== 'UNLABELED'
    ? researchQuery('/api/routes/cohort', { label: route.label, position: route.position ?? undefined, alignment: route.alignment ?? undefined }) : null, revision)
  return <div className="grid min-h-full xl:grid-cols-[minmax(340px,.85fr)_minmax(0,1.25fr)]">
    <section className="flex min-w-0 flex-col border-b border-line xl:border-r xl:border-b-0" aria-label="NFL trajectory library">
      <div className="flex flex-wrap items-center gap-3 border-b border-line px-4 py-3">
        <label className="flex items-center gap-2 text-2xs text-dim">Route<Select value={label} onChange={e => { setLabel(e.target.value); setOffset(0); setSelected(null) }} aria-label="Filter library route"><option value="">All routes</option>{(options?.labels ?? labels).map(v => <option key={v} value={v}>{labelName(v)}</option>)}</Select></label>
        <label className="flex items-center gap-2 text-2xs text-dim">Position<Select value={position} onChange={e => { setPosition(e.target.value); setOffset(0); setSelected(null) }} aria-label="Filter library position"><option value="">All positions</option>{(options?.positions ?? positions).map(v => <option key={v}>{v}</option>)}</Select></label>
        {(label || position) && <Btn variant="ghost" onClick={() => { setLabel(''); setPosition(''); setOffset(0) }}>Clear</Btn>}
      </div>
      <div className="min-h-48 flex-1 overflow-auto xl:max-h-[calc(100vh-240px)]">
        {listing.loading ? <div className="px-4"><Loading text="Loading NFL trajectories…" /></div> : listing.error ? <div className="p-4"><ErrorNotice>{listing.error}</ErrorNotice></div> : !rows.length ? <div className="p-4"><Empty title="No stored trajectories match">Clear a filter or refresh after tracking data has been prepared.</Empty></div> :
          <table className="w-full border-separate border-spacing-0 text-xs"><caption className="sr-only">Stored NFL tracking trajectories</caption><thead><tr>{['Route / player', 'Game / play', 'Depth', 'Time'].map(v => <th key={v} className={heading}>{v}</th>)}</tr></thead><tbody>
            {rows.map(row => <tr key={row.id} className={cn('align-top', selectedId === row.id ? 'bg-accent-soft' : 'hover:bg-panel')} aria-selected={selectedId === row.id}>
              <td className={cell}><button className="block text-left font-medium hover:text-accent" onClick={() => setSelected(row.id)} aria-pressed={selectedId === row.id} aria-label={`Inspect ${labelName(row.label)} NFL player ${row.nflId}, game ${row.gameId}, play ${row.playId}`}>
                {labelName(row.label)}<span className="mt-0.5 block text-2xs font-normal text-dim">{row.position ?? 'Position unavailable'} · nflId <span className="num">{row.nflId}</span></span></button></td>
              <td className={`${cell} num text-2xs text-mute`}>{row.gameId}<span className="block text-dim">{row.season} · play {row.playId}</span></td>
              <td className={`${cell} num whitespace-nowrap`}>{number(row.depth_yd)} <span className="text-dim">yd</span></td>
              <td className={`${cell} num whitespace-nowrap`}>{number(row.duration_s)} <span className="text-dim">s</span></td>
            </tr>)}
          </tbody></table>}
      </div>
      <div className="flex flex-wrap items-center gap-3 border-t border-line px-4 py-3 text-2xs text-dim">
        <span className="num">{listing.data ? `${listing.data.total ? offset + 1 : 0}–${offset + rows.length} of ${count(listing.data.total)}` : '100 routes per page'}</span>
        <div className="ml-auto flex gap-2"><Btn disabled={offset === 0 || listing.loading} onClick={() => { setOffset(n => Math.max(0, n - 100)); setSelected(null) }}>Previous</Btn><Btn disabled={!listing.data || offset + 100 >= listing.data.total || listing.loading} onClick={() => { setOffset(n => n + 100); setSelected(null) }}>Next 100</Btn></div>
      </div>
    </section>
    <div className="min-w-0 space-y-5 p-4">
      {detail.loading ? <Loading text="Loading the selected route…" /> : detail.error ? <ErrorNotice>{detail.error}</ErrorNotice> : !route ? <Empty title="Select a stored route">Inspect its full observed path, source label, player identifier and break measurements.</Empty> : <>
        <div className="flex flex-wrap items-baseline gap-3"><h2 className="m-0 text-sm font-semibold">{labelName(route.label)}</h2><Tag tone={route.label ? 'measured' : 'warn'}>{route.label ? 'Source-labeled tracking' : 'Shape only · no route label'}</Tag><span className="num ml-auto text-2xs text-dim">{route.season} · {route.position ?? 'Position unavailable'}</span></div>
        <Kv rows={[
          ['Source label', route.original_label ?? 'Not supplied'], ['Source player', `nflId ${route.nflId}`],
          ['Game / play', `${route.gameId} / ${route.playId}`], ['Alignment', route.alignment ?? 'Not supplied'],
          ['Segment endpoint', route.endpoint_policy.replaceAll('_', ' ')],
        ]} />
        {route.direction_source !== 'source_playDirection' && <p className="m-0 border-l-2 border-warn bg-panel px-3 py-2 text-xs text-warn">Direction is inferred or unreviewed in this source. Relative axes inherit that uncertainty. Source: {route.direction_source.replaceAll('_', ' ')}.</p>}
        <RoutePlot key={route.id} points={route.points} breaks={route.breaks} />{route.series && <div className="grid gap-4 xl:grid-cols-2"><Section title="Derived speed · yd/s"><LineChart x={route.series.speed.map(p=>p[0])} y={route.series.speed.map(p=>p[1])} height={110} xLabel="s" yLabel="yd/s"/></Section><Section title="Derived acceleration · yd/s²"><LineChart x={route.series.acceleration.map(p=>p[0])} y={route.series.acceleration.map(p=>p[1])} height={110} xLabel="s" yLabel="yd/s²"/></Section></div>}
        {route.series?.separation.length ? <Section title="Nearest source-tracked defender · yd"><LineChart x={route.series.separation.map(p=>p[0])} y={route.series.separation.map(p=>p[1])} height={100} xLabel="s" yLabel="yd"/></Section> : null}
        <p className="m-0 text-2xs leading-relaxed text-dim">This is the entire stored observed segment, not proof of a completed intended route. Player identity is the source nflId, not a video identity match. Yards retain their physical scale.</p>
        <div className="grid gap-5 2xl:grid-cols-2"><Section title="Route features"><FeatureTable features={route.features} /></Section><Section title="Detected breaks"><BreakTable breaks={route.breaks} /></Section></div>
        <Section title="Comparable source-labeled routes" meta={route.position ?? undefined}>
          {cohort.loading ? <Loading text="Loading the comparable route distribution…" /> : cohort.error ? <ErrorNotice>{cohort.error}</ErrorNotice> : cohort.data ? <CohortPanel cohort={cohort.data} /> : <Empty title="No verified route cohort">Unlabeled trajectories cannot establish a route-class distribution.</Empty>}
        </Section>
      </>}
    </div>
  </div>
}

const REASONS: Record<string, string> = {
  insufficient_holdout: 'More independent holdout landmarks are required.', holdout_not_independent: 'Holdout independence has not been established.',
  review_required: 'Record a camera and frame-interval review.', review_camera_mismatch: 'The review belongs to another camera.',
  calibration_frame_not_reviewed: 'The calibration frame is outside the reviewed interval.', review_interval_too_long: 'The reviewed interval exceeds the quality policy.',
  insufficient_image_spread: 'Fitting landmarks cover too little of the image.', insufficient_field_spread: 'Fitting landmarks cover too little of the field.',
  insufficient_axis_spread: 'Fitting landmarks are too concentrated along one axis.', invalid_fit_projection: 'Some fitted landmarks cannot be projected safely.',
  invalid_holdout_projection: 'Some holdouts cannot be projected safely.', holdout_extrapolation: 'Holdouts fall outside the fitting landmark hull.',
  landmark_uncertainty_exceeded: 'Local pixel sensitivity exceeds the policy.', holdout_rmse_exceeded: 'Holdout RMSE exceeds the policy.',
  holdout_max_error_exceeded: 'Maximum holdout error exceeds the policy.',
}

type HoldoutRow = { px: string; py: string; fx: string; fy: string }
const blankHoldout = (): HoldoutRow => ({ px: '', py: '', fx: '', fy: '' })

function QualityForm({ analysisId, onSaved }: { analysisId: string; onSaved: () => void }) {
  const app = useApp()
  const frames = useMemo(() => [...new Set(app.calibration?.saved.points.map(p => p.frame) ?? [])].sort((a, b) => a - b), [app.calibration])
  const [calibrationFrame, setCalibrationFrame] = useState(frames[0] ?? app.win[0])
  const [start, setStart] = useState(app.win[0]), [end, setEnd] = useState(app.win[1])
  const [reviewer, setReviewer] = useState(''), [notes, setNotes] = useState(''), [independent, setIndependent] = useState(false)
  const [rows, setRows] = useState<HoldoutRow[]>([blankHoldout(), blankHoldout(), blankHoldout()])
  const [advanced, setAdvanced] = useState(false), [jsonText, setJsonText] = useState('')
  const [error, setError] = useState(''), [message, setMessage] = useState(''), [busy, setBusy] = useState(false)
  const abort = useRef<AbortController | null>(null)
  useEffect(() => () => abort.current?.abort(), [])
  const nFrames = app.analysis?.video_info.n_frames ?? app.clip?.frames ?? 0
  const keyframes = app.calibration?.saved.mode === 'keyframes'
  const clip = app.clip?.name
  const save = async (event: React.FormEvent) => {
    event.preventDefault(); setError(''); setMessage('')
    try {
      if (!independent) throw new Error('Confirm that the holdouts were measured independently of the fitting landmarks.')
      if (!reviewer.trim() || !notes.trim()) throw new Error('Enter a reviewer and notes describing the camera interval that was checked.')
      if (![calibrationFrame, start, end].every(Number.isInteger) || start < 0 || end < start || (nFrames > 0 && end >= nFrames)) throw new Error('The reviewed interval must use valid inclusive video frames.')
      if (calibrationFrame < start || calibrationFrame > end) throw new Error('Include the calibration frame in the reviewed interval.')
      if (keyframes && (start !== calibrationFrame || end !== calibrationFrame)) throw new Error('Moving-camera keyframes require a separate single-frame quality review for each homography.')
      const holdouts = advanced ? parseHoldouts(jsonText) : parseHoldouts(JSON.stringify(rows.map((r, i) => {
        if (Object.values(r).some(v => !v.trim())) throw new Error(`Complete all four coordinates for holdout ${i + 1}.`)
        return { name: `holdout-${i + 1}`, pixel: [Number(r.px), Number(r.py)], field: [Number(r.fx), Number(r.fy)] }
      })))
      const body: QualityInput = { calibration_frame: calibrationFrame, start_frame: start, end_frame: end, reviewer: reviewer.trim(), notes: notes.trim(), independent, holdouts }
      abort.current?.abort(); const controller = new AbortController(); abort.current = controller; setBusy(true)
      const result = await research.saveQuality(analysisId, body, controller.signal)
      if (controller.signal.aborted) return
      onSaved(); setMessage(result.quality?.gate.passed ? 'Quality evidence saved. The quality gate passed for this calibration and reviewed interval.' : 'Evidence saved. The quality gate still blocks physical route analysis; review the reported reasons.')
    } catch (e) { if (!abort.current?.signal.aborted) setError((e as Error).message) }
    finally { if (!abort.current?.signal.aborted) setBusy(false) }
  }
  return <form onSubmit={save} className="space-y-4">
    <p className="m-0 max-w-[90ch] text-xs leading-relaxed text-mute">Use at least three independently clicked ground landmarks with known field yards. Reserve them before fitting. Points generated by the fitted homography or camera propagation are not independent holdouts. Save the fitting calibration in Film Room first.</p>
    <div className="flex flex-wrap items-end gap-4">
      <label className="space-y-1 text-2xs text-dim"><span className="block">Calibration frame</span>{keyframes ? <Select value={calibrationFrame} onChange={e => { const f = +e.target.value; setCalibrationFrame(f); setStart(f); setEnd(f) }} aria-label="Quality calibration frame">{frames.map(f => <option key={f} value={f}>{f}</option>)}</Select> : <input aria-label="Quality calibration frame" type="number" min={0} max={Math.max(0, nFrames - 1)} className={`${input} num w-24`} value={calibrationFrame} onChange={e => setCalibrationFrame(+e.target.value)} required />}</label>
      <label className="space-y-1 text-2xs text-dim"><span className="block">Reviewed first frame</span><input type="number" min={0} max={Math.max(0, nFrames - 1)} className={`${input} num w-28`} value={start} onChange={e => setStart(+e.target.value)} required /></label>
      <label className="space-y-1 text-2xs text-dim"><span className="block">Reviewed last frame</span><input type="number" min={start} max={Math.max(0, nFrames - 1)} className={`${input} num w-28`} value={end} onChange={e => setEnd(+e.target.value)} required /></label>
      <Btn type="button" variant="ghost" onClick={() => { setStart(keyframes ? calibrationFrame : app.win[0]); setEnd(keyframes ? calibrationFrame : app.win[1]) }}>Use {keyframes ? 'calibration frame' : 'play window'}</Btn>
    </div>
    {keyframes && <p className="m-0 text-xs text-warn">A keyframe review supports one frame and one homography. It cannot validate a moving-camera interval.</p>}
    <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <div className="min-w-0">
        <div className="mb-2 flex flex-wrap items-center gap-3"><Label>Independent holdout coordinates</Label><Btn type="button" variant="ghost" onClick={() => {
          if (!advanced) setJsonText(rows.every(r => Object.values(r).every(v => v.trim())) ? JSON.stringify(rows.map((r, i) => ({ name: `holdout-${i + 1}`, pixel: [+r.px, +r.py], field: [+r.fx, +r.fy] })), null, 2) : '')
          else { try { setRows(parseHoldouts(jsonText).map(r => ({ px: String(r.pixel[0]), py: String(r.pixel[1]), fx: String(r.field[0]), fy: String(r.field[1]) }))) } catch (e) { setError((e as Error).message); return } }
          setAdvanced(v => !v)
        }}>{advanced ? 'Use coordinate rows' : 'Advanced JSON'}</Btn></div>
        {advanced ? <><label className="block text-2xs text-dim">Holdout JSON<textarea aria-label="Independent holdout JSON" rows={10} className={`${input} mt-1 h-auto w-full py-2 font-mono`} value={jsonText} onChange={e => setJsonText(e.target.value)} /></label><p className="my-1 text-2xs text-dim">Array of objects with name, pixel [x, y], and field [X, Y]. No example coordinates are submitted automatically.</p></> : <>
          <div className="overflow-auto"><table className="w-full text-xs"><thead><tr><th className={heading}>#</th>{['Pixel X', 'Pixel Y', 'Field X · yd', 'Field Y · yd'].map(v => <th key={v} className={heading}>{v}</th>)}<th className={heading}><span className="sr-only">Remove</span></th></tr></thead><tbody>{rows.map((r, i) => <tr key={i}><td className="num p-1.5 text-dim">{i + 1}</td>{(['px', 'py', 'fx', 'fy'] as const).map((key, j) => <td key={key} className="p-1"><input type="number" step="any" aria-label={`Holdout ${i + 1} ${['pixel X', 'pixel Y', 'field X', 'field Y'][j]}`} className={`${input} num w-full min-w-16`} value={r[key]} onChange={e => setRows(values => values.map((v, n) => n === i ? { ...v, [key]: e.target.value } : v))} required /></td>)}<td><Btn type="button" variant="ghost" disabled={rows.length <= 3} aria-label={`Remove holdout ${i + 1}`} onClick={() => setRows(v => v.filter((_, n) => n !== i))}>×</Btn></td></tr>)}</tbody></table></div>
          <Btn type="button" variant="ghost" className="mt-2" disabled={rows.length >= 40} onClick={() => setRows(v => [...v, blankHoldout()])}>Add holdout</Btn>
        </>}
      </div>
      <div className="min-w-0">{clip && <img className="w-full border border-line bg-panel" src={api.frameUrl(clip, calibrationFrame, app.analysis?.video_info.width ?? 1280)} alt={`Reference frame ${calibrationFrame} for independent landmark review`} />}<p className="my-2 text-2xs leading-relaxed text-dim">Enter pixels at the source resolution: {app.analysis ? `${app.analysis.video_info.width} × ${app.analysis.video_info.height}` : 'see selected video'}. Field X is 0–120 yd including end zones; field Y is 0–53.33 yd from the same chosen sideline as the fitting points.</p></div>
    </div>
    <div className="grid gap-4 sm:grid-cols-[minmax(160px,.6fr)_minmax(0,1.4fr)]"><label className="text-2xs text-dim">Reviewer<input className={`${input} mt-1 block w-full`} value={reviewer} onChange={e => setReviewer(e.target.value)} maxLength={100} required /></label><label className="text-2xs text-dim">Review notes<textarea className={`${input} mt-1 block h-auto w-full py-1.5`} rows={2} maxLength={1000} value={notes} onChange={e => setNotes(e.target.value)} required /></label></div>
    <label className="flex items-start gap-2 text-xs text-mute"><input type="checkbox" className="mt-0.5 accent-accent" checked={independent} onChange={e => setIndependent(e.target.checked)} />I confirm these holdouts were measured independently, and I reviewed this camera and homography over the stated interval.</label>
    {error && <ErrorNotice>{error}</ErrorNotice>}{message && <p className="m-0 text-xs text-mute" role="status">{message}</p>}
    <div className="flex flex-wrap items-center gap-3"><Btn type="submit" variant="primary" disabled={busy || !app.calibration?.status.fitted || !independent}>{busy ? 'Saving quality evidence…' : 'Save & evaluate quality'}</Btn>{!app.calibration?.status.fitted && <span className="text-xs text-warn">Save a fitting calibration in Film Room first.</span>}</div>
  </form>
}

function LinkTracks({ analysisId, onSaved }: { analysisId: string; onSaved: () => void }) {
  const [text, setText] = useState(''), [groups, setGroups] = useState<number[][]>([]), [msg, setMsg] = useState('')
  useEffect(() => { links.get(analysisId).then(r => setGroups(r.groups)).catch(() => setGroups([])) }, [analysisId])
  const save = async (next: number[][]) => { try { setGroups((await links.put(analysisId, next)).groups); setMsg(''); onSaved() } catch (e) { setMsg((e as Error).message) } }
  const add = () => { const ids = [...new Set(text.split(/[\s,]+/).filter(Boolean).map(Number))]; if (ids.length < 2 || ids.some(v => !Number.isInteger(v) || v < 0)) { setMsg('Enter two or more track IDs.'); return } void save([...groups, ids]); setText('') }
  return <details className="border-y border-line py-2"><summary className="cursor-pointer text-xs text-mute">Fix a fragmented track · link IDs that are the same player{groups.length ? ` (${groups.length} linked)` : ''}</summary>
    <div className="mt-3 flex flex-wrap items-end gap-3"><label className="text-2xs text-dim">Track IDs, in time order<input className={`${input} num mt-1 block w-56`} value={text} placeholder="e.g. 6, 117, 585" onChange={e => setText(e.target.value)} /></label><Btn type="button" onClick={add}>Link tracks</Btn>
      {groups.map((g, i) => <span key={i} className="num flex items-center gap-2 text-xs text-mute">#{g.join(' → #')}<button type="button" className="text-dim underline" onClick={() => void save(groups.filter((_, j) => j !== i))}>undo</button></span>)}</div>
    {msg && <p className="mb-0 mt-2 text-2xs text-warn">{msg}</p>}
    <p className="mb-0 mt-2 text-2xs text-dim">Merges the listed tracker IDs into the first one. Gaps up to 0.3 s are interpolated; longer gaps stay empty. This is a manual correction, not a verified identity.</p></details>
}

function AnalyzeTab({ labels, positions, revision }: { labels: string[]; positions: string[]; revision: number }) {
  const app = useApp()
  const [direction, setDirection] = useState(''), [partial, setPartial] = useState(true)
  const [endpointEvent, setEndpointEvent] = useState<EndpointEvent>('unknown')
  const [routeLabel, setRouteLabel] = useState(''), [position, setPosition] = useState(''), [alignment, setAlignment] = useState('')
  const [qualityRevision, setQualityRevision] = useState(0)
  const [pendingKey, setPendingKey] = useState<string | null>(null)
  const [failure, setFailure] = useState<{ key: string; message: string } | null>(null)
  const [result, setResult] = useState<{ key: string; value: Inference } | null>(null)
  const abort = useRef<AbortController | null>(null)
  const quality = useResource<QualityResponse>(app.analysisId ? research.quality(app.analysisId) : null, app.rev + qualityRevision + revision)
  const track = app.selected[0]
  const [snap, endpoint] = app.win
  const signature = JSON.stringify([app.analysisId, track, snap, endpoint, direction, partial, endpointEvent, routeLabel, position, alignment, app.rev, qualityRevision, revision])
  const latestSignature = useRef(signature)
  useEffect(() => { latestSignature.current = signature; abort.current?.abort(); return () => abort.current?.abort() }, [signature])
  const busy = pendingKey === signature
  const error = failure?.key === signature ? failure.message : ''
  const q = quality.data?.quality
  const available = quality.data?.available && q?.gate.passed
  const reviewCoversWindow = !!q?.review && q.review.start_frame <= snap && q.review.end_frame >= endpoint
  const response = result?.key === signature ? result.value : null
  const validWindow = Number.isInteger(snap) && Number.isInteger(endpoint) && snap >= 0 && endpoint > snap && (!app.analysis || endpoint < app.analysis.video_info.n_frames)
  const run = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!app.analysisId || track === undefined || !direction || !validWindow) return
    setPendingKey(signature); setFailure(null); setResult(null); abort.current?.abort()
    const controller = new AbortController(); abort.current = controller
    try {
      const value = await research.infer({ analysis: app.analysisId, track, snap_frame: snap, endpoint_frame: endpoint,
        direction: Number(direction), partial, endpoint_event: endpointEvent, ...(routeLabel ? { route_label: routeLabel } : {}),
        ...(position ? { position } : {}), ...(alignment.trim() ? { alignment: alignment.trim() } : {}) }, controller.signal)
      if (!controller.signal.aborted && latestSignature.current === signature) setResult({ key: signature, value })
    } catch (e) { if (!controller.signal.aborted && latestSignature.current === signature) setFailure({ key: signature, message: (e as Error).message }) }
    finally { if (!controller.signal.aborted && latestSignature.current === signature) setPendingKey(null) }
  }
  const maxFrame = Math.max(0, (app.analysis?.video_info.n_frames ?? app.clip?.frames ?? 1) - 1)
  return <div className="space-y-5 p-4">
    <Section title="Observed movement from footage" meta="Experimental · video domain">
      <p className="mb-4 mt-0 max-w-[95ch] text-xs text-mute">Use the selected saved tracking analysis and visually confirm the player, snap, endpoint and attacking direction. Partial routes describe visible movement; the intended play call remains unknown.</p>
      {!app.analysisId ? <Empty title="No tracking analysis selected">Choose footage and run or select a saved analysis in Film Room.</Empty> : <form onSubmit={run} className="space-y-3">
        <div className="flex flex-wrap items-end gap-4">
          <label className="text-2xs text-dim">Saved analysis<Select className="mt-1 block max-w-72" value={app.analysisId} onChange={e => app.setAnalysisId(e.target.value)}>{app.analyses.map(a => <option key={a.id} value={a.id}>{a.id}</option>)}</Select></label>
          <label className="text-2xs text-dim">Track ID<Select className="mt-1 block" value={track ?? ''} onChange={e => app.setSelected(e.target.value === '' ? [] : [Number(e.target.value)])}><option value="">Select track</option>{track !== undefined && !app.tracks?.some(t => t.id === track) && <option value={track}>#{track} · current selection</option>}{app.tracks?.map(t => <option key={t.id} value={t.id}>#{t.id} · {t.frames} frames</option>)}</Select></label>
          <label className="text-2xs text-dim">Snap frame<input className={`${input} num mt-1 block w-28`} type="number" min={0} max={maxFrame} value={snap} onChange={e => app.setWin([Number(e.target.value), endpoint])} required /></label>
          <label className="text-2xs text-dim">Endpoint frame<input className={`${input} num mt-1 block w-28`} type="number" min={snap + 1} max={maxFrame} value={endpoint} onChange={e => app.setWin([snap, Number(e.target.value)])} required /></label>
          <label className="text-2xs text-dim">Reviewed endpoint event<Select className="mt-1 block" value={endpointEvent} onChange={e => setEndpointEvent(e.target.value as EndpointEvent)}><option value="unknown">Unknown / not reviewed</option><option value="pass_release">Pass release</option><option value="time_cap">4.6-second time cap</option><option value="route_end">Observed route end</option></Select></label>
          <label className="text-2xs text-dim">Reviewed attacking direction<Select value={direction} className="mt-1 block" onChange={e => setDirection(e.target.value)} required><option value="">Choose direction</option><option value="1">Toward +field X</option><option value="-1">Toward −field X</option></Select></label>
        </div>
        <div className="flex flex-wrap items-center gap-4"><label className="flex items-center gap-2 text-xs text-mute"><input className="accent-accent" type="checkbox" checked={partial} onChange={e => setPartial(e.target.checked)} />Partial observed route</label><span className="text-2xs text-dim">Track IDs are not verified NFL player identities.</span></div>
        <p className="m-0 max-w-[95ch] text-2xs leading-relaxed text-dim">Training uses the full observed snap-to-pass-release window or a 4.6-second cap. Partial or unmatched endpoints return uncertain rankings; their confidence is not validated. A reviewed endpoint does not validate camera-domain confidence.</p>
        <details className="border-y border-line py-2"><summary className="cursor-pointer text-xs text-mute">Optional reviewed route label and comparison filters</summary><div className="mt-3 flex flex-wrap gap-4">
          <label className="text-2xs text-dim">Analyst route label<Select className="mt-1 block" value={routeLabel} onChange={e => setRouteLabel(e.target.value)}><option value="">Use reliable model label only</option>{labels.filter(v => v !== 'UNLABELED').map(v => <option key={v} value={v}>{labelName(v)}</option>)}</Select></label>
          <label className="text-2xs text-dim">Position<Select className="mt-1 block" value={position} onChange={e => setPosition(e.target.value)}><option value="">Any position</option>{positions.map(v => <option key={v}>{v}</option>)}</Select></label>
          <label className="text-2xs text-dim">Alignment<input className={`${input} mt-1 block`} value={alignment} onChange={e => setAlignment(e.target.value)} /></label>
        </div><p className="mb-0 mt-2 text-2xs text-dim">An analyst label enables historical comparisons. It does not turn a model prediction into a source label.</p></details>
        {!validWindow && <ErrorNotice>Choose an endpoint after snap, within this video’s frame range.</ErrorNotice>}
        {!(available && reviewCoversWindow) && <p className="m-0 border-l-2 border-warn bg-panel px-3 py-2 text-xs text-mute">Approximate mode: results use the landmarks saved in Film Room. The calibration is not independently validated, so yard distances, speeds and separations are estimates, and route rankings stay uncertain.</p>}
        <LinkTracks analysisId={app.analysisId} onSaved={() => app.bump()} />
        <Btn type="submit" variant="primary" disabled={busy || quality.loading || track === undefined || !direction || !validWindow}>{busy ? 'Analyzing observed route…' : 'Analyze selected track'}</Btn>
      </form>}
    </Section>
    {app.analysisId && <Section title="Calibration quality" meta={quality.loading ? 'Checking stored review…' : available ? 'Gate passed' : 'Physical measurements blocked'}>
      {quality.loading ? <Loading text="Checking saved calibration quality…" /> : quality.error ? <ErrorNotice>{quality.error}</ErrorNotice> : !available ? <div className="border-l-2 border-warn bg-panel px-3 py-3"><Tag tone="warn">Independent validation required</Tag><p className="mb-0 mt-2 text-xs text-mute">A fitted homography alone does not support physical route analysis. Save independent holdouts and a reviewed camera interval below.</p>{q?.gate.reasons.length ? <ul className="mb-0 mt-2 space-y-1 pl-4 text-xs text-mute">{q.gate.reasons.map(reason => <li key={reason}>{REASONS[reason] ?? reason.replaceAll('_', ' ')}</li>)}</ul> : null}</div> : <div className="flex flex-wrap gap-x-6 gap-y-2 py-1"><Tag tone="ok">Independent holdout gate passed</Tag><Stat label="Holdouts" value={count(q?.holdout_error_yd.count)} /><Stat label="Holdout RMSE" value={number(q?.holdout_error_yd.rmse, 3)} unit="yd" /><Stat label="Max error" value={number(q?.holdout_error_yd.max, 3)} unit="yd" /><Stat label="Reviewed frames" value={q?.review ? `${q.review.start_frame}–${q.review.end_frame}` : '—'} /></div>}
      {q && <p className="my-2 text-2xs text-dim">Fit residual {number(q.fit_residual_yd.mean, 3)} yd is an in-sample diagnostic, not accuracy. Fitting hull: {percent(q.geometry.image_hull_fraction)} of image, {number(q.geometry.field_hull_area_yd2)} yd². Conditional pixel sensitivity omits total calibration and footpoint error.</p>}
      <details className="mt-3 border-t border-line pt-3" open={!available}><summary className="cursor-pointer text-xs font-medium">{available ? 'Review or replace quality evidence' : 'Enter independent validation evidence'}</summary><div className="mt-4"><QualityForm key={`${app.analysisId}:${app.rev}`} analysisId={app.analysisId} onSaved={() => setQualityRevision(n => n + 1)} /></div></details>
    </Section>}
    {error && <ErrorNotice>{error}</ErrorNotice>}
    {busy && <Loading text="Projecting reviewed observations and comparing stored trajectories…" />}
    {response && <InferenceResult result={response} />}
  </div>
}

function InferenceResult({ result }: { result: Inference }) {
  const classification = result.classification
  const rankingsOnly = result.partial === true || classification?.partial_confidence_validated === false
  if (!result.available) return <Empty title={result.calibration_required ? 'Calibration review blocks analysis' : 'No reliable route result'}>{result.reason ?? 'The requested observed segment could not be analyzed.'}</Empty>
  return <div className="space-y-5">
    <Section title="Observed route result" meta={result.partial ? 'Partial segment' : 'Selected segment'}>
      <div className="mb-3 flex flex-wrap items-baseline gap-4"><Tag tone="warn">{rankingsOnly ? 'Rankings only · confidence unvalidated' : 'Experimental video estimate'}</Tag><Stat label="Model label" value={labelName(classification?.label ?? 'UNKNOWN')} /><Stat label="Model score" value={percent(classification?.confidence)} /><Stat label="Rejected observations" value={count(result.rejected)} /><Stat label="Max local sensitivity" value={number(result.max_local_sigma_yd, 3)} unit="yd" /></div>
      {result.calibration_status === 'approximate_unvalidated' && <p className="my-2 text-xs text-warn"><Tag tone="warn">Approximate calibration</Tag> {result.warnings?.join(' ')}</p>}
      {classification?.reason && <p className="my-2 text-xs text-warn">{classification.reason}</p>}
      {classification?.predictions?.length ? <div className="mb-3 flex flex-wrap gap-4 text-xs text-mute">{classification.predictions.map(p => <span className="num" key={p.label}>{labelName(p.label)} · {percent(p.confidence)}</span>)}</div> : null}
      {result.trajectory && <RoutePlot points={result.trajectory} breaks={result.breaks} title="Observed calibrated video trajectory" />}
      <p className="mb-0 mt-3 max-w-[95ch] text-xs leading-relaxed text-warn">{result.warning} {classification?.warning}</p>
    </Section>
    <div className="grid gap-5 xl:grid-cols-2">{result.metrics && <Section title="Measured segment features"><FeatureTable features={result.metrics} /></Section>}<Section title="Detected breaks"><BreakTable breaks={result.breaks ?? []} /></Section></div>
    <Section title="Nearest stored trajectories" meta="DTW distance · not a route quality score">
      {!result.historical.length ? <Empty title="No historical comparison available">A reliable model label or an explicitly reviewed analyst label is required, together with matching source trajectories.</Empty> : <div className="overflow-auto"><table className="w-full text-xs"><thead><tr>{['Route', 'Source nflId', 'Game / play', 'Position', 'Distance · yd'].map(v => <th className={heading} key={v}>{v}</th>)}</tr></thead><tbody>{result.historical.map(r => <tr key={r.id}><td className={cell}>{labelName(r.label)}</td><td className={`${cell} num`}>{r.nflId}</td><td className={`${cell} num`}>{r.gameId} / {r.playId}</td><td className={cell}>{r.position ?? '—'}</td><td className={`${cell} num`}>{number(r.dtw_distance_yd, 3)}</td></tr>)}</tbody></table></div>}
    </Section>
    {result.cohort && <Section title="Source-labeled cohort variation"><CohortPanel cohort={result.cohort} /></Section>}
  </div>
}

const modelName = (name: string) => ({ feature_template: 'Feature template', dtw: 'DTW neighbors', random_forest_depth8: 'Random forest · depth 8', random_forest: 'Random forest', gru: 'GRU sequence model' })[name] ?? name.replaceAll('_', ' ')

function ConfusionTable({ score, classes }: { score: Score; classes: string[] }) {
  if (!score.confusion_matrix?.length) return <Empty title="No saved confusion matrix">This evaluation artifact does not contain class-level prediction counts.</Empty>
  return <div className="overflow-auto"><table className="w-full text-xs"><caption className="mb-2 text-left text-2xs text-dim">Rows: actual source label. Columns: predicted label. Values are test-route counts.</caption><thead><tr><th className={heading}>Actual / predicted</th>{classes.map(c => <th className={`${heading} text-right`} key={c}>{labelName(c)}</th>)}</tr></thead><tbody>{score.confusion_matrix.map((row, i) => <tr key={classes[i] ?? i}><th scope="row" className={`${cell} text-left font-normal text-mute`}>{labelName(classes[i])}</th>{row.map((v, j) => <td className={cn(cell, 'num text-right', i === j && 'bg-accent-soft text-fg')} key={j}>{count(v)}</td>)}</tr>)}</tbody></table></div>
}

function EvaluationReport({ report }: { report: ModelReport }) {
  const models = Object.keys(report.test ?? {})
  const [chosen, setChosen] = useState(report.selected)
  const current = models.includes(chosen) ? chosen : models[0]
  const score = report.test?.[current]
  return <div className="space-y-5">
    <div className="flex flex-wrap gap-x-6 gap-y-2 border-y border-line py-3"><Stat label="Selected on validation" value={modelName(report.selected)} /><Stat label="Train" value={count(report.counts?.train)} /><Stat label="Validation" value={count(report.counts?.validation)} /><Stat label="Test" value={count(report.counts?.test)} /><Stat label="Classes" value={count(report.classes.length)} /></div>
    <Section title="Saved model comparison" meta="Whole-game split · test artifacts">
      {!models.length ? <Empty title="No test metrics saved">The model artifact is present, but its test comparison is unavailable.</Empty> : <div className="overflow-auto"><table className="w-full text-xs"><thead><tr>{['Model', 'Validation macro F1', 'Test macro F1', 'Weighted F1', 'Accuracy', 'Latency · ms/route'].map(v => <th key={v} className={heading}>{v}</th>)}</tr></thead><tbody>{models.map(name => {
        const s = report.test[name]
        return <tr className={current === name ? 'bg-panel' : ''} key={name}><td className={cell}><button className="text-left hover:text-accent" onClick={() => setChosen(name)} aria-pressed={current === name}>{modelName(name)}</button>{name === report.selected && <span className="ml-2 text-2xs text-accent">Selected</span>}</td>{[report.validation?.[name]?.macro_f1, s.macro_f1, s.weighted_f1, s.accuracy, s.latency_ms_per_route].map((v, i) => <td key={i} className={`${cell} num`}>{i === 3 ? percent(v, 2) : i === 4 ? latency(v) : number(v, 4)}</td>)}</tr>
      })}</tbody></table></div>}
      <p className="mb-0 mt-2 text-2xs text-dim">Selection uses validation games. Test metrics and measured latency are displayed as stored; no missing score is filled in. Tracking-chip performance does not validate camera-derived recognition.</p>
    </Section>
    {score && <Section title={`Confusion matrix · ${modelName(current)}`} right={<Select aria-label="Confusion matrix model" value={current} onChange={e => setChosen(e.target.value)}>{models.map(m => <option key={m} value={m}>{modelName(m)}</option>)}</Select>}>
      <ConfusionTable score={score} classes={report.classes} />
      <div className="mt-3 flex flex-wrap gap-x-6 gap-y-2"><Stat label="Acceptance" value={percent(score.acceptance_rate)} /><Stat label="Accepted accuracy" value={percent(score.accepted_accuracy)} /><Stat label="Calibration ECE" value={number(score.ece, 3)} /><Stat label="Rejection threshold" value={number(score.threshold, 3)} /></div>
    </Section>}
    {(['partial', 'robustness'] as const).map(key => report[key] && Object.keys(report[key]).length ? <Section key={key} title={key === 'partial' ? 'Partial-route diagnostics' : 'Corruption diagnostics'}><div className="overflow-auto"><table className="w-full text-xs"><thead><tr>{['Condition', 'Macro F1', 'Accuracy', 'Routes'].map(v => <th key={v} className={heading}>{v}</th>)}</tr></thead><tbody>{Object.entries(report[key]!).map(([name, s]) => <tr key={name}><td className={cell}>{name.replaceAll('_', ' ')}</td><td className={`${cell} num`}>{number(s.macro_f1, 4)}</td><td className={`${cell} num`}>{number(s.accuracy, 3)}</td><td className={`${cell} num`}>{count(s.n)}</td></tr>)}</tbody></table></div>{key === 'partial' && <p className="mb-0 mt-2 text-xs leading-relaxed text-warn">Early partial-route generalization is limited; compare each prefix result with the full-segment test score above. Playing or scrubbing a stored path does not establish reliable progressive recognition.</p>}</Section> : null)}
    <Section title="External-season validation">{report.external_season ? <div className="flex flex-wrap gap-6"><Stat label="Routes" value={count(report.external_season.n)} /><Stat label="Macro F1" value={number(report.external_season.macro_f1, 3)} /><Stat label="Accuracy" value={percent(report.external_season.accuracy)} /></div> : <Empty title="No external-season result saved">This report does not establish performance on an independent season.</Empty>}</Section>
    {report.games && <details className="border-t border-line pt-3"><summary className="cursor-pointer text-xs text-mute">Split provenance</summary><div className="mt-3 space-y-2 text-2xs text-dim">{Object.entries(report.games).map(([name, games]) => <p className="m-0 break-words" key={name}><b className="font-medium text-mute">{name}: </b><span className="num">{games.join(', ')}</span></p>)}{report.source_sha256 && <p className="m-0 break-all">Source SHA-256: <span className="font-mono">{report.source_sha256}</span></p>}</div></details>}
    {report.limitations?.length ? <Section title="Evaluation limits"><ul className="m-0 space-y-2 pl-4 text-xs leading-relaxed text-mute">{report.limitations.map(v => <li key={v}>{v}</li>)}</ul></Section> : null}
  </div>
}

function ResultsTab({ status }: { status: ResearchStatus | null }) {
  const additional = status?.additional_week
  return <div className="space-y-5 p-4">
    <Section title="Prepared source datasets" meta="Counts from preparation artifacts">
      {!status?.datasets.length ? <Empty title="No dataset preparation report">Prepare authorized tracking data, then refresh this page.</Empty> : <div className="overflow-auto"><table className="w-full text-xs"><thead><tr>{['Dataset', 'Raw rows', 'Canonical rows', 'Trajectories', 'Source-labeled', 'Games'].map(v => <th className={heading} key={v}>{v}</th>)}</tr></thead><tbody>{status.datasets.map(d => <tr key={d.dataset}><th scope="row" className={`${cell} text-left font-medium`}>{d.dataset}</th>{[d.raw_rows, d.canonical_rows, d.trajectories, d.labeled_trajectories, d.games].map((v, i) => <td className={`${cell} num`} key={i}>{count(v)}</td>)}</tr>)}</tbody></table></div>}
      {status?.datasets.map(d => d.label_prerequisite ? <p className="mb-0 mt-3 text-xs text-warn" key={d.dataset}>{d.dataset}: {d.label_prerequisite}</p> : null)}
    </Section>
    <Section title="Source label distribution"><div className="space-y-3">{status?.datasets.map(d => <div key={d.dataset}><h3 className="mb-2 mt-0 text-xs font-medium">{d.dataset}</h3>{d.class_distribution && Object.keys(d.class_distribution).length ? <div className="flex flex-wrap gap-x-5 gap-y-2">{Object.entries(d.class_distribution).map(([label, n]) => <Stat key={label} label={labelName(label)} value={count(n)} />)}</div> : <p className="m-0 text-xs text-dim">No source labels stored for this dataset. Shapes are not converted into labels.</p>}</div>)}</div></Section>
    <Section title="Additional-week evaluation" meta="Frozen checkpoint">
      {additional ? <div className="space-y-3"><div className="overflow-auto"><table className="w-full text-xs"><thead><tr>{['Model', 'Season', 'Routes', 'Games', 'Accuracy', 'Macro F1', 'Weighted F1'].map(v => <th className={heading} key={v}>{v}</th>)}</tr></thead><tbody><tr><th scope="row" className={`${cell} text-left font-medium`}>{modelName(additional.selected)}</th><td className={`${cell} num`}>{additional.seasons.join(', ') || '—'}</td><td className={`${cell} num`}>{count(additional.metrics.n)}</td><td className={`${cell} num`}>{count(additional.games)}</td><td className={`${cell} num`}>{percent(additional.metrics.accuracy, 2)}</td><td className={`${cell} num`}>{number(additional.metrics.macro_f1, 4)}</td><td className={`${cell} num`}>{number(additional.metrics.weighted_f1, 4)}</td></tr></tbody></table></div>
        <p className="m-0 break-words text-2xs text-dim">Source: {additional.dataset} · Unseen-label exclusions: {count(additional.excluded_unseen_labels)}.</p>
        <p className="m-0 max-w-[95ch] text-xs leading-relaxed text-mute">{additional.limitations}</p>
      </div> : <Empty title="No additional-week result saved">This summary appears when the API provides a stored evaluation of the frozen model on an additional week.</Empty>}
    </Section>
    {status?.model ? <EvaluationReport report={status.model} /> : <Empty title="No trained route evaluation available">Model comparison, macro F1, latency and confusion counts appear only after a real training run saves its evaluation artifact. Prepared data alone does not establish model performance.</Empty>}
    {status?.limitations.length ? <Section title="Research limitations"><ul className="m-0 space-y-2 pl-4 text-xs text-mute">{status.limitations.map(v => <li key={v}>{v}</li>)}</ul></Section> : null}
  </div>
}

export default function RouteResearch() {
  const app = useApp()
  const id = useId()
  const [tab, setTab] = useState<'library' | 'analyze' | 'results' | 'demo'>('demo')
  const [revision, setRevision] = useState(0)
  const status = useResource<ResearchStatus>('/api/routes/status', revision)
  const metadata = useResource<LibraryResponse>(tab === 'analyze' ? '/api/routes/library?limit=1' : null, revision)
  const tabs = [{ id: 'demo', label: 'Demo play' }, { id: 'library', label: 'NFL library' }, { id: 'analyze', label: 'Analyze footage' }, { id: 'results', label: 'Research results' }] as const
  const statusMessage = status.loading ? 'Reading stored research artifacts…' : status.data
    ? `${status.data.datasets.length} prepared ${status.data.datasets.length === 1 ? 'dataset' : 'datasets'} · ${status.data.trained ? 'evaluation installed' : 'no model evaluation saved'}` : 'Research status unavailable'
  return <div className="flex h-full min-h-0 flex-col">
    <header className="flex min-h-11 shrink-0 flex-wrap items-center gap-x-4 gap-y-2 border-b border-line px-4 py-2"><h1 className="m-0 text-sm font-semibold">Route Lab</h1><span className="text-2xs text-dim" aria-live="polite">{statusMessage}</span><Btn className="ml-auto" onClick={() => setRevision(n => n + 1)} disabled={status.loading}>Refresh data</Btn></header>
    <div className="flex shrink-0 gap-5 border-b border-line px-4" role="tablist" aria-label="Route Lab sections">{tabs.map((item, index) => <button key={item.id} id={`${id}-${item.id}-tab`} aria-controls={`${id}-${item.id}-panel`} role="tab" tabIndex={tab === item.id ? 0 : -1} aria-selected={tab === item.id} className={cn('border-b-2 py-2.5 text-xs font-medium', tab === item.id ? 'border-accent text-fg' : 'border-transparent text-dim hover:text-fg')} onClick={() => setTab(item.id)} onKeyDown={e => {
      const next = e.key === 'ArrowRight' ? (index + 1) % tabs.length : e.key === 'ArrowLeft' ? (index + tabs.length - 1) % tabs.length : e.key === 'Home' ? 0 : e.key === 'End' ? tabs.length - 1 : null
      if (next !== null) { e.preventDefault(); setTab(tabs[next].id); document.getElementById(`${id}-${tabs[next].id}-tab`)?.focus() }
    }}>{item.label}</button>)}</div>
    {status.error && <div className="shrink-0 px-4 pt-3"><ErrorNotice>{status.error}</ErrorNotice></div>}
    <div id={`${id}-${tab}-panel`} role="tabpanel" aria-labelledby={`${id}-${tab}-tab`} className="min-h-0 flex-1 overflow-auto" tabIndex={0}>
      {tab === 'demo' ? <div className="p-4"><RouteDemo /></div> : tab === 'library' ? <LibraryTab revision={revision} labels={metadata.data?.labels ?? []} positions={metadata.data?.positions ?? []} /> : tab === 'analyze' ? <AnalyzeTab key={app.analysisId ?? 'no-analysis'} revision={revision} labels={metadata.data?.labels ?? []} positions={metadata.data?.positions ?? []} /> : status.loading ? <div className="p-4"><Loading /></div> : <ResultsTab status={status.data} />}
    </div>
  </div>
}

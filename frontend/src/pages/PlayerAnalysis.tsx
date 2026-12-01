import { useMemo, useState } from 'react'
import { api, type TrackRow } from '../lib/api'
import { cn, fmt, signed, TEAM_NAME, teamVar } from '../lib/format'
import { useFetch } from '../lib/hooks'
import { useApp } from '../state/AppContext'
import { LineChart } from '../components/charts'
import { FieldView, fieldRange } from '../components/FieldView'
import { Btn, Empty, Label, Segmented, Select, Stat, Tag } from '../components/ui'

type Key = 'id' | 'team' | 'frames' | 'first' | 'depth_yd' | 'max_speed_yps' | 'min_sep_yd'
const TEAM_OPTS = [{ v: 0, l: 'A' }, { v: 1, l: 'B' }, { v: -1, l: 'Ignore' }]

export default function PlayerAnalysis() {
  const a = useApp()
  const [team, setTeam] = useState<'all' | '0' | '1'>('all')
  const [role, setRole] = useState<'all' | 'offense' | 'defense'>('all')
  const [q, setQ] = useState('')
  const [minF, setMinF] = useState(10)
  const [sort, setSort] = useState<{ k: Key; dir: 1 | -1 }>({ k: 'frames', dir: -1 })
  const [shortN, setShortN] = useState(15)
  const [err, setErr] = useState<string | null>(null)
  const [f0, f1] = a.win
  const calibrated = !!a.frames?.calibrated
  const rowsAll = a.tracks ?? []

  const rows = useMemo(() => {
    const r = rowsAll.filter((t) => t.frames >= minF && (team === 'all' || String(t.team) === team) && (role === 'all' || t.role === role) && (!q || String(t.id).includes(q.replace('#', ''))))
    const val = (t: TrackRow) => (sort.k === 'id' ? t.id : sort.k === 'team' ? t.team : sort.k === 'frames' ? t.frames : sort.k === 'first' ? t.first : t[sort.k])
    return [...r].sort((x, y) => { const A = val(x), B = val(y); if (A === null) return 1; if (B === null) return -1; return (A - B) * sort.dir })
  }, [rowsAll, team, role, q, minF, sort])
  const sel = a.selected[0]
  const selRow = rowsAll.find((t) => t.id === sel)
  const recv = useFetch(a.analysisId && calibrated && sel !== undefined && selRow && selRow.team >= 0 ? () => api.receiver(a.analysisId!, sel, f0, f1) : null, `${a.analysisId}:${sel}:${f0}:${f1}:${a.rev}`)

  const th = (k: Key, label: string, num = false) => (
    <th className={cn('sticky top-0 z-10 cursor-pointer select-none border-b border-line bg-bg px-2 py-1.5 text-left text-2xs font-medium text-dim hover:text-fg', num && 'text-right')} onClick={() => setSort((s) => ({ k, dir: s.k === k ? (-s.dir as 1 | -1) : -1 }))} aria-sort={sort.k === k ? (sort.dir === 1 ? 'ascending' : 'descending') : 'none'}>
      {label}{sort.k === k && <span className="ml-0.5">{sort.dir === 1 ? '↑' : '↓'}</span>}
    </th>)

  const saveTeams = async (changes: Record<number, number>) => {
    if (!a.analysisId) return
    setErr(null)
    const next: Record<number, number> = {}
    for (const t of rowsAll) { const v = changes[t.id] ?? t.team; if (v !== t.auto_team) next[t.id] = v }
    try { await api.putTeams(a.analysisId, next); a.bump() } catch (e) { setErr((e as Error).message) }
  }
  const setRoles = async (p: { offense_team?: number; direction?: number }) => { if (a.analysisId) { await api.putSettings(a.analysisId, p); a.bump() } }
  const st = a.analysis?.settings

  if (!a.analysisId) return <div className="p-6"><Empty title="No tracking results">Choose a detector and tracker in the toolbar and press Run.</Empty></div>

  const m = recv.data?.metrics
  const route = recv.data ? { id: sel!, pts: recv.data.path.map((p) => [p[1], p[2]] as [number, number]) } : null
  const xr: [number, number] = route ? (() => { const xs = route.pts.map((p) => p[0]); const lo = Math.min(...xs) - 6, hi = Math.max(...xs) + 6; const mid = (lo + hi) / 2; const span = Math.max(30, hi - lo); return [Math.max(0, mid - span / 2), Math.min(120, mid + span / 2)] as [number, number] })() : fieldRange(a.frames?.frames, f0, f1)
  const last = route?.pts[route.pts.length - 1]

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex h-11 shrink-0 items-center gap-4 border-b border-line px-3">
        <h2 className="m-0 whitespace-nowrap text-sm font-semibold">Player Analysis</h2>
        <Tag tone="bad" title="Routes, speeds and separation are estimates: they inherit tracking, team and calibration errors">Experimental</Tag>
        <div className="ml-auto flex items-center gap-4">
          {st && <div className="flex items-center gap-1.5"><Label>Offense is</Label><Segmented small value={String(st.offense_team)} onChange={(v) => setRoles({ offense_team: Number(v) })} options={[{ id: '0', label: 'Team A' }, { id: '1', label: 'Team B' }]} />
            <Label>attacking</Label><Segmented small value={String(st.direction)} onChange={(v) => setRoles({ direction: Number(v) })} options={[{ id: '1', label: '+X' }, { id: '-1', label: '−X' }]} /></div>}
          <div className="flex items-center gap-1.5"><Label>Play window (frames)</Label>
            <input type="number" value={f0} min={0} onChange={(e) => a.setWin([Math.max(0, Number(e.target.value)), f1])} className="num h-6 w-14 rounded-sm border border-line2 bg-bg px-1 text-xs" aria-label="Window start" /><span className="text-dim">to</span>
            <input type="number" value={f1} onChange={(e) => a.setWin([f0, Math.max(f0 + 5, Number(e.target.value))])} className="num h-6 w-14 rounded-sm border border-line2 bg-bg px-1 text-xs" aria-label="Window end" /></div>
        </div>
      </div>

      <div className="flex min-h-0 flex-1">
        <div className="flex min-w-0 flex-[1.25] flex-col border-r border-line">
          <div className="flex h-9 shrink-0 items-center gap-4 border-b border-line px-3">
            <div className="flex items-center gap-1.5"><Label>Team</Label><Segmented small value={team} onChange={setTeam} options={[{ id: 'all', label: 'All' }, { id: '0', label: 'A' }, { id: '1', label: 'B' }]} /></div>
            <div className="flex items-center gap-1.5"><Label>Role</Label><Segmented small value={role} onChange={setRole} options={[{ id: 'all', label: 'All' }, { id: 'offense', label: 'Offense' }, { id: 'defense', label: 'Defense' }]} /></div>
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Track #" aria-label="Find track" className="num h-6 w-20 rounded-sm border border-line2 bg-bg px-2 text-xs outline-none placeholder:text-dim focus-visible:border-accent" />
            <label className="flex items-center gap-1.5 text-2xs text-dim">Min frames<input type="number" min={1} value={minF} onChange={(e) => setMinF(Math.max(1, Number(e.target.value)))} className="num h-6 w-14 rounded-sm border border-line2 bg-bg px-1 text-xs text-fg" /></label>
          </div>
          <div className="min-h-0 flex-1 overflow-auto">
            <table className="w-full border-separate border-spacing-0 text-xs">
              <thead><tr><th className="sticky top-0 z-10 w-8 border-b border-line bg-bg" />{th('id', '#')}{th('team', 'Team')}<th className="sticky top-0 z-10 border-b border-line bg-bg px-2 py-1.5 text-left text-2xs font-medium text-dim">Role</th>{th('frames', 'Frames', true)}{th('first', 'First', true)}{th('depth_yd', 'Depth yd', true)}{th('max_speed_yps', 'Max yd/s', true)}{th('min_sep_yd', 'Min sep yd', true)}</tr></thead>
              <tbody>
                {rows.map((t) => {
                  const on = a.selected.includes(t.id)
                  return (
                    <tr key={t.id} onClick={(e) => a.toggleSelect(t.id, e.shiftKey || e.metaKey)} className={cn('cursor-pointer', on ? 'bg-accent-soft' : 'hover:bg-panel')} aria-selected={on}>
                      <td className="h-7 border-b border-line/60 pl-3"><i className="block size-3 rounded-[2px] border border-white/15" style={{ background: t.color ?? 'transparent' }} title={t.color ? `Jersey colour ${t.color}` : 'No colour estimate (track under 10 frames)'} /></td>
                      <td className="num border-b border-line/60 px-2 font-medium">{t.id}</td>
                      <td className="border-b border-line/60 px-2" onClick={(e) => e.stopPropagation()}>
                        <span className="inline-flex items-center gap-1.5"><i className="inline-block size-2 rounded-full" style={{ background: teamVar(t.team) }} />
                          <select aria-label={`Team for track ${t.id}`} value={t.team} onChange={(e) => saveTeams({ [t.id]: Number(e.target.value) })} className={cn('h-5 cursor-pointer rounded-sm border border-transparent bg-transparent px-0.5 text-xs hover:border-line2', t.overridden ? 'text-warn' : 'text-fg')} title={t.overridden ? `Corrected by hand (auto: ${TEAM_NAME[t.auto_team]})` : 'Automatic'}>
                            {TEAM_OPTS.map((o) => <option key={o.v} value={o.v}>{o.l}</option>)}</select></span>
                      </td>
                      <td className="border-b border-line/60 px-2 text-mute">{t.role ?? '–'}</td>
                      <td className="num border-b border-line/60 px-2 text-right">{t.frames}</td>
                      <td className="num border-b border-line/60 px-2 text-right text-mute">{t.first}</td>
                      <td className="num border-b border-line/60 px-2 text-right">{signed(t.depth_yd)}</td>
                      <td className={cn('num border-b border-line/60 px-2 text-right', (t.max_speed_yps ?? 0) > 12 && 'text-bad')} title={(t.max_speed_yps ?? 0) > 12 ? 'Above plausible human speed: tracking or calibration error' : undefined}>{fmt(t.max_speed_yps)}</td>
                      <td className="num border-b border-line/60 px-2 text-right">{fmt(t.min_sep_yd)}</td>
                    </tr>)
                })}
              </tbody>
            </table>
            {!rows.length && <div className="p-4"><Empty title="No tracks match">Lower the minimum frames or clear a filter.</Empty></div>}
          </div>
          <div className="flex h-9 shrink-0 items-center gap-3 border-t border-line px-3 text-2xs text-dim">
            <span className="num">{rows.length} of {rowsAll.length} tracks</span>
            {!calibrated && <span className="text-warn">Depth, speed and separation need a calibrated field (Film Room → Settings → Calibrate).</span>}
            {err && <span className="text-bad">{err}</span>}
            <div className="ml-auto flex items-center gap-2"><span>Ignore tracks under</span><input type="number" min={1} value={shortN} onChange={(e) => setShortN(Math.max(1, Number(e.target.value)))} className="num h-6 w-12 rounded-sm border border-line2 bg-bg px-1 text-xs text-fg" aria-label="Frames" /><span>frames</span>
              <Btn onClick={() => saveTeams(Object.fromEntries(rowsAll.filter((t) => t.frames < shortN).map((t) => [t.id, -1])))}>Apply</Btn>
              <Btn variant="ghost" onClick={() => a.analysisId && api.putTeams(a.analysisId, {}).then(a.bump)} disabled={!rowsAll.some((t) => t.overridden)}>Reset corrections</Btn></div>
          </div>
        </div>

        <div className="flex min-w-0 flex-1 flex-col gap-3 overflow-y-auto p-3">
          {!selRow ? <Empty title="Select a player">Click a row to see the route, separation over time and speed.</Empty> : (
            <>
              <div className="flex flex-wrap items-baseline gap-x-5 gap-y-1">
                <span className="flex items-center gap-2 text-sm font-semibold"><i className="inline-block size-2.5 rounded-full" style={{ background: teamVar(selRow.team) }} /><span className="num">#{selRow.id}</span></span>
                <span className="text-xs text-mute">Team {TEAM_NAME[selRow.team]} · {selRow.role ?? 'ignored'} · {selRow.frames} frames</span>
                {a.selected.length > 1 && <span className="text-2xs text-dim">showing first of {a.selected.length} selected</span>}
              </div>
              {!calibrated ? <Empty title="Field not calibrated">Routes and separation are measured in yards, so they need at least four landmarks.</Empty>
                : selRow.team < 0 ? <Empty title="Ignored track">Assign this track to a team to analyse it.</Empty>
                : recv.error ? <Empty title="Not enough data in the play window">{recv.error.includes('observations') ? `This track has too few positions between frames ${f0} and ${f1} (it spans ${selRow.first} to ${selRow.last}). Move the play window over it.` : recv.error}</Empty> : m && (
                  <>
                    <div className="flex flex-wrap gap-x-5 gap-y-1.5 border-y border-line py-2">
                      <Stat label="Depth" value={signed(m.route_depth_yd)} unit="yd" /><Stat label="Lateral" value={signed(m.lateral_yd)} unit="yd" /><Stat label="Path" value={fmt(m.path_length_yd)} unit="yd" />
                      <Stat label="Avg speed" value={fmt(m.avg_speed_yps)} unit="yd/s" /><Stat label="Max speed" value={fmt(m.max_speed_yps)} unit="yd/s" tone={m.max_speed_yps > 12 ? 'bad' : undefined} />
                      <Stat label="Min sep" value={fmt(m.min_sep_yd)} unit="yd" /><Stat label="Avg sep" value={fmt(m.mean_sep_yd)} unit="yd" /><Stat label="End sep" value={fmt(m.end_sep_yd)} unit="yd" />
                    </div>
                    {m.implausible_speed_frames > 0 && <p className="m-0 text-xs text-bad">{m.implausible_speed_frames} frame steps exceed 12 yd/s: tracking jumps or calibration error. Treat speeds as unreliable.</p>}
                    <div><Label>Route, top-down (start ring to end dot)</Label>
                      <div className="mt-1 aspect-[1.9] overflow-hidden rounded-md border border-line bg-panel">
                        <FieldView dots={last ? [{ id: selRow.id, x: last[0], y: last[1], team: selRow.team }] : []} selected={[selRow.id]} trails={route ? [route] : []} xRange={xr} markEnds /></div></div>
                    <div><Label>Separation from nearest opponent (yd)</Label><LineChart x={recv.data!.separation.map((s) => s[0] / recv.data!.fps)} y={recv.data!.separation.map((s) => s[1])} height={118} fill xLabel="s" yLabel="yd" /></div>
                    <div><Label>Speed (yd/s)</Label><LineChart x={recv.data!.speed.map((s) => s[0] / recv.data!.fps)} y={recv.data!.speed.map((s) => s[1])} height={118} color="var(--color-measured)" refLine={{ y: 12, label: '12 yd/s' }} xLabel="s" yLabel="yd/s" /></div>
                    <p className="m-0 text-2xs leading-snug text-dim">Estimates inherit tracking fragmentation, team errors and calibration error; separation is to the nearest <em>tracked</em> opponent, so missed players overstate it. Not validated on real footage.</p>
                  </>)}
            </>)}
        </div>
      </div>
    </div>
  )
}
export { Select }

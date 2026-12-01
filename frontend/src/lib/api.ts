// Typed client for the FastAPI layer. Nothing here fabricates data: every shape mirrors what the backend returns.
export type Clip = { name: string; width: number; height: number; fps: number; frames: number; duration_s: number; size_mb: number; analyses: number; landmarks: number }
export type Analysis = { id: string; tracks_csv: string; video: string; weights: string; imgsz: number; tracker: string; roi: boolean; max_frames: number | null; rows: number; tracks: number; frames: number; created: string }
export type Settings = { offense_team: number; direction: number }
export type VideoInfo = { fps: number; n_frames: number; width: number; height: number }
export type AnalysisDetail = Analysis & { settings: Settings; video_info: VideoInfo }
// [id, x1, y1, x2, y2, team, fx, fy]
export type Row = [number, number, number, number, number, number, number | null, number | null]
export type FramesPayload = { id: string; fps: number; n_frames: number; width: number; height: number; calibrated: boolean; frames: Record<string, Row[]> }
export type TrackRow = { id: number; team: number; auto_team: number; overridden: boolean; frames: number; first: number; last: number; color: string | null; role: 'offense' | 'defense' | null; depth_yd: number | null; max_speed_yps: number | null; min_sep_yd: number | null }
export type RouteMetrics = { n_frames: number; duration_s: number; route_depth_yd: number; lateral_yd: number; path_length_yd: number; avg_speed_yps: number; max_speed_yps: number; implausible_speed_frames: number; interpolated_frames: number; min_sep_yd: number | null; mean_sep_yd: number | null; end_sep_yd: number | null }
export type Receiver = { track: number; fps: number; metrics: RouteMetrics; path: [number, number, number, boolean][]; separation: [number, number, number][]; speed: [number, number][] }
export type Landmark = { frame: number; pixel: [number, number]; field: [number, number] }
export type CalibrationState = { saved: { mode: 'fixed' | 'keyframes'; points: Landmark[] }; status: { fitted: boolean; errors: Record<string, { mean: number; max: number }>; message: string | null } }
export type Drift = { span_x_px: number; span_y_px: number; span_frac_of_width: number; is_fixed: boolean }
export type Roi = { include: [number, number][]; exclude: [number, number][][] } | null
export type Job = { id: string; state: 'queued' | 'running' | 'done' | 'error'; clip: string; message: string; analysis_id: string | null; started: number; finished: number | null }
export type Models = { detectors: { id: string; label: string }[]; trackers: { id: string; label: string; cfg: string; type: string; gmc: string; buffer: number }[] }
export type StatusRow = { stage: string; level: 'validated' | 'measured' | 'heuristic' | 'experimental'; detail: string }
export type Metrics4 = { precision: number; recall: number; mAP50: number; mAP50_95: number; weights: string; split: string; imgsz: number }
export type BenchRow = { config: string; tracks: number; median_track_len: number; tracks_ge_30f: number; tracks_ge_100f: number; median_concurrent: number; fragmentation_ratio: number | null; late_births: number; tracker_ms_per_frame: number; tracker: string; gmc: string; reid: boolean; buffer: number }
export type Evaluation = {
  eval: { baseline: Metrics4; finetuned: Metrics4 } | null
  manifest: { images: Record<string, number>; player_boxes: Record<string, number>; n_groups: number; source: string } | null
  benchmark: BenchRow[]; track_stats: Record<string, number | string>[]; limitations: string[]; metrics: [string, string][]; status: StatusRow[]
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(path, init)
  if (!r.ok) {
    let detail = r.statusText
    try { detail = (await r.json()).detail ?? detail } catch { /* not json */ }
    throw new Error(detail)
  }
  return r.json() as Promise<T>
}
const json = (method: string, body: unknown): RequestInit => ({ method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
const q = (o: Record<string, string | number | null | undefined>) => {
  const p = Object.entries(o).filter(([, v]) => v !== null && v !== undefined && v !== '').map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`)
  return p.length ? `?${p.join('&')}` : ''
}

export const api = {
  health: () => call<{ ok: boolean; device: string; paths: Record<string, string> }>('/api/health'),
  models: () => call<Models>('/api/models'),
  evaluation: () => call<Evaluation>('/api/evaluation'),
  clips: () => call<Clip[]>('/api/clips'),
  trim: (clip: string, start_s: number, end_s: number, name?: string) => call<Clip>(`/api/clips/${encodeURIComponent(clip)}/trim`, json('POST', { start_s, end_s, ...(name ? { name } : {}) })),
  upload: (f: File) => { const fd = new FormData(); fd.append('file', f); return call<Clip>('/api/clips', { method: 'POST', body: fd }) },
  videoUrl: (clip: string) => `/api/clips/${encodeURIComponent(clip)}/video`,
  frameUrl: (clip: string, idx: number, width = 1280) => `/api/clips/${encodeURIComponent(clip)}/frame/${idx}?width=${width}`,
  drift: (clip: string) => call<Drift>(`/api/clips/${encodeURIComponent(clip)}/drift`),
  roi: (clip: string) => call<Roi>(`/api/clips/${encodeURIComponent(clip)}/roi`),
  saveRoi: (clip: string, include: [number, number][] | null) => call<Roi>(`/api/clips/${encodeURIComponent(clip)}/roi`, json('PUT', { include })),
  run: (b: { clip: string; weights: string; preset: string; imgsz: number; use_roi: boolean; max_frames: number | null }) => call<Job>('/api/jobs', json('POST', b)),
  job: (id: string) => call<Job>(`/api/jobs/${id}`),
  analyses: (clip?: string) => call<Analysis[]>(`/api/analyses${q({ clip })}`),
  analysis: (id: string) => call<AnalysisDetail>(`/api/analyses/${id}`),
  frames: (id: string) => call<FramesPayload>(`/api/analyses/${id}/frames`),
  tracks: (id: string, f0?: number, f1?: number) => call<TrackRow[]>(`/api/analyses/${id}/tracks${q({ f0, f1 })}`),
  putTeams: (id: string, overrides: Record<number, number>) => call<{ ok: boolean }>(`/api/analyses/${id}/teams`, json('PUT', { overrides })),
  putSettings: (id: string, s: Partial<Settings>) => call<Settings>(`/api/analyses/${id}/settings`, json('PUT', s)),
  calibration: (id: string) => call<CalibrationState>(`/api/analyses/${id}/calibration`),
  putCalibration: (id: string, mode: string, points: Landmark[]) => call<CalibrationState>(`/api/analyses/${id}/calibration`, json('PUT', { mode, points })),
  receiver: (id: string, track: number, f0?: number, f1?: number, defenders?: number[]) =>
    call<Receiver>(`/api/analyses/${id}/receiver/${track}${q({ f0, f1, defenders: defenders?.join(',') })}`),
  exportMetricsUrl: (id: string, receivers: number[], f0?: number, f1?: number) => `/api/analyses/${id}/export/metrics.csv${q({ receivers: receivers.join(','), f0, f1 })}`,
  exportFieldUrl: (id: string) => `/api/analyses/${id}/export/field.csv`,
  exportVideoUrl: (id: string, f0: number, f1: number, receivers: number[]) => `/api/analyses/${id}/export/video${q({ f0, f1, receivers: receivers.join(',') })}`,
}

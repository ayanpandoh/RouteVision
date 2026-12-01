/** Contracts from api/route_research.py. All figures come from stored artifacts. */
export type RoutePoint = [time: number, upfield: number, inward: number, valid: boolean]
export type RouteBreak = { time_s: number; angle_deg: number; depth_yd: number; speed_yps: number }
export type Features = Record<string, number>
export type RouteMetadata = {
  id: string; season: number; gameId: number; playId: number; nflId: number
  label: string | null; position: string | null; alignment: string | null
  duration_s: number; depth_yd: number; direction_source: string
}
export type RouteReference = RouteMetadata & {
  points: RoutePoint[]; features: Features; breaks: RouteBreak[]
  series?: {speed: [number,number][]; acceleration:[number,number][]; separation:[number,number][]}; context_metrics?: Features
  original_label: string | null; endpoint_policy: string; physical_units: string
  intended_route_complete: boolean | null
}
export type LibraryResponse = { total: number; rows: RouteMetadata[]; labels: string[]; positions: string[] }
export type Quantiles = { p10: number; median: number; p90: number }
export type Cohort = {
  available: boolean; reason?: string; label?: string; n?: number; games?: number
  statistics?: Record<string, Quantiles>; representative?: RouteReference
  variation?: { time_s: number; n: number; p10: [number, number]; median: [number, number]; p90: [number, number] }[]
  interpretation?: string
}
export type Score = {
  accuracy: number; macro_f1: number; weighted_f1: number; ece: number; n: number
  confusion_matrix: number[][]; latency_ms_per_route?: number; acceptance_rate?: number
  accepted_accuracy?: number | null; threshold?: number
  per_class?: Record<string, { precision: number; recall: number; 'f1-score': number; support: number } | number>
}
export type ModelReport = {
  selected: string; classes: string[]; seed?: number; device?: string; source_sha256?: string
  counts: Record<string, number>; games: Record<string, number[]>
  validation: Record<string, Score>; test: Record<string, Score>
  robustness?: Record<string, Score>; partial?: Record<string, Score>
  external_season?: Score; limitations?: string[]
}
export type AdditionalWeek = {
  selected: string; dataset: string; games: number; seasons: number[]
  separate_season: boolean; excluded_unseen_labels: number
  metrics: Score; limitations: string
}
export type ResearchStatus = {
  datasets: { dataset: string; raw_rows: number | null; canonical_rows: number | null
    trajectories: number | null; labeled_trajectories: number | null; games: number | null
    class_distribution: Record<string, number> | null; label_prerequisite: string | null }[]
  model: ModelReport | null; trained: boolean; source_labels_required: boolean
  additional_week?: AdditionalWeek | null
  conventions: { x: string; y: string; hz: number; max_gap_s: number }; limitations: string[]
}
export type Quality = {
  camera_id: string; calibration_frame: number; image_size: [number, number]
  gate: { passed: boolean; reasons: string[] }
  fit_residual_yd: { count: number; mean: number | null; max: number | null }
  holdout_error_yd: { count: number; mean: number | null; rmse: number | null; max: number | null }
  geometry: { image_hull_fraction: number; field_hull_area_yd2: number }
  max_landmark_sigma_yd: number | null
  review: { start_frame: number; end_frame: number; reviewer: string; notes: string } | null
}
export type QualityResponse = { available: boolean; quality: Quality | null }
export type Holdout = { name: string; pixel: [number, number]; field: [number, number] }
export type QualityInput = {
  calibration_frame: number; start_frame: number; end_frame: number
  reviewer: string; notes: string; independent: boolean; holdouts: Holdout[]
}
export type EndpointEvent = 'pass_release' | 'time_cap' | 'route_end' | 'unknown'
export type InferInput = {
  analysis: string; track: number; snap_frame: number; endpoint_frame: number
  direction: number; partial: boolean; endpoint_event: EndpointEvent
  route_label?: string; position?: string; alignment?: string
}
export type Inference = {
  available: boolean; reason?: string; calibration_required?: boolean; warning?: string
  calibration_status?: 'validated' | 'approximate_unvalidated'; warnings?: string[]
  partial?: boolean; rejected?: number; max_local_sigma_yd?: number | null
  trajectory?: RoutePoint[]; metrics: Features | null; breaks?: RouteBreak[]
  classification?: { available: boolean; label: string; model?: string; reason?: string
    confidence?: number; threshold?: number; warning?: string; partial_confidence_validated?: boolean
    predictions?: { label: string; confidence: number }[] }
  historical: (RouteMetadata & { dtw_distance_yd: number })[]; cohort?: Cohort
}

export function researchQuery(path: string, values: Record<string, string | number | undefined>) {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(values)) if (value !== undefined && value !== '') params.set(key, String(value))
  return `${path}${params.size ? `?${params}` : ''}`
}

export async function researchRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init)
  if (!response.ok) {
    let message = response.statusText || `Request failed (${response.status})`
    try {
      const body = await response.json()
      if (typeof body.detail === 'string') message = body.detail
      else if (Array.isArray(body.detail)) message = body.detail.map((v: { loc?: string[]; msg?: string }) =>
        `${v.loc?.slice(1).join('.') || 'Input'}: ${v.msg || 'Invalid value'}`).join('; ')
    } catch { /* Preserve the HTTP error if the server returned non-JSON text. */ }
    throw new Error(message)
  }
  return response.json() as Promise<T>
}

export const links = {
  get: (analysis: string) => researchRequest<{ groups: number[][] }>(`/api/analyses/${analysis}/links`),
  put: (analysis: string, groups: number[][]) => researchRequest<{ groups: number[][] }>(`/api/analyses/${analysis}/links`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ groups }) }),
}

export const research = {
  infer: (body: InferInput, signal?: AbortSignal) => researchRequest<Inference>('/api/routes/infer', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal,
  }),
  quality: (analysis: string) => `/api/analyses/${encodeURIComponent(analysis)}/calibration-quality`,
  saveQuality: (analysis: string, body: QualityInput, signal?: AbortSignal) => researchRequest<QualityResponse>(research.quality(analysis), {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal,
  }),
}

/** Never connect across invalid observations or a gap greater than the API's 0.3s policy. */
export function routeSegments(points: RoutePoint[], until = Infinity): RoutePoint[][] {
  const segments: RoutePoint[][] = []
  let segment: RoutePoint[] = []
  for (const point of points) {
    const [time, x, y, valid] = point
    if (time > until) break
    if (!valid || ![time, x, y].every(Number.isFinite)) { segment = []; continue }
    if (!segment.length || time - segment[segment.length - 1][0] > 0.300001) {
      segment = []; segments.push(segment)
    }
    segment.push(point)
  }
  return segments
}

export function parseHoldouts(text: string): Holdout[] {
  const rows: unknown = JSON.parse(text)
  if (!Array.isArray(rows) || rows.length < 3 || rows.length > 40) throw new Error('Enter 3–40 independently measured holdout landmarks.')
  const names = new Set<string>()
  return rows.map((row: unknown, i) => {
    if (!row || typeof row !== 'object') throw new Error(`Holdout ${i + 1}: enter pixel and field pairs.`)
    const r = row as Record<string, unknown>
    const pair = (value: unknown): value is [number, number] => Array.isArray(value) && value.length === 2
      && value.every(v => typeof v === 'number' && Number.isFinite(v))
    if (!pair(r.pixel) || !pair(r.field)) throw new Error(`Holdout ${i + 1}: pixel and field must each contain two finite numbers.`)
    const name = typeof r.name === 'string' && r.name.trim() ? r.name.trim() : `holdout-${i + 1}`
    if (names.has(name)) throw new Error('Holdout names must be unique.')
    names.add(name)
    return { name, pixel: r.pixel, field: r.field }
  })
}

export const FEATURE_LABELS: Record<string, [string, string]> = {
  depth_yd: ['End depth', 'yd'], max_depth_yd: ['Maximum depth', 'yd'], inward_yd: ['Inward displacement', 'yd'],
  width_yd: ['Lateral span', 'yd'], path_length_yd: ['Observed path', 'yd'], duration_s: ['Duration', 's'],
  valid_fraction: ['Valid samples', 'fraction'], peak_speed_yps: ['Peak speed', 'yd/s'], mean_speed_yps: ['Mean speed', 'yd/s'],
  peak_accel_yps2: ['Peak acceleration', 'yd/s²'], peak_decel_yps2: ['Peak deceleration', 'yd/s²'],
  cut_count: ['Detected breaks', ''], break_angle_deg: ['Largest break', '°'], break_depth_yd: ['Break depth', 'yd'],
  time_to_break_s: ['Time to break', 's'], break_speed_yps: ['Speed at break', 'yd/s'],
  curvature_mean: ['Mean curvature', '1/yd'], heading_change_deg: ['Heading range', '°'],
  direction_reversals: ['Direction reversals', ''], path_efficiency: ['Path efficiency', 'ratio'],
  decel_before_break_yps2: ['Deceleration before break', 'yd/s²'], accel_after_break_yps2: ['Acceleration after break', 'yd/s²'],
}

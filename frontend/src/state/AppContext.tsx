import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { api, type Analysis, type AnalysisDetail, type CalibrationState, type Clip, type Drift, type FramesPayload, type Job, type Models, type Roi, type TrackRow } from '../lib/api'
import { useFetch, useLocal } from '../lib/hooks'

type Ctx = {
  device: string | null; paths: Record<string, string> | null; models: Models | null
  clips: Clip[]; reloadClips: () => void; clip: Clip | null; setClip: (n: string) => void
  drift: Drift | null; roi: Roi; reloadRoi: () => void
  analyses: Analysis[]; analysisId: string | null; setAnalysisId: (id: string | null) => void; analysis: AnalysisDetail | null
  frames: FramesPayload | null; tracks: TrackRow[] | null; calibration: CalibrationState | null
  rev: number; bump: () => void; reloadAnalysis: () => void
  detector: string; setDetector: (v: string) => void; preset: string; setPreset: (v: string) => void
  useRoi: boolean; setUseRoi: (v: boolean) => void; imgsz: number; setImgsz: (v: number) => void; maxFrames: number; setMaxFrames: (v: number) => void
  job: Job | null; run: () => Promise<void>; runError: string | null
  win: [number, number]; setWin: (w: [number, number]) => void
  loadDemo: () => void; demoAvailable: boolean
  selected: number[]; setSelected: (ids: number[]) => void; toggleSelect: (id: number, additive?: boolean) => void
}
export const DEMO = { clip: 'Demo_Jefferson_GB.mp4', analysis: 'tracks_1eff3a5c0001', track: 1001, win: [46, 108] as [number, number] }
const AppCtx = createContext<Ctx | null>(null)
export const useApp = () => { const c = useContext(AppCtx); if (!c) throw new Error('useApp outside provider'); return c }

export function AppProvider({ children }: { children: ReactNode }) {
  const [rev, setRev] = useState(0)
  const bump = useCallback(() => setRev((r) => r + 1), [])
  const health = useFetch(() => api.health(), 'h')
  const models = useFetch(() => api.models(), 'm')
  const clipsF = useFetch(() => api.clips(), 'clips')
  const clips = clipsF.data ?? []
  const [clipName, setClipName] = useLocal<string | null>('rv.clip', null)
  const clip = clips.find((c) => c.name === clipName) ?? clips.find((c) => c.name === DEMO.clip) ?? clips.find((c) => c.name === 'NFL_OBJ_Cowboys_2014.mp4') ?? clips[0] ?? null
  const clipKey = clip?.name ?? null

  const driftF = useFetch(clipKey ? () => api.drift(clipKey) : null, clipKey)
  const roiF = useFetch(clipKey ? () => api.roi(clipKey) : null, clipKey)
  const [anRev, setAnRev] = useState(0)
  const analysesF = useFetch(clipKey ? () => api.analyses(clipKey) : null, `${clipKey}:${anRev}`)
  const analyses = analysesF.data ?? []

  const [detector, setDetector] = useLocal<string>('rv.detector', '')
  const [preset, setPreset] = useLocal<string>('rv.preset', '')
  const [useRoi, setUseRoi] = useLocal<boolean>('rv.roi', false)
  const [imgsz, setImgsz] = useLocal<number>('rv.imgsz', 1280)
  const [maxFrames, setMaxFrames] = useLocal<number>('rv.maxFrames', 0)
  const det = detector || models.data?.detectors[0]?.id || ''
  const pre = preset || (driftF.data && !driftF.data.is_fixed ? models.data?.trackers[1]?.id : models.data?.trackers[0]?.id) || ''

  // Pick the analysis matching the toolbar selection; otherwise the newest for this clip.
  const [chosen, setChosen] = useState<string | null>(null)
  const cfgName = models.data?.trackers.find((t) => t.id === pre)?.cfg
  const match = analyses.find((a) => a.weights === det && a.tracker === cfgName && a.roi === useRoi) ?? analyses[0] ?? null
  const analysisId = chosen && analyses.some((a) => a.id === chosen) ? chosen : match?.id ?? null
  useEffect(() => { setChosen(null) }, [clipKey])

  const detailF = useFetch(analysisId ? () => api.analysis(analysisId) : null, `${analysisId}:${rev}`)
  const framesF = useFetch(analysisId ? () => api.frames(analysisId) : null, `${analysisId}:${rev}`)
  const calF = useFetch(analysisId ? () => api.calibration(analysisId) : null, `${analysisId}:${rev}`)

  const [win, setWinState] = useState<[number, number]>([0, 150])
  const setWin = (w: [number, number]) => setWinState(w)
  useEffect(() => { const n = detailF.data?.video_info.n_frames; if (n) setWinState([0, Math.min(n - 1, 150)]) }, [analysisId, detailF.data?.video_info.n_frames])
  const tracksF = useFetch(analysisId ? () => api.tracks(analysisId, win[0], win[1]) : null, `${analysisId}:${win[0]}:${win[1]}:${rev}`)

  const [selected, setSelected] = useState<number[]>([])
  useEffect(() => { setSelected([]) }, [analysisId])
  // Preloaded demo: the stored play opens with its receiver selected and the route window set.
  const demoAvailable = clips.some((c) => c.name === DEMO.clip)
  useEffect(() => { if (analysisId === DEMO.analysis && detailF.data) { setWinState(DEMO.win); setSelected([DEMO.track]) } }, [analysisId, detailF.data?.video_info.n_frames])
  const loadDemo = () => { setClipName(DEMO.clip); setChosen(DEMO.analysis); setAnRev((n) => n + 1) }
  const toggleSelect = (id: number, additive = false) => setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : additive ? [...s, id] : [id]))

  // ---- processing job
  const [job, setJob] = useState<Job | null>(null)
  const [runError, setRunError] = useState<string | null>(null)
  const timer = useRef<number | null>(null)
  const poll = useCallback((id: string) => {
    timer.current = window.setTimeout(async () => {
      try {
        const j = await api.job(id)
        setJob(j)
        if (j.state === 'done') { setAnRev((n) => n + 1); setChosen(j.analysis_id); clipsF.reload(); return }
        if (j.state === 'error') return
      } catch { /* transient: keep polling */ }
      poll(id)
    }, 900)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  useEffect(() => () => { if (timer.current) clearTimeout(timer.current) }, [])
  const run = async () => {
    if (!clipKey) return
    setRunError(null)
    try { const j = await api.run({ clip: clipKey, weights: det, preset: pre, imgsz, use_roi: useRoi, max_frames: maxFrames || null }); setJob(j); poll(j.id) }
    catch (e) { setRunError((e as Error).message) }
  }

  const value = useMemo<Ctx>(() => ({
    device: health.data?.device ?? null, paths: health.data?.paths ?? null, models: models.data, clips, reloadClips: clipsF.reload, clip, setClip: setClipName,
    drift: driftF.data, roi: roiF.data ?? null, reloadRoi: roiF.reload,
    analyses, analysisId, setAnalysisId: setChosen, analysis: detailF.data, frames: framesF.data, tracks: tracksF.data, calibration: calF.data,
    rev, bump, reloadAnalysis: () => setAnRev((n) => n + 1),
    detector: det, setDetector, preset: pre, setPreset, useRoi, setUseRoi, imgsz, setImgsz, maxFrames, setMaxFrames, job, run, runError,
    win, setWin, selected, setSelected, toggleSelect, loadDemo, demoAvailable,
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }), [health.data, models.data, clips, clip, driftF.data, roiF.data, analyses, analysisId, detailF.data, framesF.data, tracksF.data, calF.data, rev, det, pre, useRoi, imgsz, maxFrames, job, runError, win, selected])
  return <AppCtx.Provider value={value}>{children}</AppCtx.Provider>
}

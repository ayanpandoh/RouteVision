import { useEffect, useState } from 'react'
import type { Evaluation } from '../lib/api'

// Boxes and field positions come from the real tracker output on the licensed clip (scripts/build_demo_assets.py).
export type Row = [number, number, number, number, number, number, number | null, number | null, number]   // id x1 y1 x2 y2 team fx fy conf
export type Demo = {
  fps: number; width: number; height: number; f0: number; f1: number; n: number; frames: Row[][]; detections?: number[][][]
  calibration: { pixel: [number, number][]; field: [number, number][]; mean_error_yd: number; max_error_yd: number; H: number[][] } | null
  player: { id: number; team: number; metrics: Record<string, number | null>; path: [number, number, number][]; separation: [number, number, number][]; speed: [number, number][] } | null
  compare: { frame: number; pretrained: number[][]; finetuned: number[][] }
  teams: { id: number; L: number; a: number; b: number; team: number; auto: number }[]
  source: { attribution: string; clip: string; title?: string; url?: string; license_url?: string; kind?: string; changes?: string }
}

let demoP: Promise<Demo> | null = null
export const loadDemo = () => (demoP ??= fetch('/demo/demo.json').then((r) => { if (!r.ok) throw new Error('demo data missing'); return r.json() as Promise<Demo> }))
export function useDemo() {
  const [d, setD] = useState<Demo | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => { loadDemo().then(setD).catch((e: Error) => setErr(e.message)) }, [])
  return { demo: d, error: err }
}
export function useEvaluation() {
  const [ev, setEv] = useState<Evaluation | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => { fetch('/demo/evaluation.json').then((r) => (r.ok ? r.json() : Promise.reject(new Error('evaluation unavailable')))).then(setEv).catch((e: Error) => setErr(e.message)) }, [])
  return { ev, error: err }
}

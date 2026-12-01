import { createClient, type SupabaseClient } from '@supabase/supabase-js'

/* Live upload analysis client. Videos go straight to R2 by presigned URL; only compact JSON comes back. Nothing here is configured
   unless the VITE_* variables are set, so a plain static deployment (demo only) never calls any of these services. */
const env = import.meta.env as Record<string, string | undefined>
export const LIVE = { supabaseUrl: env.VITE_SUPABASE_URL, anonKey: env.VITE_SUPABASE_ANON_KEY, api: (env.VITE_LIVE_API_URL ?? '').replace(/\/$/, '') }
export const liveConfigured = () => !!(LIVE.supabaseUrl && LIVE.anonKey && LIVE.api)
export const ADVISORY = { maxBytes: Number(env.VITE_MAX_BYTES ?? 100 * 1024 * 1024), maxSeconds: Number(env.VITE_MAX_DURATION_S ?? 20) }   // the server enforces the real limits

let client: SupabaseClient | null = null
export function supabase(): SupabaseClient {
  if (!liveConfigured()) throw new Error('Live analysis is not connected in this deployment.')
  return (client ??= createClient(LIVE.supabaseUrl!, LIVE.anonKey!, { auth: { persistSession: true, autoRefreshToken: true } }))
}

export type JobRow = { id: string; status: 'queued' | 'processing' | 'done' | 'failed' | 'cancelled'; progress: number; video_key: string; error: string | null; created_at: string; expires_at: string }
export type Result = { fps: number; n: number; width: number; height: number; columns: string[]; tracks: number[][] }

export async function sha256Hex(file: Blob): Promise<string> {
  const buf = await crypto.subtle.digest('SHA-256', await file.arrayBuffer())
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('')
}

/** Advisory client-side checks for fast feedback only; never trusted by the server. */
export function checkFile(file: File, durationS: number | null): string | null {
  if (!/^video\//.test(file.type) && !/\.(mp4|mov|webm)$/i.test(file.name)) return 'Choose an MP4, MOV or WebM video.'
  if (file.size > ADVISORY.maxBytes) return `The file is larger than ${Math.round(ADVISORY.maxBytes / 1048576)} MB.`
  if (durationS != null && durationS > ADVISORY.maxSeconds + 0.05) return `The video is longer than ${ADVISORY.maxSeconds} seconds.`
  return null
}

export function videoDuration(file: File): Promise<number | null> {
  return new Promise((resolve) => {
    const v = document.createElement('video'), url = URL.createObjectURL(file)
    const done = (d: number | null) => { URL.revokeObjectURL(url); resolve(d) }
    v.preload = 'metadata'; v.onloadedmetadata = () => done(Number.isFinite(v.duration) ? v.duration : null); v.onerror = () => done(null); v.src = url
  })
}

async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const { data } = await supabase().auth.getSession()
  const token = data.session?.access_token
  if (!token) throw new Error('Sign in first.')
  const r = await fetch(`${LIVE.api}${path}`, { ...init, headers: { ...(init.headers ?? {}), Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' } })
  const body = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(typeof body.detail === 'string' ? body.detail : `Request failed (${r.status})`)
  return body as T
}

export type Step = 'hashing' | 'uploading' | 'queueing' | 'queued'
export async function submitVideo(file: File, onStep: (s: Step, pct?: number) => void, signal?: AbortSignal): Promise<{ job_id?: string; sha256: string; error?: string }> {
  onStep('hashing'); const sha256 = await sha256Hex(file)
  const { upload_url } = await api<{ upload_url: string }>('/presign', { method: 'POST', body: JSON.stringify({ sha256, size: file.size }), signal })
  onStep('uploading', 0)
  await new Promise<void>((resolve, reject) => {
    const x = new XMLHttpRequest(); x.open('PUT', upload_url); x.setRequestHeader('Content-Type', 'video/mp4')
    x.upload.onprogress = (e) => e.lengthComputable && onStep('uploading', e.loaded / e.total)
    x.onload = () => (x.status < 300 ? resolve() : reject(new Error('Upload failed. Try again.'))); x.onerror = () => reject(new Error('Upload failed. Check your connection.'))
    signal?.addEventListener('abort', () => { x.abort(); reject(new Error('Cancelled.')) }); x.send(file)
  })
  onStep('queueing')
  const r = await api<{ job_id?: string; error?: string }>('/submit', { method: 'POST', body: JSON.stringify({ sha256 }), signal })
  onStep('queued'); return { ...r, sha256 }
}

export async function listJobs(): Promise<JobRow[]> {
  const { data, error } = await supabase().from('jobs').select('id,status,progress,video_key,error,created_at,expires_at').order('created_at', { ascending: false }).limit(20)
  if (error) throw new Error('Could not load your analyses.')
  return (data ?? []) as JobRow[]
}

export async function fetchResult(jobId: string): Promise<Result> {
  const { url } = await api<{ url: string }>(`/result/${jobId}`)
  const r = await fetch(url); if (!r.ok) throw new Error('The result has expired or is unavailable.')
  return r.json() as Promise<Result>   // R2 serves it gzip-encoded; the browser decodes it
}

export const signIn = (email: string) => supabase().auth.signInWithOtp({ email, options: { emailRedirectTo: window.location.origin + window.location.pathname + '#/workspace/live' } })
export const signOut = () => supabase().auth.signOut()
export const deleteMyData = () => api<{ deleted_objects: number }>('/me', { method: 'DELETE' })

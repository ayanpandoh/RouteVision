import { useEffect, useState } from 'react'
import { Btn, Empty } from './ui'

/** The Film Room and other analysis pages need the Python API. On a static (demo-only) deployment they show this instead of failing. */
export function useApiOnline(): boolean {
  const [ok, setOk] = useState(true)   // optimistic: local development never flashes the notice
  useEffect(() => { let live = true; fetch('/api/health').then((r) => { if (live) setOk(r.ok) }).catch(() => { if (live) setOk(false) }); return () => { live = false } }, [])
  return ok
}

export function ApiGuard({ go }: { go: (p: string) => void }) {
  return <div className="p-6"><Empty title="The analysis API is not connected">This page needs the RouteVision backend, which is not part of the static demo deployment. The demo play in Route Lab runs entirely from stored results, and live analysis lets you upload your own clip.
    <div className="mt-3 flex gap-2"><Btn variant="primary" onClick={() => go('research')}>Open the demo play</Btn><Btn onClick={() => go('live')}>Live analysis</Btn></div></Empty></div>
}

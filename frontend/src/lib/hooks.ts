import { useCallback, useEffect, useRef, useState } from 'react'

/** Fetch on mount and whenever `key` changes. `key === null` means "not ready". Stale responses are ignored. */
export function useFetch<T>(load: (() => Promise<T>) | null, key: unknown) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const seq = useRef(0)
  const run = useCallback(() => {
    if (!load) { setData(null); setLoading(false); return }
    const n = ++seq.current
    setLoading(true); setError(null)
    load().then((d) => { if (n === seq.current) { setData(d); setLoading(false) } })
      .catch((e: Error) => { if (n === seq.current) { setError(e.message); setLoading(false); setData(null) } })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key])
  useEffect(run, [run])
  return { data, error, loading, reload: run }
}

export function useLocal<T>(key: string, init: T): [T, (v: T) => void] {
  const [v, setV] = useState<T>(() => { try { const s = localStorage.getItem(key); return s ? (JSON.parse(s) as T) : init } catch { return init } })
  return [v, (n: T) => { setV(n); try { localStorage.setItem(key, JSON.stringify(n)) } catch { /* ignore */ } }]
}

export type Route = { page: 'welcome' } | { page: 'workspace'; sub: string }
export const WORKSPACE_PAGES = ['film', 'builder', 'research', 'live', 'featured', 'players', 'evaluation', 'settings']

/** Hash routes: #/ is the welcome page, #/workspace/<page> the analytics workspace. Legacy #/<page> links open the workspace. */
export function parseRoute(hash: string): Route {
  const h = hash.replace(/^#\/?/, '').split('?')[0]
  const parts = h.split('/').filter(Boolean)
  if (parts[0] === 'workspace') return { page: 'workspace', sub: WORKSPACE_PAGES.includes(parts[1]) ? parts[1] : 'film' }
  if (WORKSPACE_PAGES.includes(parts[0])) return { page: 'workspace', sub: parts[0] }
  return { page: 'welcome' }
}

export function useRoute(): [Route, (path: string) => void] {
  const [route, setRoute] = useState<Route>(() => parseRoute(window.location.hash))
  useEffect(() => { const on = () => setRoute(parseRoute(window.location.hash)); window.addEventListener('hashchange', on); return () => window.removeEventListener('hashchange', on) }, [])
  return [route, (path) => { window.location.hash = path.startsWith('/') ? path : `/${path}` }]
}

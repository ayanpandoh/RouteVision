import { animate } from 'motion/react'
import { useCallback, useRef } from 'react'

/** Full-screen dark panel that opens from the clicked point (a clip-path circle, no glow) while the route changes underneath, then lifts away. */
export function useLaunchTransition(navigate: (path: string) => void) {
  const veil = useRef<HTMLDivElement>(null)
  const go = useCallback(async (path: string, origin?: { x: number; y: number }) => {
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const el = veil.current
    if (reduce || !el) { navigate(path); return }
    const { x, y } = origin ?? { x: window.innerWidth / 2, y: window.innerHeight / 2 }
    const r = Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y))
    el.style.pointerEvents = 'auto'; el.style.opacity = '1'
    await animate(0, r, { duration: 0.55, ease: [0.76, 0, 0.24, 1], onUpdate: (v) => { el.style.clipPath = `circle(${v}px at ${x}px ${y}px)` } })
    navigate(path)
    await new Promise((res) => setTimeout(res, 120))
    await animate(1, 0, { duration: 0.35, ease: 'easeOut', onUpdate: (v) => { el.style.opacity = String(v) } })
    el.style.pointerEvents = 'none'; el.style.clipPath = 'circle(0px at 50% 50%)'
  }, [navigate])
  const Veil = <div ref={veil} aria-hidden className="pointer-events-none fixed inset-0 z-[100] bg-[oklch(0.175_0.004_150)]" style={{ clipPath: 'circle(0px at 50% 50%)', opacity: 1 }} />
  return { go, Veil }
}

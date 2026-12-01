export const fmt = (v: number | null | undefined, d = 1, unit = ''): string => (v === null || v === undefined || Number.isNaN(v) ? '–' : `${v.toFixed(d)}${unit}`)
export const signed = (v: number | null | undefined, d = 1): string => (v === null || v === undefined ? '–' : `${v >= 0 ? '+' : '−'}${Math.abs(v).toFixed(d)}`)
export const clock = (s: number): string => { const m = Math.floor(s / 60); return `${m}:${(s - m * 60).toFixed(1).padStart(4, '0')}` }
export const TEAM_NAME: Record<number, string> = { 0: 'A', 1: 'B', [-1]: '–' }
export const teamVar = (t: number) => (t === 0 ? 'var(--color-teamA)' : t === 1 ? 'var(--color-teamB)' : 'var(--color-dim)')
export const when = (iso: string) => iso.replace('T', ' ').slice(0, 16) + ' UTC'
export const base = (p: string) => p.split('/').pop() ?? p
export const cn = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(' ')

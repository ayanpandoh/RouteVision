import type { ButtonHTMLAttributes, ReactNode, SelectHTMLAttributes } from 'react'
import { cn } from '../lib/format'

export type Tone = 'ok' | 'measured' | 'warn' | 'bad' | 'neutral'
const toneColor: Record<Tone, string> = { ok: 'var(--color-ok)', measured: 'var(--color-measured)', warn: 'var(--color-warn)', bad: 'var(--color-bad)', neutral: 'var(--color-dim)' }
export const LEVEL_TONE = { validated: 'ok', measured: 'measured', heuristic: 'warn', experimental: 'bad' } as const

/** Status marker: a small square and a word. Never colour alone. */
export function Tag({ tone = 'neutral', children, title }: { tone?: Tone; children: ReactNode; title?: string }) {
  return (
    <span title={title} className="inline-flex items-center gap-1.5 whitespace-nowrap text-xs text-mute" style={{ color: tone === 'neutral' ? undefined : toneColor[tone] }}>
      <span className="inline-block size-1.5 rounded-[1px]" style={{ background: toneColor[tone] }} />
      {children}
    </span>
  )
}

type BtnProps = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'default' | 'primary' | 'ghost'; active?: boolean }
export function Btn({ variant = 'default', active, className, ...p }: BtnProps) {
  return (
    <button
      {...p}
      className={cn(
        'h-7 rounded-sm px-2.5 text-xs font-medium transition-colors whitespace-nowrap',
        variant === 'default' && 'border border-line2 bg-raised hover:border-mute',
        variant === 'primary' && 'border border-accent bg-accent text-[oklch(0.2_0.02_152)] hover:brightness-110',
        variant === 'ghost' && 'border border-transparent text-mute hover:text-fg hover:bg-raised',
        active && 'border-accent! text-fg',
        className,
      )}
    />
  )
}

export function Select({ className, ...p }: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      {...p}
      className={cn('h-7 max-w-full rounded-sm border border-line2 bg-bg px-2 text-xs outline-none hover:border-mute focus-visible:border-accent', className)}
    />
  )
}

export function Segmented<T extends string>({ options, value, onChange, small }: { options: { id: T; label: string }[]; value: T; onChange: (v: T) => void; small?: boolean }) {
  return (
    <div className="inline-flex rounded-sm border border-line2 bg-bg p-px">
      {options.map((o) => (
        <button key={o.id} onClick={() => onChange(o.id)} aria-pressed={o.id === value}
          className={cn('rounded-[3px] px-2 text-xs transition-colors', small ? 'h-5' : 'h-6', o.id === value ? 'bg-raised text-fg' : 'text-mute hover:text-fg')}>
          {o.label}
        </button>
      ))}
    </div>
  )
}

export function Label({ children }: { children: ReactNode }) {
  return <span className="text-2xs text-dim">{children}</span>
}

export function Section({ title, meta, children, right }: { title: string; meta?: ReactNode; children?: ReactNode; right?: ReactNode }) {
  return (
    <section className="min-h-0">
      <header className="mb-2 flex items-baseline justify-between gap-3 border-b border-line pb-1.5">
        <h3 className="m-0 text-xs font-semibold text-fg">{title}</h3>
        <div className="flex items-baseline gap-3 text-2xs text-dim">{meta}{right}</div>
      </header>
      {children}
    </section>
  )
}

/** Inline statistic: label and value on one baseline, no card. */
export function Stat({ label, value, unit, tone }: { label: string; value: ReactNode; unit?: string; tone?: Tone }) {
  return (
    <div className="flex items-baseline gap-1.5">
      <span className="text-2xs text-dim">{label}</span>
      <span className="num text-sm font-medium" style={{ color: tone ? toneColor[tone] : undefined }}>{value}</span>
      {unit && <span className="text-2xs text-dim">{unit}</span>}
    </div>
  )
}

export function Kv({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="m-0 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-xs">
      {rows.map(([k, v]) => (<div key={k} className="contents"><dt className="text-dim">{k}</dt><dd className="num m-0 text-right">{v}</dd></div>))}
    </dl>
  )
}

export function Empty({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex h-full min-h-24 flex-col items-start justify-center gap-1 border-y border-line px-1 py-5 text-xs text-mute">
      <b className="text-sm font-medium text-fg">{title}</b>
      {children && <p className="m-0 max-w-[60ch]">{children}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  )
}

/* Functional icons only: playback and disclosure. */
const P = { fill: 'none', stroke: 'currentColor', strokeWidth: 1.6, strokeLinecap: 'round', strokeLinejoin: 'round' } as const
export const Icon = {
  play: <svg width="14" height="14" viewBox="0 0 14 14"><path d="M4 2.5v9l7-4.5z" fill="currentColor" /></svg>,
  pause: <svg width="14" height="14" viewBox="0 0 14 14"><path d="M4 2.5v9M10 2.5v9" {...P} strokeWidth={2} /></svg>,
  stepBack: <svg width="14" height="14" viewBox="0 0 14 14"><path d="M10 2.5v9M8 2.5 3.5 7 8 11.5" {...P} /></svg>,
  stepFwd: <svg width="14" height="14" viewBox="0 0 14 14"><path d="M4 2.5v9M6 2.5 10.5 7 6 11.5" {...P} /></svg>,
  chevron: <svg width="10" height="10" viewBox="0 0 10 10"><path d="m2.5 3.5 2.5 3 2.5-3" {...P} /></svg>,
  close: <svg width="10" height="10" viewBox="0 0 10 10"><path d="m2 2 6 6M8 2 2 8" {...P} /></svg>,
  panel: <svg width="14" height="14" viewBox="0 0 14 14"><rect x="1.5" y="2.5" width="11" height="9" rx="1" {...P} /><path d="M9 2.5v9" {...P} /></svg>,
}

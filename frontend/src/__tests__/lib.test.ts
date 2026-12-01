import { describe, expect, it } from 'vitest'
import { niceTicks } from '../components/charts'
import { fieldRange, trackPath } from '../components/FieldView'
import { clock, cn, fmt, signed } from '../lib/format'

describe('format', () => {
  it('uses an en dash for missing values and never invents numbers', () => {
    expect(fmt(null)).toBe('–'); expect(fmt(undefined)).toBe('–'); expect(fmt(Number.NaN)).toBe('–')
    expect(signed(null)).toBe('–'); expect(fmt(3.14159, 2, ' yd')).toBe('3.14 yd')
  })
  it('signs with a real minus sign', () => { expect(signed(4.54)).toBe('+4.5'); expect(signed(-1.26)).toBe('−1.3'); expect(signed(0)).toBe('+0.0') })
  it('formats clock as m:ss.s', () => { expect(clock(0)).toBe('0:00.0'); expect(clock(61.25)).toBe('1:01.3'); expect(clock(31.5)).toBe('0:31.5') })
  it('joins class names and drops falsy', () => { expect(cn('a', false, null, undefined, 'b')).toBe('a b') })
})

describe('niceTicks', () => {
  it('returns round, ordered ticks inside the range', () => {
    const t = niceTicks(0, 23, 4)
    expect(t[0]).toBe(0); expect(t[t.length - 1]).toBeLessThanOrEqual(23)
    expect(t).toEqual([...t].sort((a, b) => a - b)); expect(t.every((v) => Number.isInteger(v * 2))).toBe(true)
  })
  it('handles a degenerate range', () => { expect(niceTicks(5, 5)).toEqual([5]) })
})

// frame rows: [id, x1, y1, x2, y2, team, fx, fy]
const frames: Record<string, (number | null)[][]> = {
  '0': [[1, 0, 0, 1, 1, 0, 40, 20], [2, 0, 0, 1, 1, 1, 60, 30]],
  '1': [[1, 0, 0, 1, 1, 0, 42, 20], [2, 0, 0, 1, 1, 1, 61, 30]],
  '2': [[1, 0, 0, 1, 1, 0, 44, 20], [2, 0, 0, 1, 1, 1, null, null]],
}
describe('field helpers', () => {
  it('traces one track in order and skips uncalibrated positions', () => {
    expect(trackPath(frames, 1, 0, 2, 1)).toEqual([[40, 20], [42, 20], [44, 20]])
    expect(trackPath(frames, 2, 0, 2, 1)).toEqual([[60, 30], [61, 30]])
    expect(trackPath(frames, 1, 0, 1, 1)).toHaveLength(2)
  })
  it('smooths with a moving average without changing the point count', () => {
    const p = trackPath(frames, 1, 0, 2, 3)
    expect(p).toHaveLength(3); expect(p[1][0]).toBeCloseTo(42, 5)
  })
  it('zooms to the players and stays on the field with a minimum span', () => {
    const [lo, hi] = fieldRange(frames, 0, 2, undefined, 10, 44)
    expect(lo).toBeLessThanOrEqual(40 - 10 + 1e-9); expect(hi).toBeGreaterThanOrEqual(61 + 10 - 1e-9); expect(hi - lo).toBeGreaterThanOrEqual(44)
    expect(fieldRange(undefined, 0, 1)).toEqual([0, 120])
    expect(fieldRange({ '0': [[1, 0, 0, 1, 1, 0, 1, 5]] }, 0, 0)).toEqual([0, 44])
  })
})

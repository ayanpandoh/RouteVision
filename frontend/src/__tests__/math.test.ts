import { describe, expect, it } from 'vitest'
import { applyH, invert3, solveHomography, type P } from '../landing/math'

const H0 = [[0.05, 0.01, 10], [0.002, 0.06, 5], [1e-4, 2e-4, 1]]
const pts: P[] = [[100, 200], [900, 210], [850, 600], [150, 620], [500, 400], [300, 300]]
describe('homography', () => {
  it('recovers a known homography from exact correspondences (4 and 6 points)', () => {
    for (const n of [4, 6]) {
      const src = pts.slice(0, n), dst = src.map((p) => applyH(H0, p)); const H = solveHomography(src, dst)
      for (const p of [[420, 333], [700, 500], [250, 250]] as P[]) { const a = applyH(H, p), b = applyH(H0, p); expect(a[0]).toBeCloseTo(b[0], 4); expect(a[1]).toBeCloseTo(b[1], 4) }
    }
  })
  it('inverts: mapping there and back returns the point', () => {
    const H = solveHomography(pts.slice(0, 4), pts.slice(0, 4).map((p) => applyH(H0, p))); const inv = invert3(H)
    const back = applyH(inv, applyH(H, [333, 444])); expect(back[0]).toBeCloseTo(333, 4); expect(back[1]).toBeCloseTo(444, 4)
  })
  it('is exact at the landmarks it was fitted to', () => {
    const dst = pts.map((p) => applyH(H0, p)); const H = solveHomography(pts, dst)
    pts.forEach((p, i) => { const q = applyH(H, p); expect(q[0]).toBeCloseTo(dst[i][0], 4); expect(q[1]).toBeCloseTo(dst[i][1], 4) })
  })
})

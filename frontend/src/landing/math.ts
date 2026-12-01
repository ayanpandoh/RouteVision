export type P = [number, number]
export type M3 = number[][]

/** Homography from 4+ point pairs (h33 = 1) by least squares on the DLT equations. 4 pairs give the exact solution. */
export function solveHomography(src: P[], dst: P[]): M3 {
  const A: number[][] = [], b: number[] = []
  src.forEach(([x, y], i) => {
    const [u, v] = dst[i]
    A.push([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.push(u)
    A.push([0, 0, 0, x, y, 1, -v * x, -v * y]); b.push(v)
  })
  const n = 8
  const N = Array.from({ length: n }, (_, r) => Array.from({ length: n }, (_, c) => A.reduce((s, row) => s + row[r] * row[c], 0)))
  const t = Array.from({ length: n }, (_, r) => A.reduce((s, row, k) => s + row[r] * b[k], 0))
  for (let i = 0; i < n; i++) {                       // Gaussian elimination with partial pivoting
    let p = i; for (let r = i + 1; r < n; r++) if (Math.abs(N[r][i]) > Math.abs(N[p][i])) p = r
    ;[N[i], N[p]] = [N[p], N[i]]; ;[t[i], t[p]] = [t[p], t[i]]
    for (let r = i + 1; r < n; r++) { const f = N[r][i] / N[i][i]; for (let c = i; c < n; c++) N[r][c] -= f * N[i][c]; t[r] -= f * t[i] }
  }
  const h = new Array(n).fill(0)
  for (let i = n - 1; i >= 0; i--) { let s = t[i]; for (let c = i + 1; c < n; c++) s -= N[i][c] * h[c]; h[i] = s / N[i][i] }
  return [[h[0], h[1], h[2]], [h[3], h[4], h[5]], [h[6], h[7], 1]]
}
export function applyH(H: M3, [x, y]: P): P { const w = H[2][0] * x + H[2][1] * y + H[2][2]; return [(H[0][0] * x + H[0][1] * y + H[0][2]) / w, (H[1][0] * x + H[1][1] * y + H[1][2]) / w] }
export function invert3(m: M3): M3 {
  const [[a, b, c], [d, e, f], [g, h, i]] = m
  const A = e * i - f * h, B = -(d * i - f * g), C = d * h - e * g, det = a * A + b * B + c * C
  return [[A / det, -(b * i - c * h) / det, (b * f - c * e) / det], [B / det, (a * i - c * g) / det, -(a * f - c * d) / det], [C / det, -(a * h - b * g) / det, (a * e - b * d) / det]]
}

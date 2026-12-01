// Illustrative play simulation (NOT tracking data). Units: yards and seconds. Offense faces +x; the line of scrimmage is x = 50.
// Routes are rounded polylines walked at a physical speed with dips at each cut; man defenders chase with limited acceleration.

export type V = [number, number]
export type Role = 'OL' | 'DL' | 'LB' | 'CB' | 'S' | 'QB' | 'RB' | 'TE' | 'WR'
export type PlayerDef = { id: string; role: Role; side: 'off' | 'def'; start: V; tag?: number }
export type Sample = { t: number; pos: Record<string, V>; ball: V; ballLift: number; caught: boolean }

export const SNAP = 0.5
export const T_THROW = 2.3
export const T_CATCH = 3.55
export const DURATION = 5.2
const DT = 1 / 120
const dist = (a: V, b: V) => Math.hypot(a[0] - b[0], a[1] - b[1])

/** Sample a polyline with rounded corners (quadratic Bezier of radius r at each interior vertex). */
export function roundedPath(pts: V[], r = 1.3, step = 0.05): V[] {
  if (pts.length < 3) return densify(pts, step)
  const out: V[] = [pts[0]]
  for (let i = 1; i < pts.length - 1; i++) {
    const a = pts[i - 1], b = pts[i], c = pts[i + 1]
    const la = dist(a, b), lc = dist(b, c)
    const rr = Math.min(r, la / 2, lc / 2)
    const p1: V = [b[0] + ((a[0] - b[0]) / la) * rr, b[1] + ((a[1] - b[1]) / la) * rr]
    const p2: V = [b[0] + ((c[0] - b[0]) / lc) * rr, b[1] + ((c[1] - b[1]) / lc) * rr]
    out.push(p1)
    for (let k = 1; k < 8; k++) { const u = k / 8; out.push([(1 - u) ** 2 * p1[0] + 2 * (1 - u) * u * b[0] + u ** 2 * p2[0], (1 - u) ** 2 * p1[1] + 2 * (1 - u) * u * b[1] + u ** 2 * p2[1]]) }
    out.push(p2)
  }
  out.push(pts[pts.length - 1])
  return densify(out, step)
}
function densify(pts: V[], step: number): V[] {
  const out: V[] = [pts[0]]
  for (let i = 1; i < pts.length; i++) {
    const d = dist(pts[i - 1], pts[i]); const n = Math.max(1, Math.round(d / step))
    for (let k = 1; k <= n; k++) out.push([pts[i - 1][0] + ((pts[i][0] - pts[i - 1][0]) * k) / n, pts[i - 1][1] + ((pts[i][1] - pts[i - 1][1]) * k) / n])
  }
  return out
}

/** Heading change (degrees) at each interior vertex of the ORIGINAL waypoints: how sharp each cut is. */
export function cutAngles(pts: V[]): number[] {
  const out: number[] = []
  for (let i = 1; i < pts.length - 1; i++) {
    const a = Math.atan2(pts[i][1] - pts[i - 1][1], pts[i][0] - pts[i - 1][0]), b = Math.atan2(pts[i + 1][1] - pts[i][1], pts[i + 1][0] - pts[i][0])
    let d = Math.abs(b - a) * (180 / Math.PI); if (d > 180) d = 360 - d; out.push(d)
  }
  return out
}

type Route = { waypoints: V[]; speed: number; delay?: number; radius?: number }
export const ROUTES: Record<string, Route> = {
  X: { waypoints: [[49.6, 11.5], [59.8, 11.2], [74, 25]], speed: 8.8 },                 // post: stem, then 45 degrees to the middle
  SLOT: { waypoints: [[48.6, 36], [57, 36.2], [69.5, 47.2]], speed: 8.3 },              // corner
  Z: { waypoints: [[49.6, 43.5], [61.2, 43.6], [59.4, 41.4]], speed: 8.0, radius: 0.7 },// curl
  TE: { waypoints: [[49.4, 31], [52.4, 32], [70, 33.8]], speed: 7.2, delay: 0.15 },     // seam
  RB: { waypoints: [[44.4, 29.6], [46.8, 34], [52, 40]], speed: 6.4, delay: 0.1 },      // swing
  QB: { waypoints: [[44, 26.7], [42.1, 26.7]], speed: 3.2 },                              // drop
}

export const PLAYERS: PlayerDef[] = [
  ...[24.1, 25.5, 26.8, 28.1, 29.4].map((y, i): PlayerDef => ({ id: `OL${i}`, role: 'OL', side: 'off', start: [49.4, y] })),
  { id: 'QB', role: 'QB', side: 'off', start: [44, 26.7], tag: 12 }, { id: 'RB', role: 'RB', side: 'off', start: [44.4, 29.6] }, { id: 'TE', role: 'TE', side: 'off', start: [49.4, 31] },
  { id: 'X', role: 'WR', side: 'off', start: [49.6, 11.5], tag: 14 }, { id: 'SLOT', role: 'WR', side: 'off', start: [48.6, 36], tag: 27 }, { id: 'Z', role: 'WR', side: 'off', start: [49.6, 43.5], tag: 9 },
  ...[24.8, 26.2, 27.4, 28.8].map((y, i): PlayerDef => ({ id: `DL${i}`, role: 'DL', side: 'def', start: [50.9, y] })),
  { id: 'LB0', role: 'LB', side: 'def', start: [55, 22.5] }, { id: 'LB2', role: 'LB', side: 'def', start: [55, 31.4] },
  { id: 'CB1', role: 'CB', side: 'def', start: [52.6, 11.2], tag: 31 }, { id: 'CB2', role: 'CB', side: 'def', start: [52.6, 43.2], tag: 22 }, { id: 'NICK', role: 'CB', side: 'def', start: [53.6, 37], tag: 24 },
  { id: 'S1', role: 'S', side: 'def', start: [63, 19] }, { id: 'S2', role: 'S', side: 'def', start: [63, 36] },
]
export const MAN: Record<string, string> = { CB1: 'X', CB2: 'Z', NICK: 'SLOT' }

type Walker = { path: V[]; cum: number[]; corners: number[]; v: number; delay: number }
function walker(r: Route): Walker {
  const path = roundedPath(r.waypoints, r.radius ?? 1.3)
  const cum = [0]; for (let i = 1; i < path.length; i++) cum.push(cum[i - 1] + dist(path[i - 1], path[i]))
  // arc-length position of each original interior vertex (where the player cuts)
  const corners = r.waypoints.slice(1, -1).map((w) => { let b = 0, bd = 1e9; path.forEach((p, i) => { const d = dist(p, w); if (d < bd) { bd = d; b = i } }); return cum[b] })
  return { path, cum, corners, v: r.speed, delay: SNAP + (r.delay ?? 0) }
}
function at(w: Walker, s: number): V {
  const total = w.cum[w.cum.length - 1]; s = Math.max(0, Math.min(total, s))
  let lo = 0, hi = w.cum.length - 1
  while (lo < hi - 1) { const m = (lo + hi) >> 1; if (w.cum[m] <= s) lo = m; else hi = m }
  const f = (s - w.cum[lo]) / Math.max(1e-9, w.cum[hi] - w.cum[lo])
  return [w.path[lo][0] + (w.path[hi][0] - w.path[lo][0]) * f, w.path[lo][1] + (w.path[hi][1] - w.path[lo][1]) * f]
}

export type Play = { at: (t: number) => Sample; separation: (receiver: string, t: number) => number; breakTime: (receiver: string) => number; speedOf: (id: string, t: number) => number; samples: Sample[] }

let cached: Play | null = null
export function buildPlay(): Play {
  if (cached) return cached
  const walkers: Record<string, Walker> = Object.fromEntries(Object.entries(ROUTES).map(([k, r]) => [k, walker(r)]))
  // walk each route with speed that ramps up from rest and dips at every cut
  const track: Record<string, V[]> = {}
  const n = Math.ceil(DURATION / DT) + 1
  for (const [k, w] of Object.entries(walkers)) {
    const pts: V[] = []; let s = 0; const total = w.cum[w.cum.length - 1]
    for (let i = 0; i < n; i++) {
      const t = i * DT, u = t - w.delay
      if (u > 0 && s < total) {
        const accel = 1 - Math.exp(-u / 0.38)
        const dc = Math.min(...w.corners.map((c) => Math.abs(c - s)), 99)
        const dip = 1 - 0.32 * Math.exp(-((dc / 1.15) ** 2))
        s += w.v * accel * dip * DT
      }
      pts.push(at(w, s))
    }
    track[k] = pts
  }
  const breakAt: Record<string, number> = {}
  for (const [k, w] of Object.entries(walkers)) { const c = w.corners[0]; if (c !== undefined) { const pts = track[k]; let bi = 0; for (let i = 0; i < pts.length; i++) { const d = dist(pts[i], at(w, c)); if (d < dist(pts[bi], at(w, c))) bi = i } breakAt[k] = bi * DT } }
  const get = (k: string, i: number): V => track[k][Math.max(0, Math.min(n - 1, i))]
  // defenders: simulate at fixed dt with acceleration-limited pursuit
  const D: Record<string, V[]> = {}; const vel: Record<string, V> = {}
  for (const p of PLAYERS.filter((q) => q.side === 'def')) { D[p.id] = [p.start]; vel[p.id] = [0, 0] }
  const target = (p: PlayerDef, i: number, t: number): { to: V; vmax: number } => {
    if (MAN[p.id]) {
      // Man coverage: hold a cushion in front of the receiver that shrinks as he closes, then turn and trail after his break (hips turn late).
      const r = MAN[p.id]; const bt = breakAt[r] ?? 99
      const sm = (x: number) => { const k = Math.min(1, Math.max(0, x)); return k * k * (3 - 2 * k) }
      const pre = 2.9 - 1.3 * sm((t - SNAP) / 1.3)                       // 2.9 yd ahead at the snap, 1.6 yd by the top of the stem
      const post = sm((t - bt - 0.15) / 0.6)                              // 0 before the break, 1 once he has turned
      const hesitate = t > bt - 0.05 && t < bt + 0.8 ? 0.26 * Math.sin(Math.PI * Math.min(1, (t - bt + 0.05) / 0.85)) : 0
      const rp = get(r, i - Math.round(hesitate / DT))   // position lag applies only while he is turning
      const cushion = pre * (1 - post) - 0.5 * post
      return { to: [rp[0] + cushion, rp[1] + (26.7 - rp[1]) * 0.035], vmax: 9.4 }
    }
    if (p.role === 'DL') { const k = Math.min(1, Math.max(0, (t - SNAP) / 2.2)); return { to: [p.start[0] - 0.5 * k, p.start[1] + 0.35 * Math.sin(t * 2.2 + p.start[1])], vmax: 3 } }
    if (p.role === 'LB') {
      const centre: V = [58.2, p.start[1] + (26.7 - p.start[1]) * 0.15]; const k = Math.min(1, Math.max(0, (t - SNAP) / 1.1))
      const near = (['TE', 'RB'] as const).map((r) => get(r, i)).sort((a, b) => dist(a, centre) - dist(b, centre))[0]
      const shade = dist(near, centre) < 11 ? 0.32 : 0.05
      return { to: [p.start[0] + (centre[0] - p.start[0]) * k + (near[0] - centre[0]) * shade * k, p.start[1] + (centre[1] - p.start[1]) * k + (near[1] - centre[1]) * shade * k], vmax: 6.2 }
    }
    // deep safeties: back-pedal to a deep half, then shade toward the nearest vertical route
    const home: V = [p.id === 'S1' ? 68.5 : 68.5, p.id === 'S1' ? 15.5 : 38]; const k = Math.min(1, Math.max(0, (t - SNAP) / 1.5))
    const rs = ['X', 'SLOT', 'TE', 'Z'].map((r) => get(r, i)).sort((a, b) => dist(a, home) - dist(b, home))[0]
    const sh = Math.min(0.5, Math.max(0, (t - 1.2) / 3))
    return { to: [p.start[0] + (home[0] - p.start[0]) * k + (rs[0] - 68) * 0.18 * sh, p.start[1] + (home[1] - p.start[1]) * k + (rs[1] - home[1]) * 0.45 * sh], vmax: 7.4 }
  }
  for (let i = 1; i < n; i++) {
    const t = i * DT
    for (const p of PLAYERS.filter((q) => q.side === 'def')) {
      const cur = D[p.id][i - 1], v = vel[p.id]
      const { to, vmax } = target(p, i, t)
      let des: V = [(to[0] - cur[0]) * 9, (to[1] - cur[1]) * 9]
      const sp = Math.hypot(des[0], des[1]); if (sp > vmax) des = [(des[0] / sp) * vmax, (des[1] / sp) * vmax]
      const dv: V = [des[0] - v[0], des[1] - v[1]]; const dm = Math.hypot(dv[0], dv[1]); const amax = 11 * DT
      const f = dm > amax ? amax / dm : 1
      vel[p.id] = [v[0] + dv[0] * f, v[1] + dv[1] * f]
      D[p.id].push([cur[0] + vel[p.id][0] * DT, cur[1] + vel[p.id][1] * DT])
    }
  }
  const off = (id: string, i: number): V => {
    if (track[id]) return get(id, i)
    const p = PLAYERS.find((q) => q.id === id)!
    if (p.role === 'OL') { const k = Math.min(1, Math.max(0, (i * DT - SNAP) / 1.6)); return [p.start[0] - 0.7 * k, p.start[1] + 0.18 * Math.sin(i * DT * 2 + p.start[1])] }
    return p.start
  }
  const samples: Sample[] = []
  for (let i = 0; i < n; i++) {
    const t = i * DT; const pos: Record<string, V> = {}
    for (const p of PLAYERS) pos[p.id] = p.side === 'off' ? off(p.id, i) : D[p.id][i]
    const catchPos = pos.X
    let ball: V = pos.QB, lift = 0, caught = false
    if (t >= T_THROW && t < T_CATCH) { const f = (t - T_THROW) / (T_CATCH - T_THROW); const tc = get('X', Math.round(T_CATCH / DT)); const from = get('QB', Math.round(T_THROW / DT)); ball = [from[0] + (tc[0] - from[0]) * f, from[1] + (tc[1] - from[1]) * f]; lift = Math.sin(Math.PI * f) }
    else if (t >= T_CATCH) { ball = catchPos; caught = true }
    samples.push({ t, pos, ball, ballLift: lift, caught })
  }
  const idx = (t: number) => Math.max(0, Math.min(n - 1, Math.round(t / DT)))
  cached = {
    samples, at: (t) => samples[idx(t)],
    separation: (r, t) => { const m = Object.entries(MAN).find(([, v]) => v === r)?.[0]; const s = samples[idx(t)]; return m ? dist(s.pos[r], s.pos[m]) : NaN },
    breakTime: (r) => breakAt[r] ?? NaN,
    speedOf: (id, t) => { const a = samples[idx(t)].pos[id], b = samples[idx(t + 0.1)].pos[id]; return dist(a, b) / 0.1 },
  }
  return cached
}

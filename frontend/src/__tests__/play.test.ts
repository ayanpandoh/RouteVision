import { describe, expect, it } from 'vitest'
import { buildPlay, cutAngles, DURATION, PLAYERS, ROUTES, roundedPath, T_CATCH } from '../landing/sim/play'

describe('illustrative play simulation', () => {
  const play = buildPlay()
  it('has 22 players, 11 per side', () => {
    expect(PLAYERS).toHaveLength(22); expect(PLAYERS.filter((p) => p.side === 'off')).toHaveLength(11); expect(PLAYERS.filter((p) => p.side === 'def')).toHaveLength(11)
  })
  it('routes contain deliberate cuts of at least 35 degrees', () => {
    for (const r of ['X', 'SLOT', 'Z']) expect(Math.max(...cutAngles(ROUTES[r].waypoints))).toBeGreaterThan(35)
    expect(Math.max(...cutAngles(ROUTES.X.waypoints))).toBeGreaterThan(40)
  })
  it('rounded corners keep endpoints and are longer than 0 everywhere', () => {
    const p = roundedPath([[0, 0], [10, 0], [10, 10]], 1.5)
    expect(p[0]).toEqual([0, 0]); expect(p[p.length - 1]).toEqual([10, 10]); expect(p.length).toBeGreaterThan(100)
  })
  it('nobody exceeds a physically plausible speed and everyone stays near the field', () => {
    for (let t = 0.2; t < DURATION; t += 0.1) for (const p of PLAYERS) { expect(play.speedOf(p.id, t)).toBeLessThan(11.5) }
    for (const s of play.samples.filter((_, i) => i % 30 === 0)) for (const p of PLAYERS) { const [x, y] = s.pos[p.id]; expect(x).toBeGreaterThan(30); expect(x).toBeLessThan(85); expect(y).toBeGreaterThan(2); expect(y).toBeLessThan(52) }
  })
  it('receivers slow at the cut and then re-accelerate', () => {
    const bt = play.breakTime('X'); expect(bt).toBeGreaterThan(1)
    expect(play.speedOf('X', bt)).toBeLessThan(play.speedOf('X', bt - 0.8) * 0.95)
    expect(play.speedOf('X', bt + 0.9)).toBeGreaterThan(play.speedOf('X', bt))
  })
  it('man defenders trail and separation opens at the break', () => {
    const bt = play.breakTime('X')
    const before = play.separation('X', bt - 0.4), atCatch = play.separation('X', T_CATCH)
    expect(before).toBeGreaterThan(0.8); expect(before).toBeLessThan(5); expect(atCatch).toBeGreaterThan(before - 0.5)
    expect(Math.max(...[0.5, 1, 1.5, 2, 2.5, 3, 3.5].map((t) => play.separation('X', t)))).toBeGreaterThan(2)
  })
  it('the ball is thrown to the receiver and ends in his hands', () => {
    const end = play.at(DURATION); expect(end.caught).toBe(true)
    expect(Math.hypot(end.ball[0] - end.pos.X[0], end.ball[1] - end.pos.X[1])).toBeLessThan(0.01)
  })
  it('is deterministic', () => { expect(buildPlay().at(2.5).pos.X).toEqual(play.at(2.5).pos.X) })
})

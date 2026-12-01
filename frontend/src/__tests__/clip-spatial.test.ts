import { expect, it } from 'vitest'
import { trackSegments } from '../landing/ClipSpatial'
import type { Demo } from '../landing/data'
it('uses actual box foot points and keeps missing observations disconnected', () => {
  const d = { frames: [[[7, 10, 0, 30, 40]], [], [[7, 20, 0, 40, 55]], [[8, 1, 1, 2, 2]]] } as unknown as Demo
  expect(trackSegments(d, 7, 3)).toEqual([[[20, 40]], [[30, 55]]])
  expect(trackSegments(d, 7, 0)).toEqual([[[20, 40]]])
  expect(trackSegments(d, 99, 3)).toEqual([])
})

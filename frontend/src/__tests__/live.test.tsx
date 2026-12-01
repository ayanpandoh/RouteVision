import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { ApiGuard, useApiOnline } from '../components/ApiGuard'
import LiveAnalysis from '../pages/LiveAnalysis'
import { checkFile, liveConfigured } from '../lib/live'

afterEach(() => vi.unstubAllGlobals())

it('advisory file checks reject wrong type, size and duration', () => {
  const ok = new File(['x'], 'a.mp4', { type: 'video/mp4' })
  expect(checkFile(ok, 10)).toBeNull()
  expect(checkFile(new File(['x'], 'a.txt', { type: 'text/plain' }), 1)).toMatch(/MP4/)
  expect(checkFile(ok, 60)).toMatch(/longer/)
  const big = new File(['x'], 'b.mp4', { type: 'video/mp4' }); Object.defineProperty(big, 'size', { value: 500 * 1024 * 1024 })
  expect(checkFile(big, 5)).toMatch(/larger/)
})

it('live analysis explains demo mode when no services are configured and points to the demo', () => {
  expect(liveConfigured()).toBe(false)
  render(<LiveAnalysis go={() => undefined} />)
  expect(screen.getByText(/not connected in this deployment/i)).toBeInTheDocument()
  expect(screen.getByRole('button', { name: /Open the demo play/ })).toBeInTheDocument()
})

function Probe() { const ok = useApiOnline(); return ok ? <p>online</p> : <ApiGuard go={() => undefined} /> }

it('analysis pages show a clear notice instead of failing when the API is unreachable', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('offline')))
  render(<Probe />)
  await waitFor(() => expect(screen.getByText(/analysis API is not connected/i)).toBeInTheDocument())
})

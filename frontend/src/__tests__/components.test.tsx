import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from '../App'
import { Segmented, Tag } from '../components/ui'

afterEach(() => { vi.unstubAllGlobals(); window.location.hash = '' })

describe('primitives', () => {
  it('status tags always carry a word, never colour alone', () => {
    render(<Tag tone="bad">Experimental</Tag>)
    expect(screen.getByText('Experimental')).toBeInTheDocument()
  })
  it('segmented control exposes pressed state and reports changes', () => {
    const on = vi.fn()
    render(<Segmented value="a" onChange={on} options={[{ id: 'a', label: 'A' }, { id: 'b', label: 'B' }]} />)
    expect(screen.getByRole('button', { name: 'A' })).toHaveAttribute('aria-pressed', 'true')
    fireEvent.click(screen.getByRole('button', { name: 'B' })); expect(on).toHaveBeenCalledWith('b')
  })
})

const ok = (body: unknown) => Promise.resolve({ ok: true, json: () => Promise.resolve(body) } as Response)
function stubApi(routes: Record<string, unknown>) {
  vi.stubGlobal('fetch', vi.fn((url: string) => { const k = Object.keys(routes).find((r) => url.startsWith(r)); return k ? ok(routes[k]) : Promise.resolve({ ok: false, status: 404, statusText: 'nf', json: () => Promise.resolve({ detail: 'nf' }) } as Response) }))
}

describe('app shell', () => {
  it('shows the four-item navigation and an empty state when there is no footage', async () => {
    window.location.hash = '#/workspace/film'
    stubApi({ '/api/health': { ok: true, device: 'cpu', paths: {} }, '/api/models': { detectors: [], trackers: [] }, '/api/clips': [] })
    render(<App />)
    for (const n of ['Film Room', 'Player Analysis', 'Model Evaluation', 'Settings']) expect(screen.getByRole('button', { name: n })).toBeInTheDocument()
    await waitFor(() => expect(screen.getAllByText('No footage').length).toBeGreaterThanOrEqual(2))   // toolbar select + empty state
    expect(screen.getByRole('button', { name: 'Run' })).toBeDisabled()
  })
  it('model evaluation renders only the numbers the API returned', async () => {
    stubApi({ '/api/health': { ok: true, device: 'cpu', paths: {} }, '/api/models': { detectors: [], trackers: [] }, '/api/clips': [],
      '/api/evaluation': { eval: { baseline: { precision: 0.5, recall: 0.5, mAP50: 0.4, mAP50_95: 0.2, weights: 'base.pt', split: 'test', imgsz: 640 }, finetuned: { precision: 0.9, recall: 0.8, mAP50: 0.7, mAP50_95: 0.3, weights: 'ft.pt', split: 'test', imgsz: 640 } },
        manifest: null, benchmark: [], track_stats: [], limitations: ['**Tiny dataset.** Small.'], metrics: [['precision', 'Precision'], ['mAP50', 'mAP50']], status: [{ stage: 'Player detection', level: 'validated', detail: 'ok' }] } })
    window.location.hash = '#/evaluation'
    render(<App />)
    await waitFor(() => expect(screen.getAllByText('0.900').length).toBe(2))   // chart label + table cell
    expect(screen.getAllByText('0.500').length).toBeGreaterThan(0)
    expect(screen.getByText('Tiny dataset.')).toBeInTheDocument()
    expect(screen.getByText('No dataset manifest')).toBeInTheDocument()   // missing data is stated, not invented
  })
})

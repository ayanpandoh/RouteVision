import '@testing-library/jest-dom/vitest'

// jsdom has no layout engine: give charts a ResizeObserver and a fixed size so they render.
class RO { cb: ResizeObserverCallback; constructor(cb: ResizeObserverCallback) { this.cb = cb } observe(el: Element) { this.cb([{ target: el, contentRect: { width: 600, height: 200 } } as ResizeObserverEntry], this as unknown as ResizeObserver) } unobserve() {} disconnect() {} }
globalThis.ResizeObserver = RO as unknown as typeof ResizeObserver

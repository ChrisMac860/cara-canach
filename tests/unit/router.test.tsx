import { afterEach, describe, expect, it, vi } from 'vitest'
import { render } from 'preact'
import { RouterOutlet, routeFromHash } from '../../src/ui/router'

describe('routeFromHash', () => {
  it('maps an empty hash to landing', () => {
    expect(routeFromHash('')).toBe('landing')
  })

  it('maps #app to app', () => {
    expect(routeFromHash('#app')).toBe('app')
  })

  it('maps #help to help', () => {
    expect(routeFromHash('#help')).toBe('help')
  })

  it('maps an unrecognised hash back to landing', () => {
    expect(routeFromHash('#nope')).toBe('landing')
  })

  it('tolerates a bare "#/app" style hash', () => {
    expect(routeFromHash('#/app')).toBe('app')
  })
})

describe('RouterOutlet', () => {
  let container: HTMLDivElement | null = null

  function mount(hash: string) {
    window.location.hash = hash
    container = document.createElement('div')
    document.body.appendChild(container)
    render(<RouterOutlet />, container)
    return container
  }

  afterEach(() => {
    if (container) {
      render(null, container)
      container.remove()
      container = null
    }
  })

  it('renders the Landing page at the root route', () => {
    const el = mount('')
    expect(el.querySelector('h1')?.textContent).toContain('sort your statements')
  })

  it('renders the App page at #app', () => {
    const el = mount('#app')
    expect(el.querySelector('h1')?.textContent).toContain('wizard')
  })

  it('renders the Help page at #help', () => {
    const el = mount('#help')
    expect(el.querySelector('h1')?.textContent).toBe('Help')
  })

  it('re-renders when the hash changes after mount', async () => {
    const el = mount('')

    // Preact's useEffect (which is where our hashchange listener gets
    // attached) runs asynchronously after paint, not synchronously after
    // render. Poll — re-firing the event each attempt — instead of guessing
    // a fixed delay, so the test is robust rather than timing-sensitive.
    await vi.waitFor(
      () => {
        window.location.hash = '#help'
        window.dispatchEvent(new HashChangeEvent('hashchange'))
        expect(el.querySelector('h1')?.textContent).toBe('Help')
      },
      { timeout: 2000, interval: 20 },
    )
  })
})

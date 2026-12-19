// @vitest-environment jsdom
//
// The machine's load band: shown only while the machine is over the load line (narrow / stop), as one line with the
// load against the line; the bundles (at most three) start folded and open under the line on a tap; read once at the
// front and then once a minute while the screen is shown.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, act, cleanup, fireEvent } from '@testing-library/react'
import { setLang } from '../../../src/state/locale.js'

const apiFetch = vi.fn()
vi.mock('../../../src/_common/api.js', () => ({ apiFetch: (...args) => apiFetch(...args) }))

const { default: MachineLoadBand, MachineLoadBandView } = await import('../../../src/features/machine-load/MachineLoadBand.jsx')
const { READ_INTERVAL_MS } = await import('../../../src/features/machine-load/useMachineLoad.js')

function bundle(name, extra = {}) {
  return { outside: false, name, tab: `ses_${name}`, cpu_percent: 180.4, age_seconds: 900, ...extra }
}

function answer(state, top = [bundle('load band')]) {
  return { state, at: '2026-12-07T19:00:00+09:00', cores: 8, line: 6, load1: 13.24, load5: 9.8,
           tab_load: 0.04, outside_load: 6.5, top }
}

const band = (container) => container.querySelector('[data-testid="machine-load-band"]')
const bundles = (container) => container.querySelector('[data-testid="machine-load-bundles"]')
const toggle = (container) => container.querySelector('button')
const open = (container) => fireEvent.click(toggle(container))

beforeEach(() => setLang('ja'))
afterEach(() => cleanup())

describe('MachineLoadBandView', () => {
  it.each([['narrow', '制限'], ['stop', '停止']])('shows the state and the load against the line in one line in %s', (state, word) => {
    const { container } = render(<MachineLoadBandView answer={answer(state)} />)
    expect(band(container).dataset.state).toBe(state)
    expect(band(container).className).toContain(`machine-load-${state}`)
    expect(container.textContent).toContain(word)
    expect(container.textContent).toContain('負荷 6.5 / 線 6.0')
    expect(container.querySelectorAll('.machine-load-row')).toHaveLength(1)
  })

  it('starts folded, opens the bundles under the line on a tap and folds them on the next', () => {
    const { container } = render(<MachineLoadBandView answer={answer('stop')} />)
    expect(toggle(container).getAttribute('aria-expanded')).toBe('false')
    expect(toggle(container).textContent).toContain('▸')
    expect(bundles(container)).toBeNull()
    open(container)
    expect(toggle(container).getAttribute('aria-expanded')).toBe('true')
    expect(toggle(container).textContent).toContain('▾')
    expect(bundles(container).textContent).toBe('load band 180% 15 分')
    expect(toggle(container).getAttribute('aria-controls')).toBe(bundles(container).id)
    open(container)
    expect(bundles(container)).toBeNull()
  })

  it.each([['under'], ['unknown'], [null]])('shows nothing in %s', (state) => {
    const { container } = render(<MachineLoadBandView answer={state ? answer(state) : null} />)
    expect(band(container)).toBeNull()
  })

  it('has nothing to open without bundles, and opens the first three of more', () => {
    const { container, rerender } = render(<MachineLoadBandView answer={answer('stop', [])} />)
    expect(band(container)).toBeTruthy()
    expect(toggle(container)).toBeNull()
    expect(container.textContent).not.toContain('▸')
    const many = ['a', 'b', 'c', 'd', 'e'].map((name) => bundle(name))
    rerender(<MachineLoadBandView answer={answer('stop', many)} />)
    open(container)
    expect(bundles(container).textContent.split(' ・ ').map((text) => text.split(' ')[0])).toEqual(['a', 'b', 'c'])
  })

  it('names a bundle outside the tabs, an age over an hour, and leaves out what the watch did not know', () => {
    const top = [bundle('Microsoft Word', { outside: true, age_seconds: 4800 }),
      bundle('x', { cpu_percent: null, age_seconds: null })]
    const { container } = render(<MachineLoadBandView answer={{ ...answer('narrow', top), line: null }} />)
    expect(container.textContent).toContain('負荷 6.5')
    expect(container.textContent).not.toContain('線')
    open(container)
    expect(bundles(container).textContent).toBe('タブの外: Microsoft Word 180% 1 時間 20 分 ・ x')
  })
})

describe('MachineLoadBand reads', () => {
  let hidden = false
  beforeEach(() => {
    vi.useFakeTimers()
    hidden = false
    Object.defineProperty(document, 'hidden', { configurable: true, get: () => hidden })
    apiFetch.mockReset()
    apiFetch.mockResolvedValue({ ok: true, json: async () => answer('stop') })
  })
  afterEach(() => vi.useRealTimers())

  const settle = () => act(async () => { await Promise.resolve(); await Promise.resolve() })

  it('reads at once, then once a minute, and draws the answer', async () => {
    const { container } = render(<MachineLoadBand />)
    await settle()
    expect(apiFetch).toHaveBeenCalledTimes(1)
    expect(apiFetch).toHaveBeenCalledWith('/machine-load')
    expect(band(container)).toBeTruthy()
    await act(async () => { vi.advanceTimersByTime(READ_INTERVAL_MS - 1) })
    expect(apiFetch).toHaveBeenCalledTimes(1)
    await act(async () => { vi.advanceTimersByTime(1) })
    expect(apiFetch).toHaveBeenCalledTimes(2)
  })

  it('goes when the answer comes back under the line', async () => {
    const { container } = render(<MachineLoadBand />)
    await settle()
    expect(band(container)).toBeTruthy()
    apiFetch.mockResolvedValue({ ok: true, json: async () => answer('under') })
    await act(async () => { vi.advanceTimersByTime(READ_INTERVAL_MS) })
    await settle()
    expect(band(container)).toBeNull()
  })

  it('stops reading while hidden and reads again when the screen comes to the front', async () => {
    render(<MachineLoadBand />)
    await settle()
    hidden = true
    act(() => { document.dispatchEvent(new Event('visibilitychange')) })
    await act(async () => { vi.advanceTimersByTime(READ_INTERVAL_MS * 3) })
    expect(apiFetch).toHaveBeenCalledTimes(1)
    hidden = false
    act(() => { document.dispatchEvent(new Event('visibilitychange')) })
    await settle()
    expect(apiFetch).toHaveBeenCalledTimes(2)
  })

  it('keeps the last answer when a read fails', async () => {
    const { container } = render(<MachineLoadBand />)
    await settle()
    apiFetch.mockRejectedValue(new Error('offline'))
    await act(async () => { vi.advanceTimersByTime(READ_INTERVAL_MS) })
    await settle()
    expect(band(container)).toBeTruthy()
  })
})

// @vitest-environment jsdom
//
// The button at the top of the tab list that moves the iPhone app to another backend.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'

const input = vi.hoisted(() => ({ isVoiceInputOn: vi.fn(() => false), stopVoiceInput: vi.fn(async () => {}) }))
vi.mock('../../../src/features/voice/voiceInput.js', () => input)

const { ServerSwitch, FAILED_NOTICE_MS } = await import('../../../src/features/session-drawer/ServerSwitch.jsx')
const { LAST_WORDS_LIMIT_MS } = await import('../../../src/features/session-drawer/leaveScreen.js')
const { setAttachments } = await import('../../../src/state/ephemeral.js')
const { tRaw } = await import('../../../src/i18n/t.js')

const TWO = [{ name: 'Alpha', url: 'https://alpha.example.ts.net' }, { name: 'Beta', url: 'https://beta.example.ts.net' }]
let plugin

function app({ servers = TWO, current = 0 } = {}) {
  plugin = { list: vi.fn(async () => ({ servers, current })), open: vi.fn(async () => {}) }
  window.Capacitor = {
    isNativePlatform: () => true, isPluginAvailable: (name) => name === 'Servers', Plugins: { Servers: plugin },
  }
}

const settle = () => act(async () => { await Promise.resolve(); await Promise.resolve() })
const button = () => screen.queryByTestId('drawer-server')

async function shown(options) {
  app(options)
  render(<ServerSwitch />)
  await settle()
}

async function press() {
  fireEvent.click(button())
  await settle()
}

beforeEach(() => {
  input.isVoiceInputOn.mockReturnValue(false)
  input.stopVoiceInput.mockReset()
  input.stopVoiceInput.mockResolvedValue(undefined)
})
afterEach(() => {
  cleanup()
  setAttachments('ses_a', [])
  delete window.Capacitor
  vi.useRealTimers()
})

describe('the button that moves the app to another backend', () => {
  it('shows the name of the server the screen is on and opens the next one', async () => {
    await shown({ current: 1 })
    expect(button().textContent).toBe('Beta')
    await press()
    expect(plugin.open).toHaveBeenCalledWith({ index: 0 })
  })

  it('is absent with one server', async () => {
    await shown({ servers: TWO.slice(0, 1) })
    expect(button()).toBeNull()
  })

  it('is absent in a browser and in an app without the plugin', async () => {
    delete window.Capacitor
    render(<ServerSwitch />)
    await settle()
    expect(button()).toBeNull()
    window.Capacitor = { isNativePlatform: () => true, isPluginAvailable: () => false, Plugins: {} }
    cleanup()
    render(<ServerSwitch />)
    await settle()
    expect(button()).toBeNull()
  })

  it('says the server cannot be reached and stays usable when it does not answer', async () => {
    await shown()
    vi.useFakeTimers()
    plugin.open.mockRejectedValue(Object.assign(new Error('no answer'), { code: 'unreachable' }))
    await press()
    expect(screen.getByTestId('drawer-server-failed').textContent).toBe(tRaw('servers.unreachable', { name: 'Beta' }))
    expect(button().disabled).toBe(false)
    await act(async () => { vi.advanceTimersByTime(FAILED_NOTICE_MS) })
    expect(screen.queryByTestId('drawer-server-failed')).toBeNull()
  })

  it('moves only after the last words of the input-only listening are in', async () => {
    await shown()
    input.isVoiceInputOn.mockReturnValue(true)
    let written
    input.stopVoiceInput.mockReturnValue(new Promise((resolve) => { written = resolve }))
    await press()
    expect(plugin.open).not.toHaveBeenCalled()
    written()
    await settle()
    expect(plugin.open).toHaveBeenCalledWith({ index: 1 })
  })

  it.each([['yes', 1], ['no', 0]])('asks when the words take too long, and moves on "%s" %i time(s)', async (answer, moves) => {
    await shown()
    vi.useFakeTimers()
    input.isVoiceInputOn.mockReturnValue(true)
    input.stopVoiceInput.mockReturnValue(new Promise(() => {}))
    fireEvent.click(button())
    await act(async () => { await vi.advanceTimersByTimeAsync(LAST_WORDS_LIMIT_MS) })
    expect(screen.getByText(tRaw('servers.words_pending'))).toBeTruthy()
    fireEvent.click(screen.getByText(tRaw(`confirm.${answer}`)))
    await act(async () => { await vi.advanceTimersByTimeAsync(0) })
    expect(plugin.open).toHaveBeenCalledTimes(moves)
  })

  it.each([['yes', 1], ['no', 0]])('asks once about unsent attachments, and moves on "%s" %i time(s)', async (answer, moves) => {
    setAttachments('ses_a', [{ id: 'picture' }])
    input.isVoiceInputOn.mockReturnValue(true)
    await shown()
    await press()
    expect(screen.getByText(tRaw('servers.attachments_lost'))).toBeTruthy()
    fireEvent.click(screen.getByText(tRaw(`confirm.${answer}`)))
    await settle()
    expect(plugin.open).toHaveBeenCalledTimes(moves)
    // declined: the listening goes on as it was
    expect(input.stopVoiceInput).toHaveBeenCalledTimes(moves)
  })
})

// @vitest-environment jsdom
//
// Moving the iPhone app to another backend: the button at the top of the tab list, and a link the app asks the screen
// about (`leave`). The question of both is shown by a part that is always mounted.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'

const input = vi.hoisted(() => ({ isVoiceInputOn: vi.fn(() => false), stopVoiceInput: vi.fn(async () => {}) }))
vi.mock('../../../src/features/voice/voiceInput.js', () => input)

const { ServerSwitch, FAILED_NOTICE_MS } = await import('../../../src/features/session-drawer/ServerSwitch.jsx')
const { LeaveAsk } = await import('../../../src/features/session-drawer/LeaveAsk.jsx')
const { LAST_WORDS_LIMIT_MS, _resetForTest } = await import('../../../src/features/session-drawer/leaveScreen.js')
const { setAttachments } = await import('../../../src/state/ephemeral.js')
const { tRaw } = await import('../../../src/i18n/t.js')

const TWO = [{ name: 'Alpha', url: 'https://alpha.example.ts.net' }, { name: 'Beta', url: 'https://beta.example.ts.net' }]
let plugin
let leave   // fires the app's `leave` event

function app({ servers = TWO, current = 0 } = {}) {
  plugin = {
    list: vi.fn(async () => ({ servers, current })),
    open: vi.fn(async () => {}),
    stay: vi.fn(async () => {}),
    addListener: vi.fn((name, fire) => { if (name === 'leave') leave = fire; return Promise.resolve({ remove: () => {} }) }),
  }
  window.Capacitor = {
    isNativePlatform: () => true, isPluginAvailable: (name) => name === 'Servers', Plugins: { Servers: plugin },
  }
}

const settle = () => act(async () => { await Promise.resolve(); await Promise.resolve() })
const button = () => screen.queryByTestId('drawer-server')

async function shown(options) {
  app(options)
  render(<><ServerSwitch /><LeaveAsk /></>)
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
  _resetForTest()
  leave = undefined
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

  it('asks too when the listening could not be stopped, and stays usable', async () => {
    await shown()
    input.isVoiceInputOn.mockReturnValue(true)
    input.stopVoiceInput.mockRejectedValue(new Error('the sound part broke'))
    await press()
    fireEvent.click(screen.getByText(tRaw('confirm.no')))
    await settle()
    expect(plugin.open).not.toHaveBeenCalled()
    expect(button().disabled).toBe(false)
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

// the tab list is shut: only the part that is always there is on the screen
async function asked() {
  app()
  render(<LeaveAsk />)
  await settle()
}

const fire = async (event) => {
  await act(async () => { leave(event) })
  await settle()
}

const questions = () => screen.queryAllByText(tRaw('servers.attachments_lost'))

describe('a link for another backend, while the app asks this screen', () => {
  it('opens the server at once when nothing would be lost', async () => {
    await asked()
    await fire({ index: 1 })
    expect(plugin.open).toHaveBeenCalledWith({ index: 1 })
    expect(plugin.stay).not.toHaveBeenCalled()
  })

  it.each([['yes', 1, 0], ['no', 0, 1]])('asks about unsent attachments: "%s" opens %i time(s) and stays %i', async (answer, opens, stays) => {
    setAttachments('ses_a', [{ id: 'picture' }])
    await asked()
    await fire({ index: 1 })
    expect(questions()).toHaveLength(1)
    fireEvent.click(screen.getByText(tRaw(`confirm.${answer}`)))
    await settle()
    expect(plugin.open).toHaveBeenCalledTimes(opens)
    expect(plugin.stay).toHaveBeenCalledTimes(stays)
    expect(questions()).toHaveLength(0)
  })

  it('keeps one question for a later link and opens the server of that one', async () => {
    setAttachments('ses_a', [{ id: 'picture' }])
    await asked()
    await fire({ index: 1 })
    await fire({ index: 2 })
    expect(questions()).toHaveLength(1)
    fireEvent.click(screen.getByText(tRaw('confirm.yes')))
    await settle()
    expect(plugin.open.mock.calls).toEqual([[{ index: 2 }]])
  })

  it('takes the question back, without answering, when no link waits any more', async () => {
    setAttachments('ses_a', [{ id: 'picture' }])
    await asked()
    await fire({ index: 1 })
    await fire({})
    expect(questions()).toHaveLength(0)
    expect(plugin.open).not.toHaveBeenCalled()
    expect(plugin.stay).not.toHaveBeenCalled()
  })

  it('shows one question when the button was asking already, and answers for the link', async () => {
    setAttachments('ses_a', [{ id: 'picture' }])
    await shown()
    await press()
    await fire({ index: 0 })
    expect(questions()).toHaveLength(1)
    fireEvent.click(screen.getByText(tRaw('confirm.yes')))
    await settle()
    expect(plugin.open.mock.calls).toEqual([[{ index: 0 }]])
    expect(button().disabled).toBe(false)
  })
})

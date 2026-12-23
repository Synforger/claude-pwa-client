// @vitest-environment jsdom
//
// What the entry of the screen tells the update check to wait for: the screen is not reloaded to a new build while the
// input-only listening may hold words, and is while it only waits for speech.
import { describe, it, expect, vi } from 'vitest'

let unsent   // what main.jsx hands to the update check
vi.mock('../src/_common/appUpdate.js', () => ({ installUpdateChecks: (options) => { unsent = options.unsent } }))
vi.mock('react-dom/client', () => ({ createRoot: () => ({ render: () => {} }) }))
vi.mock('../src/App.jsx', () => ({ default: () => null }))
vi.mock('../src/features/terminal/Terminal.jsx', () => ({ default: () => null }))
vi.mock('../src/layout/ErrorBoundary.jsx', () => ({ default: () => null }))
vi.mock('../src/transport/lifecycle.ts', () => ({ installListeners: () => {} }))
vi.mock('../src/transport/http.ts', () => ({
  apiFetch: async (path, opts) => ({
    ok: true,
    status: 200,
    json: async () => (path.endsWith('/voice') && !opts?.method
      ? { enabled: true, speaks: false, listen: true, turn: false, conversation: { pause_ms: 700, wait_ms: 3000, unfinished_endings: [], interrupt: true } }
      : {}),
  }),
}))
let finished   // ends the writing out of the last words
let phase      // what the listening says it does now
vi.mock('../src/features/voice/conversation.js', () => ({
  openConversation: async ({ onPhase }) => {
    phase = onPhase
    onPhase('listening')
    return { close: async () => {}, finish: () => new Promise((resolve) => { finished = resolve }) }
  },
}))

await import('../src/main.jsx')
const { startVoiceInput, stopVoiceInput } = await import('../src/features/voice/voiceInput.js')
const { getSnapshot: inputOf } = await import('../src/state/voiceInput.js')

const settle = () => new Promise((resolve) => setTimeout(resolve, 0))

describe('the reload to a new build and the input-only listening', () => {
  it('waits while words may be on their way, not while the microphone is only left on, and is told of each change', async () => {
    globalThis.AudioContext = class { close() { return Promise.resolve() } }
    vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: async () => ({ getTracks: () => [] }) } })
    const told = vi.fn()
    const stopTelling = unsent.subscribe(told)
    expect(unsent.hasAny()).toBe(false)

    startVoiceInput('a')
    expect(inputOf().phase).toBe('starting')
    expect(unsent.hasAny()).toBe(true)
    await vi.waitFor(() => expect(inputOf().phase).toBe('listening'))
    expect(unsent.hasAny()).toBe(false)

    for (const busy of ['talking', 'judging', 'hearing']) {
      phase(busy)
      expect(unsent.hasAny()).toBe(true)
    }
    told.mockClear()
    phase('listening')
    expect(unsent.hasAny()).toBe(false)
    expect(told).toHaveBeenCalled()

    stopVoiceInput()
    await settle()
    expect(inputOf().phase).toBe('hearing')
    expect(unsent.hasAny()).toBe(true)

    told.mockClear()
    finished()
    await settle()
    expect(unsent.hasAny()).toBe(false)
    expect(told).toHaveBeenCalled()

    stopTelling()
    told.mockClear()
    startVoiceInput('a')
    expect(told).not.toHaveBeenCalled()
    stopVoiceInput()
    vi.unstubAllGlobals()
  })
})

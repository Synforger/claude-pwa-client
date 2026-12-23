// @vitest-environment jsdom
//
// The input-only listening inside the iPhone app: the sound comes from the app in pieces (plugin MicInput). The wiring
// of the conversation, the turn taking and the FrameProcessor are the real ones; only the speech model is made up.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'

vi.mock('../../../src/transport/http.ts', () => ({ apiFetch: vi.fn() }))
vi.mock('../../../src/features/voice/audio.js', () => ({ unlockAudio: vi.fn(), playSound: vi.fn() }))
vi.mock('onnxruntime-web/wasm', () => ({ env: { wasm: {} } }))
// the browser's detector must not be made inside the app
vi.mock('@ricky0123/vad-web', () => ({ MicVAD: { new: vi.fn(async () => { throw new Error('MicVAD in the app') }) } }))
// the model: a piece is speech when its first sample is above 0
vi.mock('@ricky0123/vad-web/dist/models', () => ({
  Silero: {
    new: async () => ({
      process: async (piece) => ({ isSpeech: piece[0] > 0 ? 0.9 : 0.01, notSpeech: 0 }),
      reset_state: () => {},
      release: async () => {},
    }),
  },
}))

const { apiFetch } = await import('../../../src/transport/http.ts')
const { startVoiceInput, stopVoiceInput, isVoiceInputOn, _resetForTest } = await import('../../../src/features/voice/voiceInput.js')
const { _resetForTest: resetTalk } = await import('../../../src/features/voice/voice.js')
const { getSnapshot: inputOf } = await import('../../../src/state/voiceInput.js')
const { getSnapshot: spokenOf, takeSpoken } = await import('../../../src/state/spokenText.js')
const { setSessions, setActiveId } = await import('../../../src/state/sessions.js')
const { _resetForTest: resetVoice } = await import('../../../src/state/voice.js')
const { tRaw } = await import('../../../src/i18n/t.js')
const { callUrl } = await import('../../../src/features/voice/nativeCall.js')

const CONVERSATION = { pause_ms: 700, wait_ms: 3000, unfinished_endings: ['、'], interrupt: true }
const ok = (body = {}) => ({ ok: true, status: 200, json: async () => body })
const refusal = (status, code) => ({ ok: false, status, json: async () => ({ detail: { code } }) })
// about a second of speech, and a silence longer than pause_ms (a piece is 32 ms)
const SPEECH_PIECES = 30
const SILENT_PIECES = 30

let app        // the plugin of the app: what was asked of it, and the listeners the screen put on it
let holding    // what the backend answers about the place of the listening screen
let browserMic
let browserSound

// what `status` of the app answers
const COUNTS = { open: true, opens: 1, restarts: 1, pieces: 61, lastTrigger: 'engine_change', openMs: 420 }

function appPlugin() {
  const listeners = {}
  return {
    listeners,
    startError: null,
    start: vi.fn(async function start() {
      if (this.startError) throw Object.assign(new Error('refused'), { code: this.startError })
    }),
    stop: vi.fn(async () => {}),
    status: vi.fn(async () => ({ ...COUNTS })),
    addListener: vi.fn((name, run) => {
      listeners[name] = run
      return Promise.resolve({ remove: async () => { delete listeners[name] } })
    }),
  }
}

const settle = async () => { for (let i = 0; i < 20; i += 1) await new Promise((resolve) => setTimeout(resolve, 0)) }

function encoded(value) {
  const bytes = new Uint8Array(new Float32Array(512).fill(value).buffer)
  return btoa(String.fromCharCode(...bytes))
}

async function hear(value, count) {
  for (let i = 0; i < count; i += 1) app.listeners.piece?.({ samples: encoded(value) })
  await settle()
}

async function say() {
  await hear(0.5, SPEECH_PIECES)
  await hear(0, SILENT_PIECES)
}

async function fromApp(state, reason) {
  app.listeners.state?.({ state, reason })
  await settle()
}

async function listening() {
  startVoiceInput('a')
  await vi.waitFor(() => expect(app.start).toHaveBeenCalled())
  await settle()
}

const records = () => apiFetch.mock.calls
  .filter(([path, opts]) => path === '/log/sw' && opts.jsonBody.stage === 'voice-input:app')
  .map(([, opts]) => opts.jsonBody)
const logged = () => records().map(({ event, reason }) => [event, reason])
const places = () => apiFetch.mock.calls
  .filter(([path, opts]) => path.endsWith('/voice/input') && opts.method === 'POST')
  .map(([, opts]) => !!opts.jsonBody.resume)

beforeEach(() => {
  resetVoice()
  resetTalk()
  _resetForTest()
  for (const sid of Object.keys(spokenOf())) takeSpoken(sid)
  setSessions([{ id: 'a' }, { id: 'b' }])
  setActiveId('a')
  holding = async () => ok()
  apiFetch.mockReset()
  apiFetch.mockImplementation(async (path, opts) => {
    if (path.endsWith('/voice/transcription')) return ok({ text: '聞こえた文' })
    if (path.endsWith('/voice/input') && opts.method === 'POST') return holding()
    if (path.endsWith('/voice') && !opts?.method) return ok({ enabled: true, speaks: false, listen: true, turn: false, conversation: CONVERSATION })
    return ok()
  })
  app = appPlugin()
  window.Capacitor = { isNativePlatform: () => true, Plugins: { MicInput: app } }
  browserMic = vi.fn(async () => ({ getTracks: () => [] }))
  browserSound = vi.fn()
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: browserMic } })
  vi.stubGlobal('AudioContext', class { constructor() { browserSound() } close() { return Promise.resolve() } })
})

afterEach(() => {
  delete window.Capacitor
  vi.unstubAllGlobals()
})

describe('inside the app', () => {
  it('lights once the sound arrives, puts the words in the draft, and never opens the microphone or the sound itself', async () => {
    await listening()
    expect(inputOf().phase).toBe('starting')
    await hear(0, 1)
    expect(inputOf().phase).toBe('listening')
    await say()
    expect(spokenOf()).toEqual({ a: ['聞こえた文'] })
    stopVoiceInput()
    await settle()
    expect(app.stop).toHaveBeenCalledTimes(1)
    expect(browserMic).not.toHaveBeenCalled()
    expect(browserSound).not.toHaveBeenCalled()
    expect(logged()).toEqual([['started', undefined], ['stopped', undefined]])
  })

  it('records what the app counted when it stops, with no sound and no words', async () => {
    await listening()
    await say()
    stopVoiceInput()
    await settle()
    expect(records().filter(({ event }) => event === 'stopped'))
      .toEqual([{ stage: 'voice-input:app', event: 'stopped', ...COUNTS }])
  })

  it('writes out what was being said when it is stopped', async () => {
    await listening()
    await hear(0.5, SPEECH_PIECES)
    stopVoiceInput()
    await settle()
    expect(spokenOf()).toEqual({ a: ['聞こえた文'] })
    expect(isVoiceInputOn()).toBe(false)
  })

  it.each([
    ['call_running', 'voice.input_call_running'],
    ['denied', 'voice.mic_denied_app'],
  ])('does not light and says why when the app refuses (%s)', async (code, line) => {
    app.startError = code
    await listening()
    expect(isVoiceInputOn()).toBe(false)
    expect(inputOf().reason).toBe(tRaw(line))
    // nothing was opened, so there is nothing to count
    expect(logged()).toEqual([['refused', code]])
  })

  it('stays lit while the app has closed the microphone, and writes out what was held once it is open again', async () => {
    await listening()
    await hear(0.5, SPEECH_PIECES)
    await fromApp('paused', 'background')
    expect(inputOf().phase).toBe('talking')
    await fromApp('resumed', 'background (attempt 1)')
    expect(places()).toEqual([false, true])
    expect(spokenOf()).toEqual({ a: ['聞こえた文'] })
    await say()
    expect(spokenOf()).toEqual({ a: ['聞こえた文', '聞こえた文'] })
    expect(logged()).toEqual([['started', undefined], ['closed', 'background'], ['reopened', 'background (attempt 1)']])
  })

  it('stops with a line, writing nothing, when another screen listens by the time it is open again', async () => {
    await listening()
    await hear(0.5, SPEECH_PIECES)
    holding = async () => refusal(409, 'voice_input_elsewhere')
    await fromApp('resumed', 'route (attempt 1)')
    expect(isVoiceInputOn()).toBe(false)
    expect(spokenOf()).toEqual({})
    expect(inputOf().reason).toBe(tRaw('voice.input_elsewhere'))
    expect(app.stop).toHaveBeenCalled()
  })

  it.each([
    ['call', 'voice.input_call_started'],
    ['lost (route)', 'voice.mic_stopped'],
    ['unsteady (engine_change)', 'voice.mic_stopped'],
  ])('writes out what was held and says why when the app closes it for good (%s)', async (reason, line) => {
    await listening()
    await hear(0.5, SPEECH_PIECES)
    await fromApp('closed', reason)
    expect(isVoiceInputOn()).toBe(false)
    expect(spokenOf()).toEqual({ a: ['聞こえた文'] })
    expect(inputOf().reason).toBe(tRaw(line))
  })

  it.each([
    ['another backend', () => 'https://other.example/sessions/x/voice/call', () => tRaw('voice.talking_elsewhere', { title: '自宅' })],
    ['this backend', () => callUrl('x'), () => tRaw('voice.input_call_running')],
  ])('names the server of the call that keeps it off (%s)', async (_, url, line) => {
    app.startError = 'call_running'
    window.Capacitor.isPluginAvailable = (name) => name === 'Servers'
    window.Capacitor.Plugins.BackgroundVoice = {
      addListener: vi.fn(),
      status: async () => ({ url: url(), mic: true }),
    }
    window.Capacitor.Plugins.Servers = {
      list: async () => ({ servers: [{ name: '自宅', url: 'https://other.example' }], current: 1 }),
    }
    startVoiceInput('a')
    await vi.waitFor(() => expect(inputOf().reason).toBe(line()))
    expect(isVoiceInputOn()).toBe(false)
  })

  it('the stop resolves once the last words are in and the app has closed the microphone', async () => {
    let closed
    app.stop = vi.fn(() => new Promise((resolve) => { closed = resolve }))
    await listening()
    await hear(0.5, SPEECH_PIECES)
    let done = false
    stopVoiceInput().then(() => { done = true })
    await settle()
    expect(done).toBe(false)
    closed()
    await settle()
    expect(done).toBe(true)
    expect(spokenOf()).toEqual({ a: ['聞こえた文'] })
  })

  it('closes the microphone again when stopped before the app had opened it', async () => {
    let opened
    app.start = vi.fn(() => new Promise((resolve) => { opened = resolve }))
    await listening()
    stopVoiceInput()
    await settle()
    opened()
    await settle()
    expect(app.stop).toHaveBeenCalledTimes(2)
    expect(isVoiceInputOn()).toBe(false)
  })

  it('an app without MicInput opens the microphone itself, as a browser does', async () => {
    window.Capacitor = { isNativePlatform: () => true, Plugins: {} }
    startVoiceInput('a')
    await settle()
    expect(browserMic).toHaveBeenCalledTimes(1)
    expect(browserSound).toHaveBeenCalledTimes(1)
  })

  it('opens the microphone itself in the app version that opened its own without end (no `status`)', async () => {
    delete app.status
    startVoiceInput('a')
    await settle()
    expect(app.start).not.toHaveBeenCalled()
    expect(app.addListener).not.toHaveBeenCalled()
    expect(browserMic).toHaveBeenCalledTimes(1)
  })
})

// @vitest-environment jsdom
//
// The app moved to another backend keeps the call of the one it left (plugin BackgroundVoice). The screen it moved to
// neither takes that call as its own nor starts one, which would cut it.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'

vi.mock('../../../src/transport/http.ts', () => ({ apiFetch: vi.fn() }))
vi.mock('../../../src/features/voice/audio.js', () => ({ unlockAudio: vi.fn(), playSound: vi.fn() }))
vi.mock('../../../src/features/voice/conversation.js', () => ({ openConversation: vi.fn() }))

const { apiFetch } = await import('../../../src/transport/http.ts')
const { pressMic } = await import('../../../src/features/voice/micPress.js')
const { toggleVoice, toggleMic, startCall, adoptAppCall, closeConversation, _resetForTest: resetVoice } =
  await import('../../../src/features/voice/voice.js')
const { _resetForTest: resetInput } = await import('../../../src/features/voice/voiceInput.js')
const { getSnapshot: inputOf } = await import('../../../src/state/voiceInput.js')
const { getSnapshot, setVoiceAvailable, setVoiceListen, _resetForTest } = await import('../../../src/state/voice.js')
const { tRaw } = await import('../../../src/i18n/t.js')
const { API_BASE } = await import('../../../src/_common/constants.js')

const settle = () => new Promise((resolve) => setTimeout(resolve, 0))
const OTHER_CALL = 'https://alpha.example.ts.net/sessions/ses_alpha/voice/call?volume=1'
const LINE = () => tRaw('voice.talking_elsewhere', { title: 'Alpha' })

let plugin
let held   // what status() of the app answers
beforeEach(() => {
  _resetForTest()
  resetVoice()
  resetInput()
  apiFetch.mockReset()
  apiFetch.mockImplementation(async (path, opts) => ({
    ok: true,
    status: 200,
    json: async () => (path.endsWith('/voice') && !opts?.method
      ? { enabled: true, speaks: true, listen: true, turn: false, conversation: {} }
      : {}),
  }))
  held = { url: OTHER_CALL, mic: true, speech: true }
  plugin = {
    status: vi.fn(async () => held),
    start: vi.fn(async () => {}),
    stop: vi.fn(async () => {}),
    setMic: vi.fn(async () => {}),
    setSpeech: vi.fn(async () => {}),
    addListener: vi.fn(),
  }
  const servers = {
    list: async () => ({ servers: [{ name: 'Alpha', url: 'https://alpha.example.ts.net' }], current: 1 }),
  }
  window.Capacitor = {
    isNativePlatform: () => true,
    isPluginAvailable: (name) => name === 'Servers',
    Plugins: { BackgroundVoice: plugin, Servers: servers },
  }
  setVoiceAvailable('ses_a', true)
  setVoiceListen('ses_a', true)
})
afterEach(() => { delete window.Capacitor })

describe('a call of another backend held by the app', () => {
  it('is not taken as this screen\'s own when the screen is loaded', async () => {
    await adoptAppCall()
    expect(getSnapshot().on).toEqual({})
  })

  it.each([
    ['the speaker button', () => toggleVoice('ses_a')],
    ['the microphone button', () => toggleMic('ses_a')],
    ['a press of the microphone button (the way of a conversation)', () => pressMic('ses_a', 'conversation')],
    ['the call of Siri', () => startCall('ses_a')],
  ])('keeps %s from starting a call, says where the call is, and never stops it', async (_what, press) => {
    await press()
    await settle()
    expect(plugin.start).not.toHaveBeenCalled()
    expect(plugin.stop).not.toHaveBeenCalled()
    expect(getSnapshot().on).toEqual({})
    expect(getSnapshot().phase).toEqual({})
    expect(inputOf().reason).toBe(LINE())
  })

  it('is left alone by what is pressed or closed while the app is still being asked', async () => {
    toggleMic('ses_a')
    toggleVoice('ses_a')          // 🔊 while the microphone's start is looking
    closeConversation('ses_a')
    await settle()
    expect(plugin.setSpeech).not.toHaveBeenCalled()
    expect(plugin.setMic).not.toHaveBeenCalled()
    expect(plugin.stop).not.toHaveBeenCalled()
    expect(plugin.start).not.toHaveBeenCalled()
  })

  it('does not stand in the way once the screen is back on the backend of the call', async () => {
    held = { url: new URL(`${API_BASE}/sessions/ses_a/voice/call`, window.location.href).href, mic: true, speech: true }
    await adoptAppCall()
    expect(getSnapshot().on.ses_a).toBe(true)
    expect(getSnapshot().phase.ses_a).toBe('listening')
  })

  it('starts with what the buttons say when the app is asked, not when they were pressed', async () => {
    held = {}
    toggleVoice('ses_a')
    toggleMic('ses_a')            // pressed while the app is being asked
    await settle()
    expect(plugin.start).toHaveBeenCalledTimes(1)
    expect(plugin.start.mock.calls[0][0].mic).toBe(true)
  })
})

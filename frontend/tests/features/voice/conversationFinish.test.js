// The two ways a conversation closes: finish() writes out what was being said first, close() drops it.
import { describe, it, expect, vi } from 'vitest'

const vads = []
vi.mock('onnxruntime-web/wasm', () => ({ env: { wasm: {} } }))
vi.mock('@ricky0123/vad-web', () => ({
  MicVAD: {
    // a voice detector the test speaks into: pause() cuts a speech that is going on, as submitUserSpeechOnPause does
    new: async (options) => {
      const vad = {
        options,
        speaking: false,
        say() { vad.speaking = true; options.onSpeechStart() },
        start: vi.fn(async () => {}),
        pause: vi.fn(async () => {
          if (vad.speaking && options.submitUserSpeechOnPause) { vad.speaking = false; options.onSpeechEnd(new Float32Array([0.5])) }
        }),
        destroy: vi.fn(async () => {}),
      }
      vads.push(vad)
      return vad
    },
  },
}))

const { openConversation } = await import('../../../src/features/voice/conversation.js')

async function opened() {
  const sent = []
  const handle = await openConversation({
    audioContext: {}, stream: Promise.resolve({}), turnModelUrl: null,
    settings: { pause_ms: 700, wait_ms: 3000, resume_ms: 400, unfinished_endings: ['、'], interrupt: true },
    fetchModel: async () => new ArrayBuffer(0),
    transcribe: async () => '言いかけの文、',
    send: (text) => sent.push(text),
    isSpeaking: () => false, subscribeSpeaking: () => () => {}, interrupt: () => {},
    onPhase: () => {}, onError: () => {},
  })
  return { handle, sent, vad: vads.at(-1) }
}

describe('closing a conversation', () => {
  it('finish() sends the words being said when it was stopped, then closes', async () => {
    const { handle, sent, vad } = await opened()
    vad.say()
    await handle.finish()
    expect(sent).toEqual(['言いかけの文、'])
    expect(vad.destroy).toHaveBeenCalledTimes(1)
  })

  it('finish() with nothing said only closes', async () => {
    const { handle, sent, vad } = await opened()
    await handle.finish()
    expect(sent).toEqual([])
    expect(vad.destroy).toHaveBeenCalledTimes(1)
  })

  it('close() drops the words being said', async () => {
    const { handle, sent, vad } = await opened()
    vad.say()
    await handle.close()
    expect(sent).toEqual([])
    expect(vad.destroy).toHaveBeenCalledTimes(1)
  })
})

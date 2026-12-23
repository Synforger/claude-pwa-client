// @vitest-environment jsdom
//
// What goes to the send doors from a screen in the side panel of VS Code, and from any other screen.
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { useState } from 'react'
import { renderHook, act } from '@testing-library/react'

const apiFetch = vi.fn()
vi.mock('../../../src/_common/api.js', () => ({ apiFetch: (...args) => apiFetch(...args) }))
vi.mock('../../../src/transport/http.ts', () => ({ apiFetch: (...args) => apiFetch(...args) }))
vi.mock('../../../src/transport/select.ts', () => ({
  chatTransport: {
    subscribe: () => () => {},
    setSubscribedSids: vi.fn(),
    setVoiceSids: vi.fn(),
    getOffset: () => null,
    getConfirmed: () => null,
    confirmHistory: vi.fn(),
    forgetConfirmed: vi.fn(),
    advanceOffset: vi.fn(),
    resetOffset: vi.fn(),
    bumpReconnect: vi.fn(),
    flushOffsets: vi.fn(),
  },
}))
vi.mock('../../../src/transport/connectionStatus.js', () => ({ useConnectionStatus: () => true }))
vi.mock('../../../src/features/voice/index.js', () => ({
  observeVoiceEvent: vi.fn(),
  subscribeVoice: () => () => {},
  voiceOnSids: () => '',
  voiceSpeakerSids: () => '',
  voiceMicSids: () => '',
}))

import { useChatStream, stopMessage } from '../../../src/features/chat/useChatStream.js'

const SID = 'ses_a'

function mountTab(attachments = {}) {
  return renderHook(() => {
    const [, setMessages] = useState({ [SID]: [] })
    return useChatStream({
      activeSession: { id: SID },
      setMessages,
      input: {}, setInput: () => {},
      attachments, clearAttachments: () => {},
      scrollToBottom: () => {}, isAtBottomRef: { current: true },
      sendStopIntent: () => {}, onSendFailed: () => {}, onStopUnavailable: () => {},
    })
  })
}

// the bodies posted to the send doors, in order
const posted = () => apiFetch.mock.calls
  .filter(([path]) => path.startsWith(`/pty/${SID}/send`))
  .map(([, { body }]) => (body instanceof FormData ? Object.fromEntries(body) : JSON.parse(body)))

describe('sends from the side panel of VS Code', () => {
  beforeEach(() => {
    apiFetch.mockReset()
    apiFetch.mockResolvedValue({ ok: true, status: 200, json: async () => ({ ok: true }) })
    sessionStorage.clear()
    window.history.replaceState({}, '', '/?ide_window=w-1&ide_name=proj')
  })

  it('a message names the window, typed alone or with a file', async () => {
    const view = mountTab()
    await act(async () => { await view.result.current.sendMessage('ここは何?') })
    view.unmount()
    const file = new File(['x'], 'a.txt')
    const withFile = mountTab({ [SID]: [{ file }] })
    await act(async () => { await withFile.result.current.sendMessage('これも') })
    expect(posted().map(body => body.ide_window)).toEqual(['w-1', 'w-1'])
  })

  it('an answer to a question and a stop do not', async () => {
    const view = mountTab()
    await act(async () => { await view.result.current.sendMessage('はい', undefined, { answersChoice: true }) })
    await act(async () => { await view.result.current.sendAnswer(SID, 'tool-1', '2') })
    await act(async () => { await stopMessage() })
    expect(posted()).toHaveLength(3)
    expect(posted().filter(body => 'ide_window' in body)).toEqual([])
  })

  it('nothing is added on a screen outside VS Code', async () => {
    window.history.replaceState({}, '', '/')
    const view = mountTab()
    await act(async () => { await view.result.current.sendMessage('ここは何?') })
    expect(posted()).toEqual([{ text: 'ここは何?', enter: true }])
  })
})

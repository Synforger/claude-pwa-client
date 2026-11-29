// @vitest-environment jsdom
//
// ChatInput marks, for the keyboard log, each time the page itself replaces the text of the focused input: on a tab
// switch, when a failed send gives the text back, and when a send clears it. A replacement that changes nothing, or
// that happens while the input has no focus, is not counted.
import React, { useState } from 'react'
import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, cleanup, fireEvent, act } from '@testing-library/react'
import ChatInput from '../../../src/features/chat/ChatInput.jsx'
import { keyboardHistory } from '../../../src/features/app-effects/keyboardHistory.js'

vi.mock('../../../src/features/voice/VoiceButtons.jsx', () => ({ default: () => null }))

const ATTACHMENTS = []

function Harness({ sid, sendFailedText = null }) {
  const [input, setInput] = useState({ b: 'draft of b' })
  return (
    <ChatInput
      activeSid={sid} activeSession={{ id: sid }} input={input} setInput={setInput} inputDisabled={false}
      showStopButton={false} onStop={() => {}} onSend={() => {}} currentAttachments={ATTACHMENTS}
      sendFailedText={sendFailedText} onSendFailedConsumed={() => {}} stopUnavailable={false}
      onStopRecovered={() => {}}
    />
  )
}

function counts() {
  const { replacedUnderFocus, tabSwitchesUnderFocus } = keyboardHistory.snapshot()
  return { ...replacedUnderFocus, switches: tabSwitchesUnderFocus }
}

afterEach(cleanup)

describe('ChatInput and the keyboard history', () => {
  it('counts the replacements of the focused input by cause', () => {
    const view = render(<Harness sid="a" />)
    const field = view.getByTestId('chat-input')
    const before = counts()
    const added = () => Object.fromEntries(Object.entries(counts()).map(([key, n]) => [key, n - before[key]]))

    // Without the focus nothing is counted.
    view.rerender(<Harness sid="b" />)
    view.rerender(<Harness sid="a" />)
    expect(added()).toEqual({ tabSwitch: 0, sendFailed: 0, send: 0, switches: 0 })

    act(() => field.focus())
    view.rerender(<Harness sid="b" />)
    expect(field.value).toBe('draft of b')
    expect(added()).toEqual({ tabSwitch: 1, sendFailed: 0, send: 0, switches: 1 })

    fireEvent.click(view.getByTestId('chat-send-button'))
    expect(field.value).toBe('')
    expect(added()).toEqual({ tabSwitch: 1, sendFailed: 0, send: 1, switches: 1 })

    view.rerender(<Harness sid="b" sendFailedText="draft of b" />)
    expect(field.value).toBe('draft of b')
    expect(added()).toEqual({ tabSwitch: 1, sendFailed: 1, send: 1, switches: 1 })

    // A send tapped while a conversion is open takes the focus first, so only the open conversion is counted.
    const openBefore = keyboardHistory.snapshot().replacedWhileComposing
    fireEvent.compositionStart(field)
    act(() => field.blur())
    fireEvent.click(view.getByTestId('chat-send-button'))
    expect(keyboardHistory.snapshot().replacedWhileComposing).toBe(openBefore + 1)
    expect(added()).toEqual({ tabSwitch: 1, sendFailed: 1, send: 1, switches: 1 })
    act(() => field.focus())
    fireEvent.compositionEnd(field)
    fireEvent.change(field, { target: { value: 'typed again' } })

    // Typed text stays when another failed send comes back, so nothing is replaced.
    view.rerender(<Harness sid="b" sendFailedText="older text" />)
    expect(added()).toEqual({ tabSwitch: 1, sendFailed: 1, send: 1, switches: 1 })
  })
})

// @vitest-environment jsdom
//
// A press on the bar around the chat input (the send and stop buttons, the gap between them, the frame, the size toggle) leaves the focus in the
// field, so an open conversion of the keyboard is not closed as kana. The field itself and the voice buttons take the press as usual.
import React from 'react'
import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, cleanup, fireEvent } from '@testing-library/react'
import ChatInput from '../../../src/features/chat/ChatInput.jsx'

vi.mock('../../../src/features/voice/VoiceButtons.jsx', () => ({
  default: () => (
    <span className="voice-buttons">
      <button type="button" data-testid="chat-mic-button">mic</button>
      <input type="range" data-testid="voice-volume-slider" />
    </span>
  ),
}))

const ATTACHMENTS = []

function renderInput() {
  return render(
    <ChatInput
      activeSid="a" activeSession={{ id: 'a' }} input={{ a: 'text' }} setInput={() => {}} inputDisabled={false}
      showStopButton onStop={() => {}} onSend={() => {}} currentAttachments={ATTACHMENTS}
      sendFailedText={null} onSendFailedConsumed={() => {}} stopUnavailable={false}
      onStopRecovered={() => {}}
    />,
  )
}

/** Whether a press on the element keeps the default (= the browser may move the focus to it), at both events a browser moves it on: iOS Safari
 * sends `mousedown` after a prevented `pointerdown` too. */
function pressKeepsDefault(element) {
  const pointer = fireEvent.pointerDown(element)
  const mouse = fireEvent.mouseDown(element)
  expect(mouse).toBe(pointer)
  return pointer
}

afterEach(() => { cleanup() })

describe('a press on the bar around the chat input', () => {
  it('keeps the focus in the field on the send and stop buttons, the gap between them and the frame', () => {
    const view = renderInput()
    const bar = view.container.querySelector('.inputarea')
    expect(pressKeepsDefault(view.getByTestId('chat-send-button'))).toBe(false)
    expect(pressKeepsDefault(view.getByTestId('chat-stop-button'))).toBe(false)
    expect(pressKeepsDefault(bar.querySelector('.buttons'))).toBe(false)
    expect(pressKeepsDefault(bar)).toBe(false)
  })

  it('leaves the press to the field itself and to the voice buttons', () => {
    const view = renderInput()
    expect(pressKeepsDefault(view.getByTestId('chat-input'))).toBe(true)
    expect(pressKeepsDefault(view.getByTestId('chat-mic-button'))).toBe(true)
    expect(pressKeepsDefault(view.getByTestId('voice-volume-slider'))).toBe(true)
  })

  it('still sends and stops on a click', () => {
    const onSend = vi.fn()
    const onStop = vi.fn()
    const view = render(
      <ChatInput
        activeSid="a" activeSession={{ id: 'a' }} input={{ a: 'text' }} setInput={() => {}} inputDisabled={false}
        showStopButton onStop={onStop} onSend={onSend} currentAttachments={ATTACHMENTS}
        sendFailedText={null} onSendFailedConsumed={() => {}} stopUnavailable={false}
        onStopRecovered={() => {}}
      />,
    )
    fireEvent.pointerDown(view.getByTestId('chat-stop-button'))
    fireEvent.click(view.getByTestId('chat-stop-button'))
    fireEvent.pointerDown(view.getByTestId('chat-send-button'))
    fireEvent.click(view.getByTestId('chat-send-button'))
    expect(onStop).toHaveBeenCalledTimes(1)
    expect(onSend).toHaveBeenCalledWith('text')
  })
})

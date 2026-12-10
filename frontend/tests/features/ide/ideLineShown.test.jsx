// @vitest-environment jsdom
//
// A message sent from the side panel of VS Code, as the chat shows it.
import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, cleanup } from '@testing-library/react'

vi.mock('../../../src/features/file-preview/openPath.js', () => ({ openLinkedPath: () => {} }))

import MessageItem from '../../../src/features/chat/MessageItem.jsx'

const RECORDED = 'ここは何? [VS Code proj: ~/proj/a.py:3-9 選択中]'

afterEach(cleanup)

describe('a message from VS Code on the screen', () => {
  it('shows in its bubble as it was typed', () => {
    const { container } = render(<MessageItem msg={{ id: 'u1', role: 'user', text: RECORDED }} onOpenFile={() => {}} />)
    expect(container.textContent).toContain('ここは何?')
    expect(container.textContent).not.toContain('VS Code')
  })
})

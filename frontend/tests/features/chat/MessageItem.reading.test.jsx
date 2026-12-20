// @vitest-environment jsdom
//
// How the text of a reply reads, by the chat's own style sheets: headings stand out from the text, the items of a list
// are apart, a table is a little smaller than the text, and the lines of an agent's reply are further apart than those
// of a message of the user.
import { describe, it, expect, afterEach, beforeAll } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { render, cleanup } from '@testing-library/react'
import MessageItem from '../../../src/features/chat/MessageItem.jsx'

beforeAll(() => {
  const style = document.createElement('style')
  style.textContent = ['MessageItem.css', 'MessageRenderer.css']
    .map((name) => readFileSync(resolve(import.meta.dirname, '../../../src/features/chat', name), 'utf-8'))
    .join('\n')
  document.head.append(style)
})
afterEach(cleanup)

const text = '# one\n\n## two\n\n### three\n\ntext\n\n- a\n- b\n\n| x |\n|---|\n| y |'
const show = (role) => render(<MessageItem msg={{ id: role, role, text }} onOpenFile={() => {}} onFork={null} />).container
const styleOf = (container, selector) => getComputedStyle(container.querySelector(selector))

describe('the text of a reply', () => {
  it('sets headings apart by size and by the room above them', () => {
    const reply = show('agent')
    expect(['h1', 'h2', 'h3'].map((tag) => styleOf(reply, tag).fontSize)).toEqual(['20px', '18px', '16px'])
    expect(styleOf(reply, 'h2').marginTop).toBe('18px')
    expect(styleOf(reply, '.bubble').fontSize).toBe('14px')
  })

  it('keeps the items of a list apart and writes a table at 13 px', () => {
    const reply = show('agent')
    expect(styleOf(reply, 'li + li').marginTop).toBe('4px')
    expect(styleOf(reply, 'td').fontSize).toBe('13px')
  })

  it('stands the lines of an agent\'s reply at 1.7, headings at 1.3, and leaves a message of the user at 1.5', () => {
    const reply = show('agent')
    expect(styleOf(reply, '.bubble').lineHeight).toBe('1.7')
    expect(styleOf(reply, 'td').lineHeight).toBe('1.7')
    expect(styleOf(reply, 'h2').lineHeight).toBe('1.3')
    cleanup()
    expect(styleOf(show('user'), '.bubble').lineHeight).toBe('1.5')
  })
})

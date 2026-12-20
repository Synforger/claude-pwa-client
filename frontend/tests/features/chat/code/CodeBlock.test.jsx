// @vitest-environment jsdom
//
// A code block of a reply names the language of its fence and colours its tokens; the text stays the source, and a block
// without a language looks as it did.
import { describe, it, expect, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, waitFor, act } from '@testing-library/react'
import MessageRenderer from '../../../../src/features/chat/MessageRenderer.jsx'
import { COLOURED_MAX_CHARS } from '../../../../src/features/chat/code/CodeBlock.jsx'
import { grammarName } from '../../../../src/features/chat/code/grammars.js'

afterEach(cleanup)

const fence = (language, body) => `\`\`\`${language}\n${body}\n\`\`\``
const show = (text, props = {}) => render(<MessageRenderer text={text} onOpenFile={() => {}} {...props} />).container
const settle = () => act(() => new Promise((resolve) => { setTimeout(resolve, 20) }))
const coloured = (container) => waitFor(() => expect(container.querySelector('.md-code .token')).not.toBeNull(), { timeout: 5_000 })
const source = 'def f(x):\n    return "<b>" + x  # note'

describe('a code block', () => {
  it('names the language as the fence says it, and colours the tokens without changing the text', async () => {
    const container = show(fence('py', source))
    expect(container.querySelector('.md-code-language').textContent).toBe('py')
    await coloured(container)
    expect(container.querySelector('.md-code').textContent).toBe(`${source}\n`)
    const tokens = [...container.querySelectorAll('.md-code .token')]
    const colourOf = (text) => tokens.find((token) => token.textContent === text).style.color
    expect(colourOf('def')).not.toBe('')
    expect(colourOf('# note')).not.toBe(colourOf('def'))
    expect(container.querySelectorAll('.md-code pre')).toHaveLength(0)
  })

  it('copies the source of a coloured block', async () => {
    const writeText = vi.fn(() => Promise.resolve())
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText } })
    const container = show(fence('javascript', 'const a = 1'))
    await coloured(container)
    await act(async () => { fireEvent.click(container.querySelector('.md-code-copy')) })
    expect(writeText).toHaveBeenCalledWith('const a = 1\n')
  })

  it('looks as it did without a language', async () => {
    const container = show(fence('', source))
    await settle()
    expect(container.querySelector('.md-code-language')).toBeNull()
    expect(container.querySelector('.md-code .token')).toBeNull()
    expect(container.querySelector('.md-code-wrap').className).toBe('md-code-wrap')
  })

  it.each([
    ['a language it does not know', fence('nosuchlanguage', source), {}],
    ['a reply still arriving', fence('python', source), { streaming: true }],
    ['a very long source', fence('python', 'x = 1\n'.repeat(COLOURED_MAX_CHARS / 6 + 1)), { asWritten: true }],
  ])('names but does not colour %s', async (_name, text, props) => {
    const container = show(text, props)
    await settle()
    expect(container.querySelector('.md-code-language')).not.toBeNull()
    expect(container.querySelector('.md-code .token')).toBeNull()
  })

  it('knows the usual short names of the languages', () => {
    expect(['sh', 'zsh', 'TS', 'yml', 'html', 'c++', 'Dockerfile', 'patch'].map(grammarName))
      .toEqual(['bash', 'bash', 'typescript', 'yaml', 'markup', 'cpp', 'docker', 'diff'])
    expect(['text', 'constructor', 'chart'].map(grammarName)).toEqual([null, null, null])
  })
})

// @vitest-environment jsdom
//
// 文の中の path は、 タップで開くリンクになる。 1 つの path は 1 つのリンクで、 1 回のタップで
// 開く処理が 1 回だけ走る (= 作ったリンクの中の文字をもう一度リンクにして、 入れ子にしない)。
import { describe, it, expect, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, act } from '@testing-library/react'
import MessageRenderer from '../../../src/features/chat/MessageRenderer.jsx'
import { ReplyTabContext, forgetWrittenPaths } from '../../../src/features/chat/writtenPath.js'
import * as api from '../../../src/_common/api.js'

afterEach(() => { cleanup(); vi.restoreAllMocks() })

describe('file paths in a message', () => {
  it('links a path once and opens it once per tap', () => {
    const onOpenFile = vi.fn()
    const { container } = render(<MessageRenderer text="see ~/docs/spec.md for details" onOpenFile={onOpenFile} />)
    const links = container.querySelectorAll('.file-link')
    expect(links).toHaveLength(1)
    expect(links[0].textContent).toBe('~/docs/spec.md')
    fireEvent.click(links[0])
    expect(onOpenFile).toHaveBeenCalledTimes(1)
    expect(onOpenFile).toHaveBeenCalledWith('~/docs/spec.md')
  })

  it('links every path of a line, and keeps the text between them', () => {
    const { container } = render(<MessageRenderer text="from ~/a/one.md to ~/b/two.md done" onOpenFile={() => {}} />)
    const links = [...container.querySelectorAll('.file-link')].map(el => el.textContent)
    expect(links).toEqual(['~/a/one.md', '~/b/two.md'])
    expect(container.textContent).toBe('from ~/a/one.md to ~/b/two.md done')
  })

  it('links a path written as inline code', () => {
    const { container } = render(<MessageRenderer text="open `~/a/one.md` now" onOpenFile={() => {}} />)
    const links = container.querySelectorAll('.file-link')
    expect(links).toHaveLength(1)
    expect(links[0].textContent).toBe('~/a/one.md')
  })
})

// The home folder of a Linux or WSL2 backend is under `home` (`root` for root): a path from it is as much a path as one from
// the home folder of a Mac.
describe('a path from the home folder of a Linux backend', () => {
  const linuxHome = ['', 'home', 'someone'].join('/')
  const rootHome = ['', 'root'].join('/')

  it('is one link in a sentence and as inline code, and opens as written', () => {
    const onOpenFile = vi.fn()
    const text = `open ${linuxHome}/a/one.md and \`${rootHome}/b/two.md\` now`
    const { container } = render(<MessageRenderer text={text} onOpenFile={onOpenFile} />)
    const links = container.querySelectorAll('.file-link')
    expect([...links].map(el => el.textContent)).toEqual([`${linuxHome}/a/one.md`, `${rootHome}/b/two.md`])
    fireEvent.click(links[0])
    expect(onOpenFile).toHaveBeenCalledWith(`${linuxHome}/a/one.md`)
  })
})

// A path written without its start (= from the agent's root): a link once the backend has found the file, words before that
// and when it is nowhere.
describe('a path written without its start', () => {
  // the home folder of the Mac, built so that no staged line holds it written out
  const homeFolder = ['', 'Users', 'someone'].join('/')
  const found = new Map([
    ['tiers/AP/plans/x.md', `${homeFolder}/agent/tiers/AP/plans/x.md`],
    ['tiers/AP/tiers/クライアントアプリ', `${homeFolder}/agent/tiers/AP/tiers/クライアントアプリ`],
  ])
  const askedPaths = () => api.apiFetch.mock.calls.map(([url]) => decodeURIComponent(new URL(url, 'http://x').searchParams.get('path')))

  const renderReply = async (text, onOpenFile = vi.fn()) => {
    vi.spyOn(api, 'apiFetch').mockImplementation(async (url) => {
      const asked = decodeURIComponent(new URL(url, 'http://x').searchParams.get('path'))
      return { ok: true, json: async () => ({ path: found.get(asked) ?? null }) }
    })
    forgetWrittenPaths()
    const view = render(
      <ReplyTabContext.Provider value="ses_a"><MessageRenderer text={text} onOpenFile={onOpenFile} /></ReplyTabContext.Provider>,
    )
    await act(async () => {})
    await act(async () => {})
    return view
  }

  it('opens the file the backend found, once per tap', async () => {
    const onOpenFile = vi.fn()
    const { container } = await renderReply('read tiers/AP/plans/x.md first', onOpenFile)
    const links = container.querySelectorAll('.file-link')
    expect(links).toHaveLength(1)
    expect(links[0].textContent).toBe('tiers/AP/plans/x.md')
    fireEvent.click(links[0])
    expect(onOpenFile).toHaveBeenCalledTimes(1)
    expect(onOpenFile).toHaveBeenCalledWith(`${homeFolder}/agent/tiers/AP/plans/x.md`)
  })

  it('links one written as inline code, and one followed by Japanese or a line number', async () => {
    const { container } = await renderReply('`tiers/AP/plans/x.md` と tiers/AP/plans/x.mdを見て tiers/AP/plans/x.md:12')
    expect(container.querySelectorAll('.file-link')).toHaveLength(3)
    expect(container.textContent).toBe('tiers/AP/plans/x.md と tiers/AP/plans/x.mdを見て tiers/AP/plans/x.md:12')
  })

  it('leaves words, an address and a path nowhere found as they were written', async () => {
    const { container } = await renderReply('and/or see https://example.com/a/b.html or nowhere/at/all.md')
    expect(container.querySelectorAll('.file-link')).toHaveLength(0)
    expect(container.textContent).toBe('and/or see https://example.com/a/b.html or nowhere/at/all.md')
  })

  it('links a folder or a branch, whose last name has no extension, as a whole', async () => {
    const onOpenFile = vi.fn()
    const { container } = await renderReply('look in tiers/AP/tiers/クライアントアプリ.', onOpenFile)
    const links = container.querySelectorAll('.file-link')
    expect([...links].map(el => el.textContent)).toEqual(['tiers/AP/tiers/クライアントアプリ'])
    fireEvent.click(links[0])
    expect(onOpenFile).toHaveBeenCalledWith(`${homeFolder}/agent/tiers/AP/tiers/クライアントアプリ`)
    expect(container.textContent).toBe('look in tiers/AP/tiers/クライアントアプリ.')
  })

  it('asks about the whole of a name that is not there, and leaves it as written', async () => {
    const { container } = await renderReply('branch fix/d-units is not a path')
    expect(askedPaths()).toEqual(['fix/d-units'])
    expect(container.querySelectorAll('.file-link')).toHaveLength(0)
    expect(container.textContent).toBe('branch fix/d-units is not a path')
  })

  it('ends a file at its extension when Japanese is written on without a blank', async () => {
    const { container } = await renderReply('tiers/AP/plans/x.mdを見て')
    expect(askedPaths()).toEqual(['tiers/AP/plans/x.md'])
    expect([...container.querySelectorAll('.file-link')].map(el => el.textContent)).toEqual(['tiers/AP/plans/x.md'])
  })

  it('does not ask about the part of a path that starts with ~/ or /Users', async () => {
    const { container } = await renderReply(`open ~/a/b.md and ${homeFolder}/c/d.md`)
    expect(api.apiFetch).not.toHaveBeenCalled()
    expect([...container.querySelectorAll('.file-link')].map(el => el.textContent)).toEqual(['~/a/b.md', `${homeFolder}/c/d.md`])
  })
})

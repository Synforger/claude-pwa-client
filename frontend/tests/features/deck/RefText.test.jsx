// @vitest-environment jsdom
//
// A sentence of a book as the screen draws it: a pull request or a commit is a link to GitHub only when the sentence says its repository, a path opens the
// way a path of the chat does, a command is copied by its button, and the number of another row is the link of its title. The sentences are made up in the
// form the books use.
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { render, cleanup, fireEvent, screen, waitFor } from '@testing-library/react'

const outside = vi.hoisted(() => ({ openInBrowser: vi.fn(), openLinkedPath: vi.fn(), resolveWrittenPath: vi.fn() }))
vi.mock('../../../src/_common/externalBrowser.js', async (importOriginal) => ({ ...(await importOriginal()), openInBrowser: outside.openInBrowser }))
vi.mock('../../../src/features/file-preview/openPath.js', async (importOriginal) => ({ ...(await importOriginal()), openLinkedPath: outside.openLinkedPath }))
vi.mock('../../../src/features/chat/writtenPath.js', async (importOriginal) => ({ ...(await importOriginal()), resolveWrittenPath: outside.resolveWrittenPath }))

import RefText from '../../../src/features/deck/refs/RefText.jsx'
import { readRefs } from '../../../src/features/deck/refs/refReader.js'
import refRepos from '../../../src/features/deck/refs/refRepos.json'

const linksOf = (container) => [...container.querySelectorAll('a.deck-ref')].map((a) => [a.textContent, a.getAttribute('href')])

beforeEach(() => {
  outside.openInBrowser.mockReset()
  outside.openLinkedPath.mockReset()
  outside.resolveWrittenPath.mockReset().mockResolvedValue(null)
})
afterEach(cleanup)

describe('the repository table of the links', () => {
  it('names a repository of its own table for every word, and each repository on GitHub', () => {
    for (const name of Object.values(refRepos.words)) expect(refRepos.repos).toHaveProperty(name)
    for (const slug of Object.values(refRepos.repos)) expect(slug).toMatch(/^[\w.-]+\/[\w.-]+$/)
  })
})

describe('a pull request and a commit', () => {
  it('link to the repository the word before them names, whether the word is a name of the table or a repository\'s own name', () => {
    const { container } = render(<RefText text="client #735 は develop に入り、型 #368 (43e64e0) と claude-pwa-client #12 も済" />)
    expect(linksOf(container)).toEqual([
      ['#735', 'https://github.com/Synforger/claude-pwa-client/pull/735'],
      ['#368', 'https://github.com/Synforger/agent-template/pull/368'],
      ['43e64e0', 'https://github.com/Synforger/agent-template/commit/43e64e0'],
      ['#12', 'https://github.com/Synforger/claude-pwa-client/pull/12'],
    ])
  })

  it('follow the repository of the number before them in a list and for its commit, and the longer word wins (`上流の型` is not `型`)', () => {
    const { container } = render(<RefText text="器 #58・#59、上流の型 #30、番人の #375 `1d81f08`、資料の道具 #216・#217" />)
    expect(linksOf(container).map(([, href]) => href.replace('https://github.com/Synforger/', ''))).toEqual([
      'agent-platform/pull/58', 'agent-platform/pull/59', 'personal-template/pull/30', 'guard-dispatcher/pull/375', 'guard-dispatcher/commit/1d81f08',
      'pptx-agent-maker/pull/216', 'pptx-agent-maker/pull/217',
    ])
  })

  it('stay text, as written, when no word names their repository: a bare number may be a row, and a hash alone has no address', () => {
    const { container } = render(<RefText text="#731 を merge (9c852615)、PR #12、master 7a21ec0d、原型 #5" />)
    expect(linksOf(container)).toEqual([])
    expect(container.textContent).toBe('#731 を merge (9c852615)、PR #12、master 7a21ec0d、原型 #5')
  })

  it('go to the repository the screen names as its default, and an `owner/repo#number` or a web address needs no table', () => {
    const { container } = render(<RefText defaultRepo="claude-pwa-client" text="PR #731 と 9c852615、Synforger/pptx-agent-maker#290、https://github.com/Synforger/claude-pwa-client/actions/runs/1." />)
    expect(linksOf(container)).toEqual([
      ['PR #731', 'https://github.com/Synforger/claude-pwa-client/pull/731'],
      ['9c852615', 'https://github.com/Synforger/claude-pwa-client/commit/9c852615'],
      ['Synforger/pptx-agent-maker#290', 'https://github.com/Synforger/pptx-agent-maker/pull/290'],
      ['https://github.com/Synforger/claude-pwa-client/actions/runs/1', 'https://github.com/Synforger/claude-pwa-client/actions/runs/1'],
    ])
  })

  it('read a hash only when it has a digit and a letter of a hash, so a word or a date is no commit', () => {
    const parts = readRefs('client added decade 20261221 deadbeef 0f35de4', { defaultRepo: 'claude-pwa-client' })
    expect(parts.filter((part) => part.kind === 'commit').map((part) => part.hash)).toEqual(['0f35de4'])
  })

  it('open in the browser by their own press, and the press does not reach the row they are in', () => {
    const onRowPress = vi.fn()
    render(<div onClick={onRowPress}><RefText text="client #735" /></div>)
    fireEvent.click(screen.getByText('#735'))
    expect(outside.openInBrowser).toHaveBeenCalledWith('https://github.com/Synforger/claude-pwa-client/pull/735')
    expect(onRowPress).not.toHaveBeenCalled()
  })
})

describe('a path', () => {
  it('written from the home or the root opens as the chat opens it, and what is no path (a date, `and/or`, a name with no extension) stays text', () => {
    const { container } = render(<RefText text="~/docs/notes/ と /srv/data/a.md、12/19 and/or 2026-12-11/session-01 plans/_archive" />)
    const links = [...container.querySelectorAll('.file-link')]
    expect(links.map((link) => link.textContent)).toEqual(['~/docs/notes/', '/srv/data/a.md'])
    fireEvent.click(links[1])
    expect(outside.openLinkedPath).toHaveBeenCalledWith('/srv/data/a.md')
  })

  it('written without its start opens the file the tab\'s folders hold, and stays text when none does', async () => {
    outside.resolveWrittenPath.mockImplementation(async (_tab, written) => (written === 'docs/reference/deck.md' ? '/root/docs/reference/deck.md' : null))
    const { container } = render(<RefText sessionId="ses_x" text="docs/reference/deck.md を見て、tiers/AP/none.md は無い。" />)
    await waitFor(() => expect(container.querySelectorAll('.file-link')).toHaveLength(1))
    expect(outside.resolveWrittenPath).toHaveBeenCalledWith('ses_x', 'docs/reference/deck.md')
    fireEvent.click(container.querySelector('.file-link'))
    expect(outside.openLinkedPath).toHaveBeenCalledWith('/root/docs/reference/deck.md')
    expect(container.textContent).toBe('docs/reference/deck.md を見て、tiers/AP/none.md は無い。')
  })

  it('does not take a line number, a bullet or a Japanese word written on into the path', () => {
    const paths = readRefs('backend/deck/item.py:42・docs/a.mdを見て').filter((part) => part.kind === 'path').map((part) => part.path)
    expect(paths).toEqual(['backend/deck/item.py', 'docs/a.md'])
  })
})

describe('a command', () => {
  it('has a button that copies it, and the path or hash inside backticks is a link, not a command', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true })
    const { container } = render(<RefText text="`tabs deck mine` と `docs/reference/deck.md` と `0f35de4e`" defaultRepo="claude-pwa-client" />)
    expect(container.querySelectorAll('[data-testid="deck-ref-command"]')).toHaveLength(1)
    fireEvent.click(screen.getByRole('button'))
    await waitFor(() => expect(screen.getByRole('button').textContent).toBe('✓'))
    expect(writeText).toHaveBeenCalledWith('tabs deck mine')
    expect(linksOf(container)).toEqual([['0f35de4e', 'https://github.com/Synforger/claude-pwa-client/commit/0f35de4e']])
  })

  it('does not look inside a command for links', () => {
    const parts = readRefs('`git show client #12 ~/a/b.md`')
    expect(parts).toEqual([{ kind: 'command', text: 'git show client #12 ~/a/b.md' }])
  })
})

describe('the number of another row', () => {
  it('is the link of the row\'s title and opens the row, and is the number as written when the screen has no title for it', () => {
    const titleOf = vi.fn((id) => (id === 325 ? 'Deck を作る' : null))
    const onOpenRow = vi.fn()
    const { container } = render(<RefText text="personal#325 の続き、company#9 は別" titleOf={titleOf} onOpenRow={onOpenRow} />)
    fireEvent.click(screen.getByRole('button', { name: 'Deck を作る' }))
    expect(onOpenRow).toHaveBeenCalledWith(325, 'personal')
    expect(titleOf).toHaveBeenCalledWith(9, 'company')
    expect(container.textContent).toBe('Deck を作る の続き、company#9 は別')
  })

  it('stays as written without a screen that can open it, and `client#520` is a pull request, not a row', () => {
    const { container } = render(<RefText text="personal#325、client#520" titleOf={() => 'T'} />)
    expect(container.textContent).toBe('personal#325、client#520')
    expect(linksOf(container)).toEqual([['client#520', 'https://github.com/Synforger/claude-pwa-client/pull/520']])
  })
})

describe('a text with nothing to read', () => {
  it('is drawn as it is, and an empty or missing one draws nothing', () => {
    const { container, rerender } = render(<RefText text="ただの文。" />)
    expect(container.textContent).toBe('ただの文。')
    rerender(<RefText text="" />)
    expect(container.textContent).toBe('')
    rerender(<RefText text={null} />)
    expect(container.textContent).toBe('')
  })
})

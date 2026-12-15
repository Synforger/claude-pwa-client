// @vitest-environment jsdom
//
// The line above the input that says where the person is in VS Code.
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, cleanup, act } from '@testing-library/react'

const FILE = '/home/me/proj/src/app.py'

// a fresh copy of the feature, as a page that has just loaded the given address
async function openScreen(address) {
  vi.resetModules()
  sessionStorage.clear()
  window.history.replaceState({}, '', address)
  return (await import('../../../src/features/ide/IdePlaceChip.jsx')).default
}

// what the webview of the extension posts (jsdom's window is its own parent)
const arrive = place => act(() => {
  window.dispatchEvent(new MessageEvent('message', {
    data: { type: 'ide-place', window: 'w-1', name: 'proj', file: FILE, selection: null, visible: null, ...place },
    source: window.parent,
  }))
})

describe('the place in VS Code above the input', () => {
  beforeEach(() => { sessionStorage.clear() })
  afterEach(cleanup)

  it('names the window, and the file with the selected lines or the lines in view', async () => {
    const IdePlaceChip = await openScreen('/?ide_window=w-1&ide_name=proj')
    const { getByTestId } = render(<IdePlaceChip />)
    const shown = () => getByTestId('ide-place').textContent
    expect(shown()).toBe('VS Code proj')
    arrive({ selection: { start: 12, end: 20 }, visible: { start: 1, end: 40 } })
    expect(shown()).toBe('VS Code proj · app.py:12-20')
    arrive({ visible: { start: 1, end: 40 } })
    expect(shown()).toBe('VS Code proj · app.py:1-40')
    arrive({ file: null })
    expect(shown()).toBe('VS Code proj')
  })

  it('says preview for a Markdown preview, with the file it shows and no lines', async () => {
    const IdePlaceChip = await openScreen('/?ide_window=w-1&ide_name=proj')
    const { getByTestId } = render(<IdePlaceChip />)
    arrive({ file: '/home/me/proj/README.md', preview: true, selection: null, visible: null })
    expect(getByTestId('ide-place').textContent).toBe('VS Code proj · README.md プレビュー')
    arrive({ file: '/home/me/proj/README.md', preview: false, visible: { start: 1, end: 9 } })
    expect(getByTestId('ide-place').textContent).toBe('VS Code proj · README.md:1-9')
  })

  it('is not there on a screen outside the side panel', async () => {
    const IdePlaceChip = await openScreen('/')
    const { container } = render(<IdePlaceChip />)
    arrive({ selection: { start: 12, end: 20 } })
    expect(container.innerHTML).toBe('')
  })
})

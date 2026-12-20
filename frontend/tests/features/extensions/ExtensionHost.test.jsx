// @vitest-environment jsdom
//
// The extension frame follows the tab: it shows the address of the active tab's tier, keeps the frame of the tab you
// left, and picks up a tab the backend learned of after the screen was loaded.
import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, cleanup, act } from '@testing-library/react'

const PERSONAL = 'https://host.example:3456/'
const COMPANY = 'https://host.example:3457/'

const answer = vi.hoisted(() => ({ tabUrls: {} }))

vi.mock('../../../src/_common/api.js', () => ({
  apiFetch: async () => ({
    ok: true,
    json: async () => [{
      id: 'board', title: 'Tasks', icon: '📋', path: '/ext/board/', view: 'page',
      url: PERSONAL, tab_urls: { ...answer.tabUrls },
    }],
  }),
}))

import ExtensionHost from '../../../src/features/extensions/ExtensionHost.jsx'
import { setActiveId } from '../../../src/state/sessions.js'
import { setOverlay } from '../../../src/state/ui.js'

afterEach(() => {
  cleanup()
  setOverlay('extensionOpen', null)
})

const frames = (container) => [...container.querySelectorAll('iframe')]
const shown = (container) => frames(container).filter((f) => !f.classList.contains('inactive')).map((f) => f.getAttribute('src'))
const settle = () => act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)) })

describe('features/extensions — the frame follows the tab', () => {
  it('shows the address of the active tab and keeps the frame of the tab you left', async () => {
    answer.tabUrls = { company: COMPANY }
    setActiveId('home')
    const { container } = render(<ExtensionHost />)
    await settle()
    act(() => setOverlay('extensionOpen', 'board'))
    await settle()
    expect(shown(container)).toEqual([PERSONAL])
    const personalFrame = frames(container)[0]

    act(() => setActiveId('company'))
    await settle()
    expect(shown(container)).toEqual([COMPANY])
    expect(frames(container)).toHaveLength(2)

    act(() => setActiveId('home'))
    await settle()
    expect(shown(container)).toEqual([PERSONAL])
    expect(frames(container)[0]).toBe(personalFrame)
  })

  it('asks again on a switch, so a tab started after the screen was loaded gets its own address', async () => {
    answer.tabUrls = {}
    setActiveId('home')
    const { container } = render(<ExtensionHost />)
    await settle()
    act(() => setOverlay('extensionOpen', 'board'))
    await settle()

    answer.tabUrls = { later: COMPANY }
    act(() => setActiveId('later'))
    await settle()
    expect(shown(container)).toEqual([COMPANY])
  })
})

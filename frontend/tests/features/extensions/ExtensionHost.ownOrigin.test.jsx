// @vitest-environment jsdom
// @vitest-environment-options { "url": "http://127.0.0.1:8765/" }
//
// An extension with a port of its own, on the screen of the machine itself: the frame shows its local address, and an
// extension without one gets no frame and a line saying so.
import { describe, it, expect, vi, afterEach } from 'vitest'
import { render, cleanup, act, screen } from '@testing-library/react'

vi.mock('../../../src/_common/api.js', () => ({
  apiFetch: async () => ({
    ok: true,
    json: async () => [
      { id: 'daw', title: 'DAW', icon: '🎚', path: '/ext/daw/', view: 'band', https_port: 8444, local_url: 'http://127.0.0.1:8090/' },
      { id: 'away', title: 'Away', icon: '🧩', path: '/ext/away/', view: 'band', https_port: 8445 },
    ],
  }),
}))

import ExtensionHost from '../../../src/features/extensions/ExtensionHost.jsx'
import { setOverlay } from '../../../src/state/ui.js'

afterEach(() => {
  cleanup()
  setOverlay('extensionOpen', null)
})

const settle = () => act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)) })

describe('features/extensions — an extension on an origin of its own', () => {
  it('frames the local address, and says so when there is none', async () => {
    const { container } = render(<ExtensionHost />)
    await settle()

    act(() => setOverlay('extensionOpen', 'away'))
    await settle()
    expect(container.querySelector('iframe')).toBe(null)
    expect(screen.getByTestId('extension-unopenable')).toBeTruthy()

    act(() => setOverlay('extensionOpen', 'daw'))
    await settle()
    expect(container.querySelector('iframe').getAttribute('src')).toBe('http://127.0.0.1:8090/')
    expect(screen.queryByTestId('extension-unopenable')).toBe(null)
  })
})

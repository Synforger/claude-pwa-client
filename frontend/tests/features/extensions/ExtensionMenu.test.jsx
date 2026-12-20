// @vitest-environment jsdom
//
// A list of extensions that could not be loaded is not kept: the screen asks again when it connects to the backend and
// when 🧩 is pressed. A list that was loaded is kept.
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, cleanup, act, fireEvent } from '@testing-library/react'

const BOARD = { id: 'board', title: 'Tasks', icon: '📋', path: '/ext/board/', url: 'https://host.example:3456/' }

// What the backend does with each `GET /extensions`, and how many it got.
const backend = vi.hoisted(() => ({ answer: null, asked: 0 }))

vi.mock('../../../src/_common/api.js', () => ({
  apiFetch: () => {
    backend.asked += 1
    return backend.answer()
  },
}))

const lists = (declared) => () => Promise.resolve({ ok: true, json: async () => declared })
const refuses = () => Promise.resolve({ ok: false })

let ExtensionMenu
beforeEach(async () => {
  // The loaded list lives in the module, so each test starts with a fresh one.
  vi.resetModules()
  backend.asked = 0
  ExtensionMenu = (await import('../../../src/features/extensions/ExtensionMenu.jsx')).default
})
afterEach(cleanup)

const settle = () => act(async () => { await new Promise((resolve) => setTimeout(resolve, 0)) })
const connect = async () => {
  act(() => { window.dispatchEvent(new Event('cpc:connected')) })
  await settle()
}
const show = async () => {
  const view = render(<ExtensionMenu />)
  await settle()
  const find = (id) => view.container.querySelector(`[data-testid=${id}]`)
  return { slot: () => find('extension-menu-toggle'), item: () => find('extension-item-board') }
}

describe('features/extensions — a list that could not be loaded', () => {
  it('is asked for again when the screen connects to the backend', async () => {
    backend.answer = () => Promise.reject(new Error('backend restarting'))
    const menu = await show()
    expect(backend.asked).toBe(1)

    backend.answer = lists([BOARD])
    await connect()
    fireEvent.contextMenu(menu.slot())
    expect(menu.item()).not.toBeNull()
  })

  it('is asked for again when 🧩 is pressed, and opens once it is there', async () => {
    backend.answer = refuses
    const menu = await show()

    fireEvent.click(menu.slot())
    await settle()
    expect(backend.asked).toBe(2)
    expect(menu.item()).toBeNull()

    backend.answer = lists([BOARD])
    fireEvent.click(menu.slot())
    await settle()
    expect(menu.item()).not.toBeNull()
  })

  it('is asked for again when the connection opened while the failing request was still out', async () => {
    let fail
    backend.answer = () => new Promise((resolve) => { fail = () => resolve({ ok: false }) })
    const menu = await show()
    await connect()
    expect(backend.asked).toBe(1)

    backend.answer = lists([BOARD])
    await act(async () => { fail() })
    await settle()
    expect(backend.asked).toBe(2)
    fireEvent.contextMenu(menu.slot())
    expect(menu.item()).not.toBeNull()
  })
})

describe('features/extensions — a list that was loaded', () => {
  it('is not asked for again', async () => {
    backend.answer = lists([BOARD])
    const menu = await show()

    await connect()
    fireEvent.click(menu.slot())
    fireEvent.contextMenu(menu.slot())
    await settle()
    expect(backend.asked).toBe(1)
  })

  it('is kept when nothing is declared, and shows no button', async () => {
    backend.answer = lists([])
    const menu = await show()

    await connect()
    expect(menu.slot()).toBeNull()
    expect(backend.asked).toBe(1)
  })
})

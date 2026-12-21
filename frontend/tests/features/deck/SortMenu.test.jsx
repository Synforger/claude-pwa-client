// @vitest-environment jsdom
//
// The choices of the order and the headings of the proposals: two buttons on a wide bar, one button with both in one face on a narrow one,
// the screen offering only the orders and headings that mean something there, and what is chosen kept for the screen.
import { describe, it, expect, beforeEach, afterEach } from 'vitest'
import { render, cleanup, fireEvent, screen, act } from '@testing-library/react'
import SortMenu from '../../../src/features/deck/SortMenu.jsx'
import { choiceOf, resetSort } from '../../../src/features/deck/sortState.js'

// the words are the keys, so what a test reads is what the screen asks for
const t = (key) => key
const ID = 'deck-sort'

beforeEach(() => act(() => resetSort()))
afterEach(() => { cleanup(); act(() => resetSort()) })

const press = (testId) => fireEvent.click(screen.getByTestId(testId))
const choose = (testId, value) => fireEvent.change(screen.getByTestId(testId), { target: { value } })
const optionsOf = (testId) => [...screen.getByTestId(testId).querySelectorAll('option')].map((node) => node.value)
const mount = (screenName, narrow = false) => render(<SortMenu screen={screenName} narrow={narrow} t={t} testId={ID} />)

describe('a wide bar', () => {
  it('has the order and the group as two buttons, with nothing open', () => {
    mount('proposals')
    for (const id of [`${ID}-button`, `${ID}-group-button`]) expect(screen.getByTestId(id)).toBeTruthy()
    expect(screen.queryByTestId(`${ID}-face`)).toBeNull()
    expect(screen.queryByTestId(`${ID}-group-face`)).toBeNull()
  })

  it('opens the face of the order under its button and the face of the group under the other, each by itself', () => {
    mount('proposals')
    press(`${ID}-button`)
    expect(screen.getByTestId(`${ID}-order`).value).toBe('waiting')
    expect(screen.queryByTestId(`${ID}-group`)).toBeNull()
    press(`${ID}-group-button`)
    expect(screen.getByTestId(`${ID}-group`).value).toBe('none')
  })

  it('writes what is picked for the screen, and a pick reaches nothing else', () => {
    mount('proposals')
    press(`${ID}-button`)
    choose(`${ID}-order`, 'count')
    press(`${ID}-group-button`)
    choose(`${ID}-group`, 'tier')
    expect(choiceOf('proposals')).toEqual({ order: 'count', group: 'tier' })
    expect(choiceOf('list')).toEqual({ order: 'rank', group: 'none' })
  })
})

describe('what each screen offers', () => {
  const offered = (screenName) => {
    mount(screenName)
    press(`${ID}-button`)
    press(`${ID}-group-button`)
    return { orders: optionsOf(`${ID}-order`), groups: optionsOf(`${ID}-group`) }
  }

  it('gives the proposals the longest waiting, the day they were made and the count of entries, and the tier alone as a heading', () => {
    const { orders, groups } = offered('proposals')
    expect(orders).toEqual(['waiting', 'created_new', 'created_old', 'count'])
    expect(groups).toEqual(['none', 'tier'])
  })
})

describe('a narrow bar', () => {
  it('has one button, and its face holds the order and the group together', () => {
    mount('proposals', true)
    expect(screen.queryByTestId(`${ID}-group-button`)).toBeNull()
    press(`${ID}-button`)
    for (const id of [`${ID}-order`, `${ID}-group`]) expect(screen.getByTestId(id)).toBeTruthy()
    choose(`${ID}-order`, 'created_old')
    choose(`${ID}-group`, 'tier')
    expect(choiceOf('proposals')).toEqual({ order: 'created_old', group: 'tier' })
  })

  it('offers the proposals only the orders and the heading that mean something there', () => {
    mount('proposals', true)
    press(`${ID}-button`)
    expect(optionsOf(`${ID}-order`)).toEqual(['waiting', 'created_new', 'created_old', 'count'])
    expect(optionsOf(`${ID}-group`)).toEqual(['none', 'tier'])
  })

  it('shuts the face with a press outside it and with Escape', () => {
    mount('proposals', true)
    press(`${ID}-button`)
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByTestId(`${ID}-face`)).toBeNull()
    press(`${ID}-button`)
    fireEvent.mouseDown(document.body)
    expect(screen.queryByTestId(`${ID}-face`)).toBeNull()
  })
})

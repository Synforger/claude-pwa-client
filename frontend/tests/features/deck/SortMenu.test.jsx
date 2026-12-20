// @vitest-environment jsdom
//
// The choices of the order, the headings and the shape of the list, your turn and the proposals: two buttons and a switch [tree | flat] on a wide bar, one button with the three in one face on a narrow one,
// each screen offering only the orders and headings that mean something there, and what is chosen kept for the screen.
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
  it('has the order and the group as two buttons and, for the list, the switch of the form, with nothing open', () => {
    mount('list')
    for (const id of [`${ID}-button`, `${ID}-group-button`, `${ID}-shape`]) expect(screen.getByTestId(id)).toBeTruthy()
    expect(screen.queryByTestId(`${ID}-face`)).toBeNull()
    expect(screen.queryByTestId(`${ID}-group-face`)).toBeNull()
    expect(screen.getByTestId(`${ID}-shape-tree`).getAttribute('aria-pressed')).toBe('true')
  })

  it('opens the face of the order under its button and the face of the group under the other, each by itself', () => {
    mount('turn')
    expect(screen.queryByTestId(`${ID}-shape`)).toBeNull()
    press(`${ID}-button`)
    expect(screen.getByTestId(`${ID}-order`).value).toBe('due')
    expect(screen.queryByTestId(`${ID}-group`)).toBeNull()
    press(`${ID}-group-button`)
    expect(screen.getByTestId(`${ID}-group`).value).toBe('band')
  })

  it('writes what is picked for the screen, and a pick reaches nothing else', () => {
    mount('turn')
    press(`${ID}-button`)
    choose(`${ID}-order`, 'waiting')
    press(`${ID}-group-button`)
    choose(`${ID}-group`, 'tier')
    expect(choiceOf('turn')).toEqual({ order: 'waiting', group: 'tier' })
    expect(choiceOf('proposals')).toEqual({ order: 'waiting', group: 'none' })
  })
})

describe('what each screen offers', () => {
  const offered = (screenName) => {
    mount(screenName)
    press(`${ID}-button`)
    press(`${ID}-group-button`)
    return { orders: optionsOf(`${ID}-order`), groups: optionsOf(`${ID}-group`) }
  }

  it('gives the list the hand\'s order and the heaviest, and every heading', () => {
    const { orders, groups } = offered('list')
    expect(orders).toEqual(['due', 'rank', 'hand', 'created_new', 'created_old', 'moved_new', 'moved_old', 'heavy'])
    expect(groups).toEqual(['none', 'band', 'state', 'tier', 'milestone'])
  })

  it('gives your turn the longest waiting and no hand\'s order and no heaviest', () => {
    const { orders, groups } = offered('turn')
    expect(orders).toEqual(['due', 'rank', 'waiting', 'created_new', 'created_old', 'moved_new', 'moved_old'])
    expect(groups).toEqual(['none', 'band', 'state', 'tier', 'milestone'])
  })

  it('gives the proposals the longest waiting, the day they were made and the count of entries, and the tier alone as a heading', () => {
    const { orders, groups } = offered('proposals')
    expect(orders).toEqual(['waiting', 'created_new', 'created_old', 'count'])
    expect(groups).toEqual(['none', 'tier'])
  })
})

describe('the list as a tree or flat', () => {
  it('switches the form and reads the choice of the form: the headings are open only for the flat list, and the tree says why they are not', () => {
    mount('list')
    press(`${ID}-group-button`)
    expect(screen.getByTestId(`${ID}-group`).disabled).toBe(true)
    expect(screen.getByTestId(`${ID}-group-note`)).toBeTruthy()
    press(`${ID}-shape-flat`)
    expect(screen.getByTestId(`${ID}-shape-flat`).getAttribute('aria-pressed')).toBe('true')
    expect(screen.getByTestId(`${ID}-group`).disabled).toBe(false)
    expect(screen.getByTestId(`${ID}-group`).value).toBe('band')
    expect(screen.queryByTestId(`${ID}-group-note`)).toBeNull()
    press(`${ID}-button`)
    expect(screen.getByTestId(`${ID}-order`).value).toBe('due')
    press(`${ID}-shape-tree`)
    expect(screen.getByTestId(`${ID}-order`).value).toBe('rank')
  })
})

describe('a narrow bar', () => {
  it('has one button, and its face holds the form, the order and the group together', () => {
    mount('list', true)
    expect(screen.queryByTestId(`${ID}-group-button`)).toBeNull()
    expect(screen.queryByTestId(`${ID}-shape`)).toBeNull()
    press(`${ID}-button`)
    for (const id of [`${ID}-shape`, `${ID}-order`, `${ID}-group`]) expect(screen.getByTestId(id)).toBeTruthy()
    press(`${ID}-shape-flat`)
    choose(`${ID}-order`, 'heavy')
    choose(`${ID}-group`, 'state')
    expect(choiceOf('list')).toEqual({ order: 'heavy', group: 'state', shape: 'flat' })
  })

  it('has no form for your turn and the proposals, only the order and the group', () => {
    mount('proposals', true)
    press(`${ID}-button`)
    expect(screen.queryByTestId(`${ID}-shape`)).toBeNull()
    expect(optionsOf(`${ID}-order`)).toEqual(['waiting', 'created_new', 'created_old', 'count'])
    expect(optionsOf(`${ID}-group`)).toEqual(['none', 'tier'])
  })

  it('shuts the face with a press outside it and with Escape', () => {
    mount('turn', true)
    press(`${ID}-button`)
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByTestId(`${ID}-face`)).toBeNull()
    press(`${ID}-button`)
    fireEvent.mouseDown(document.body)
    expect(screen.queryByTestId(`${ID}-face`)).toBeNull()
  })
})

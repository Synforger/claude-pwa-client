// @vitest-environment jsdom
import { describe, it, expect, beforeEach, afterEach } from 'vitest'
import { act } from '@testing-library/react'
import { applyBoardRead, resetBoard } from '../../../../src/features/deck/boardState.js'
import { closePage, followHash, getSnapshot, hashOf, openPage, openRowOnPage, pageFromHash } from '../../../../src/features/deck/pages/pageState.js'
import { closeSheet, getSnapshot as getSheet } from '../../../../src/features/deck/sheetState.js'
import { OUTLOOK_RESPONSE, PERSONAL_ITEMS, TODAY } from '../sampleBoard.js'

const read = () => act(() => applyBoardRead({ items: { today: TODAY, books: [{ name: 'personal', items: PERSONAL_ITEMS, links: [], health_advice: {} }] }, outlook: OUTLOOK_RESPONSE }))

beforeEach(() => { window.location.hash = '' })
afterEach(() => act(() => { closePage(); closeSheet(); resetBoard() }))

describe('the address of a page', () => {
  it('is written and read back for each kind of page', () => {
    expect(hashOf({ kind: 'project', book: 'personal', id: 2 })).toBe('#deck/project/personal/2')
    expect(hashOf({ kind: 'book', book: 'my book', id: null })).toBe('#deck/book/my%20book')
    for (const page of [{ kind: 'goal', book: 'personal', id: 1 }, { kind: 'milestone', book: 'a b', id: 9 }, { kind: 'book', book: 'personal', id: null }]) expect(pageFromHash(hashOf(page))).toEqual(page)
  })

  it('names no page for an address that is not one', () => {
    for (const hash of ['', '#other', '#deck/', '#deck/task/personal/3', '#deck/project/personal', '#deck/project/personal/x']) expect(pageFromHash(hash)).toBeNull()
  })
})

describe('going to a page', () => {
  it('keeps the page and writes it in the address, and leaving takes both away', () => {
    act(() => openPage({ kind: 'goal', book: 'personal', id: 1 }))
    expect(getSnapshot().page).toEqual({ kind: 'goal', book: 'personal', id: 1 })
    expect(window.location.hash).toBe('#deck/goal/personal/1')
    act(() => closePage())
    expect(getSnapshot().page).toBeNull()
    expect(window.location.hash).toBe('')
  })

  it('follows the address when it changes', () => {
    const stop = followHash()
    act(() => { window.location.hash = '#deck/project/personal/2'; window.dispatchEvent(new HashChangeEvent('hashchange')) })
    expect(getSnapshot().page).toEqual({ kind: 'project', book: 'personal', id: 2 })
    stop()
  })
})

describe('opening a row where it is read', () => {
  it('goes to the page of a goal or a project', () => {
    openRowOnPage({ book: 'personal', id: 1, level: 'goal', parent_id: null })
    expect(getSnapshot().page).toEqual({ kind: 'goal', book: 'personal', id: 1 })
    openRowOnPage({ book: 'personal', id: 2, level: 'project', parent_id: 1 })
    expect(getSnapshot().page).toEqual({ kind: 'project', book: 'personal', id: 2 })
  })

  it('opens a task, and a request under a task, as a sheet over the page of the project they are under', async () => {
    await read()
    openRowOnPage({ book: 'personal', id: 5, level: 'task', parent_id: 2 })
    expect(getSnapshot().page).toEqual({ kind: 'project', book: 'personal', id: 2 })
    expect(getSheet().target).toEqual({ kind: 'row', book: 'personal', id: 5 })
    openRowOnPage({ book: 'personal', id: 13, level: 'subtask', parent_id: 5 })
    expect(getSnapshot().page).toEqual({ kind: 'project', book: 'personal', id: 2 })
    expect(getSheet().target).toEqual({ kind: 'row', book: 'personal', id: 13 })
  })

  it('opens only the sheet for a row with no project over it', async () => {
    await read()
    openRowOnPage({ book: 'personal', id: 99, level: 'task', parent_id: null })
    expect(getSnapshot().page).toBeNull()
    expect(getSheet().target).toEqual({ kind: 'row', book: 'personal', id: 99 })
  })
})

// @vitest-environment jsdom
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { firstFormOf } from '../../../../src/features/deck/pages/pageGroup.js'
import { lastFormOf, lastViewOf, rememberForm, rememberView } from '../../../../src/features/deck/pages/pageMemory.js'

function makeLocalStorage() {
  let held = {}
  return { getItem: (key) => (key in held ? held[key] : null), setItem: (key, value) => { held[key] = String(value) }, removeItem: (key) => { delete held[key] } }
}

beforeEach(() => vi.stubGlobal('localStorage', makeLocalStorage()))
afterEach(() => vi.unstubAllGlobals())

describe('what the device remembers of the pages', () => {
  it('knows no view and no form of a kind of page that was not seen', () => {
    expect(lastViewOf('goal')).toBeNull()
    expect(lastFormOf('goal', 'table')).toBeNull()
  })

  it('keeps the view each kind of page was last seen in, apart from the others', () => {
    rememberView('goal', 'kanban')
    rememberView('project', 'gantt')
    expect([lastViewOf('goal'), lastViewOf('project'), lastViewOf('milestone')]).toEqual(['kanban', 'gantt', null])
  })

  it('keeps the form of each group and puts it back as it was', () => {
    const form = firstFormOf('milestone', 'table')
    rememberForm('milestone', 'table', { ...form, display: { ...form.display, tableGroup: ['state'] } })
    expect(lastFormOf('milestone', 'table').display.tableGroup).toEqual(['state'])
    expect(lastFormOf('milestone', 'gantt')).toBeNull()
    expect(lastFormOf('goal', 'table')).toBeNull()
  })

  it('takes a view or a form that is not one for none', () => {
    localStorage.setItem('cpc_deck_page_memory', JSON.stringify({ views: { goal: 'tree' }, forms: { 'goal:table': { kind: 'tree' } } }))
    expect(lastViewOf('goal')).toBeNull()
    expect(lastFormOf('goal', 'table')).toBeNull()
    localStorage.setItem('cpc_deck_page_memory', 'not json')
    expect(lastViewOf('goal')).toBeNull()
  })
})

// The order of the tabs inside a folder of the conversation list: pinned tabs first in the operator's order, then by
// when each line of parents last landed, in every kind of folder.
import { describe, it, expect, beforeEach } from 'vitest'
import { folderTree } from '../../../src/features/session-drawer/folderTree.js'
import { orderByLanding, orderFieldsOf, pinnedIds } from '../../../src/features/session-drawer/landingOrder.js'

const store = new Map()
globalThis.localStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => { store.set(k, String(v)) },
  removeItem: (k) => { store.delete(k) },
}
beforeEach(() => {
  store.clear()
  globalThis.sessionStorage?.clear()   // each test is a new window (= the folds a window keeps, `windowGet`)
})

const tab = (id, extra = {}) => ({ id, agent_id: 'main', created_at: 1, ...extra })
const ids = tabs => tabs.map(t => t.id)
const sessionIds = rows => rows.filter(r => r.kind === 'session').map(r => r.session.id)

describe('orderByLanding', () => {
  it('puts the tab that landed last on top and a tab that never landed by when it was made', () => {
    const tabs = [tab('old', { landed_at: 100 }), tab('new', { landed_at: 300 }), tab('mid', { landed_at: 200 }),
      tab('never', { created_at: 150 })]
    expect(ids(orderByLanding(tabs, ''))).toEqual(['new', 'mid', 'never', 'old'])
  })

  it('puts the pinned tabs first in the operator\'s order, then the rest by landing', () => {
    const tabs = [tab('a', { landed_at: 900 }), tab('b', { landed_at: 100, pin: 1, pin_folder: 'f' }),
      tab('c', { landed_at: 500 }), tab('d', { landed_at: 50, pin: 0, pin_folder: 'f' })]
    expect(ids(orderByLanding(tabs, 'f'))).toEqual(['d', 'b', 'a', 'c'])
    expect(pinnedIds(tabs, 'f')).toEqual(['d', 'b'])
  })

  it('does not count a pin made in another folder', () => {
    const tabs = [tab('a', { landed_at: 900 }), tab('b', { landed_at: 100, pin: 0, pin_folder: 'elsewhere' })]
    expect(ids(orderByLanding(tabs, 'f'))).toEqual(['a', 'b'])
    expect(pinnedIds(tabs, 'f')).toEqual([])
  })

  it('keeps a child under its parent and moves the line by the newest landing of the parent and its descendants', () => {
    const tabs = [
      tab('solo', { landed_at: 200 }),
      tab('parent', { landed_at: 100 }),
      tab('child-a', { landed_at: 150, parent_id: 'parent' }),
      tab('child-b', { landed_at: 300, parent_id: 'parent' }),
      tab('grandchild', { landed_at: 120, parent_id: 'child-a' }),
    ]
    // the children keep the order they were given
    expect(ids(orderByLanding(tabs, ''))).toEqual(['parent', 'child-a', 'child-b', 'grandchild', 'solo'])
  })

  it('orders the tabs below one parent as they were given, not by landing', () => {
    const tabs = [tab('p', { landed_at: 10 }), tab('x', { landed_at: 1, parent_id: 'p' }), tab('y', { landed_at: 9, parent_id: 'p' })]
    expect(ids(orderByLanding(tabs, ''))).toEqual(['p', 'x', 'y'])
  })

  it('keeps the given order of tabs that landed and were made at the same time', () => {
    const tabs = [tab('b'), tab('a'), tab('c')]
    expect(ids(orderByLanding(tabs, ''))).toEqual(['b', 'a', 'c'])
  })

  it('follows the settled fields it is given instead of the live ones of a tab', () => {
    const tabs = [tab('a', { landed_at: 100 }), tab('b', { landed_at: 900 })]
    const settled = orderFieldsOf([{ ...tabs[0], landed_at: 100 }, { ...tabs[1], landed_at: 50 }])
    expect(ids(orderByLanding(tabs, '', settled))).toEqual(['a', 'b'])
    expect(ids(orderByLanding(tabs, ''))).toEqual(['b', 'a'])
  })

  it('does not change the list it is given', () => {
    const tabs = [tab('a', { landed_at: 1 }), tab('b', { landed_at: 2 })]
    orderByLanding(tabs, '')
    expect(ids(tabs)).toEqual(['a', 'b'])
  })
})

describe('the order in each kind of folder of the tree', () => {
  const AGENTS = [{ id: 'main', display_name: 'Main' }, { id: 'helper', display_name: 'Helper' }]
  const open = { toggledFolders: { has: key => key.includes('/') || key === '~other' }, openedSessions: { has: () => true } }

  it('orders an agent\'s folder, a project folder and a list_folder folder by landing, subfolders after the tabs', () => {
    const tabs = [
      tab('agent-old', { agent_id: 'main', tier: 'normal', landed_at: 10 }),
      tab('agent-new', { agent_id: 'main', tier: 'normal', landed_at: 20 }),
      tab('proj-old', { agent_id: 'main', tier: 'tiers/Platform', landed_at: 11 }),
      tab('proj-new', { agent_id: 'main', tier: 'tiers/Platform', landed_at: 21 }),
      tab('game-old', { agent_id: 'helper', list_folder: 'main/Game', landed_at: 12 }),
      tab('game-new', { agent_id: 'helper', list_folder: 'main/Game', landed_at: 22 }),
      tab('helper', { agent_id: 'helper', tier: 'normal', landed_at: 5 }),
    ]
    const rows = folderTree(tabs, { agents: AGENTS, ...open })
    expect(sessionIds(rows)).toEqual(['agent-new', 'agent-old', 'game-new', 'game-old', 'proj-new', 'proj-old', 'helper'])      // subfolders by name
  })

  it('orders the folder "Other" and a folder inside it the same way', () => {
    const tabs = [
      tab('top', { tier: 'normal', landed_at: 1 }),
      tab('other-old', { tier: 'normal', list_in_other: true, landed_at: 10 }),
      tab('other-new', { tier: 'normal', list_in_other: true, landed_at: 20 }),
      tab('inner-old', { tier: 'tiers/Platform', list_in_other: true, landed_at: 11 }),
      tab('inner-new', { tier: 'tiers/Platform', list_in_other: true, landed_at: 21 }),
    ]
    expect(sessionIds(folderTree(tabs, { agents: [AGENTS[0]], ...open })))
      .toEqual(['top', 'other-new', 'other-old', 'inner-new', 'inner-old'])
  })

  it('marks the pinned rows with the folder they are listed in and their place among the pins', () => {
    const tabs = [
      tab('a', { tier: 'normal', landed_at: 1, pin: 0, pin_folder: '' }),
      tab('b', { tier: 'normal', landed_at: 9, pin: 1, pin_folder: '' }),
      tab('c', { tier: 'normal', landed_at: 5 }),
    ]
    const rows = folderTree(tabs, { agents: [AGENTS[0]], ...open }).filter(r => r.kind === 'session')
    expect(rows.map(r => [r.session.id, r.folderKey, r.pinned, r.pinFirst, r.pinLast])).toEqual([
      ['a', '', true, true, false], ['b', '', true, false, true], ['c', '', false, false, false],
    ])
  })
})

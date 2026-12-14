// The folder of a tier whose own tab is in it: that tab's row stands in the place of the heading row.
import { describe, it, expect, beforeEach } from 'vitest'
import { OTHER_FOLDER_KEY, folderTree } from '../../../src/features/session-drawer/folderTree.js'

const store = new Map()
globalThis.localStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => { store.set(k, String(v)) },
  removeItem: (k) => { store.delete(k) },
}

const AP = 'tiers/AP'
const DECK = 'tiers/AP/tiers/Deck'
const WATCH = 'tiers/AP/tiers/Watch'
const APP = 'tiers/AP/tiers/Client/tiers/App'
const CLIENT = 'tiers/AP/tiers/Client'

// a tab; `placedFor` makes it the tab the backend placed for that tier (`tier_tab`)
const tab = (id, tier, { parent = null, child = false, placedFor = null, agent = 'main' } = {}) =>
  ({ id, tier, agent_id: agent, parent_id: parent, child, tier_tab: placedFor })
const AGENTS = [{ id: 'main', display_name: 'Main' }, { id: 'helper', display_name: 'Helper' }]

const every = { has: () => true }
// every folder below an agent's switched open, every parent tab opened
const OPEN = { toggledFolders: { has: key => key.includes('/') }, openedSessions: every }
const CLOSED = { toggledFolders: new Set(), openedSessions: new Set() }

const shape = rows => rows.map(r => (r.kind === 'folder'
  ? ['folder', r.key, r.depth]
  : [r.session.id, r.depth, r.nested, r.tierHead === true]))

beforeEach(() => {
  store.clear()
  globalThis.sessionStorage?.clear()   // each test is a new window (= the folds a window keeps, `windowGet`)
})

describe('the tab of a tier in the place of the heading row', () => {
  it('shows one row for a folder and its tier tab, at the depth of the folder, and keeps the folder without one', () => {
    const tabs = [
      tab('deck', DECK, { placedFor: DECK }),
      tab('watch-note', WATCH),
      tab('ap', AP, { placedFor: AP }),
    ]
    expect(shape(folderTree(tabs, { agents: AGENTS, ...OPEN }))).toEqual([
      ['ap', 0, false, true],
      ['deck', 1, false, true],
      ['folder', 'main/AP/Watch', 1],      // its tier has no tab of its own yet: the heading stays
      ['watch-note', 2, false, false],
    ])
  })

  it('puts the forks and child tabs under it, then the other tabs of the tier, then the folders below', () => {
    const tabs = [
      tab('other-tab', DECK),
      tab('fork-2', DECK, { parent: 'deck' }),
      tab('deck', DECK, { placedFor: DECK }),
      tab('kid', DECK, { parent: 'deck', child: true }),
      tab('grandkid', DECK, { parent: 'kid', child: true }),
      tab('deeper', `${DECK}/tiers/Sub`),
      tab('ap', AP, { placedFor: AP }),
    ]
    expect(shape(folderTree(tabs, { agents: AGENTS, ...OPEN }))).toEqual([
      ['ap', 0, false, true],
      ['deck', 1, false, true],
      ['fork-2', 2, true, false],
      ['kid', 2, true, false],
      ['grandkid', 3, true, false],
      ['other-tab', 2, false, false],      // a tab of the tier that is neither a fork nor a child of its tab
      ['folder', 'main/AP/Deck/Sub', 2],   // the tier below has no tab of its own placed, so its heading stays
      ['deeper', 3, false, false],
    ])
  })

  it('nests three tiers and makes the tab of each its own heading', () => {
    const tabs = [
      tab('app', APP, { placedFor: APP }),
      tab('app-kid', APP, { parent: 'app', child: true }),
      tab('client', CLIENT, { placedFor: CLIENT }),
      tab('ap', AP, { placedFor: AP }),
    ]
    expect(shape(folderTree(tabs, { agents: AGENTS, ...OPEN }))).toEqual([
      ['ap', 0, false, true],
      ['client', 1, false, true],
      ['app', 2, false, true],
      ['app-kid', 3, true, false],
    ])
  })

  it('folds with the key of the folder and hides all it holds, the tiers below too, with their most urgent badge', () => {
    const tabs = [
      tab('ap', AP, { placedFor: AP }),
      tab('deck', DECK, { placedFor: DECK }),
      tab('fork', DECK, { parent: 'deck' }),
      tab('note', AP),
    ]
    const badges = { fork: { kind: 'new', label: '●' }, note: { kind: 'pending', label: '?' } }
    const rows = folderTree(tabs, { agents: AGENTS, badges, toggledFolders: new Set(), openedSessions: every })
    // the folder of the first tier starts folded: its row hides the other tab of the tier and the tier below
    expect(shape(rows)).toEqual([['ap', 0, false, true]])
    expect(rows[0]).toMatchObject({ folded: true, hidden: 3, heldCount: 3, folderKey: 'main/AP', badge: { kind: 'pending' } })
    // the key of the folder switches it open, the folders below start folded and say what they hold
    const open = folderTree(tabs, { agents: AGENTS, badges, toggledFolders: new Set(['main/AP']), openedSessions: new Set() })
    expect(shape(open)).toEqual([['ap', 0, false, true], ['note', 1, false, false], ['deck', 1, false, true]])
    expect(open[0]).toMatchObject({ folded: false, hidden: 0, badge: null })
    expect(open[2]).toMatchObject({ folded: true, hidden: 1, folderKey: 'main/AP/Deck', badge: { kind: 'new' } })
  })

  it('folds its forks and child tabs apart from its folder, in all four ways', () => {
    const tabs = [
      tab('ap', AP, { placedFor: AP }),
      tab('fork', AP, { parent: 'ap' }),
      tab('kid', AP, { parent: 'ap', child: true }),
      tab('note', AP),
      tab('client', CLIENT, { placedFor: CLIENT }),
    ]
    const badges = { kid: { kind: 'pending', label: '?' } }
    const at = (folderOpen, forksOpen) => folderTree(tabs, {
      agents: AGENTS, badges,
      toggledFolders: new Set(folderOpen ? ['main/AP'] : []),
      openedSessions: new Set(forksOpen ? ['ap'] : []),
    })
    // folder open, forks open: everything
    expect(shape(at(true, true))).toEqual([
      ['ap', 0, false, true], ['fork', 1, true, false], ['kid', 1, true, false], ['note', 1, false, false], ['client', 1, false, true]])
    expect(at(true, true)[0]).toMatchObject({ forkCount: 2, forksFolded: false, badge: null })
    // folder open, forks folded: the forks and child tabs go, the other tab of the tier and the tier below stay
    expect(shape(at(true, false))).toEqual([['ap', 0, false, true], ['note', 1, false, false], ['client', 1, false, true]])
    expect(at(true, false)[0]).toMatchObject({ folded: false, hidden: 0, forkCount: 2, forksFolded: true, badge: { kind: 'pending' } })
    // folder folded: everything goes, however the forks were left
    for (const forksOpen of [true, false]) {
      expect(shape(at(false, forksOpen))).toEqual([['ap', 0, false, true]])
      expect(at(false, forksOpen)[0]).toMatchObject({ folded: true, hidden: 4, badge: { kind: 'pending' } })
    }
  })

  it('has no fork fold when the tab has neither forks nor child tabs', () => {
    const tabs = [tab('ap', AP, { placedFor: AP }), tab('note', AP)]
    const rows = folderTree(tabs, { agents: AGENTS, toggledFolders: new Set(['main/AP']), openedSessions: new Set() })
    expect(rows[0]).toMatchObject({ tierHead: true, forkCount: 0, forksFolded: false })
  })

  it('has no fold of its own when the folder holds nothing but the tab, whatever the folder was switched to', () => {
    const tabs = [tab('deck', DECK, { placedFor: DECK })]
    // the folder of Deck starts folded, and has nothing to hide
    const rows = folderTree(tabs, { agents: AGENTS, toggledFolders: new Set(['main/AP']), openedSessions: new Set() })
    expect(shape(rows)).toEqual([['folder', 'main/AP', 0], ['deck', 1, false, true]])
    expect(rows[1]).toMatchObject({ heldCount: 0, folded: false, hidden: 0 })
  })

  it('starts with its forks and child tabs folded, as any parent tab, and opens them by its own id', () => {
    const tabs = [tab('deck', DECK, { placedFor: DECK }), tab('fork', DECK, { parent: 'deck' })]
    const toggledFolders = new Set(['main/AP', 'main/AP/Deck'])
    const rows = folderTree(tabs, { agents: AGENTS, toggledFolders, openedSessions: new Set() })
    expect(shape(rows)).toEqual([['folder', 'main/AP', 0], ['deck', 1, false, true]])
    expect(rows[1]).toMatchObject({ folded: false, forkCount: 1, forksFolded: true })
    const opened = folderTree(tabs, { agents: AGENTS, toggledFolders, openedSessions: new Set(['deck']) })
    expect(shape(opened)).toEqual([['folder', 'main/AP', 0], ['deck', 1, false, true], ['fork', 2, true, false]])
  })

  it('does not take a fork, a child tab or a tab placed for another tier for the tab of the folder', () => {
    const tabs = [
      tab('fork', DECK, { parent: 'gone', placedFor: DECK }),
      tab('misplaced', DECK, { placedFor: WATCH }),
      tab('plain', DECK),
    ]
    expect(shape(folderTree(tabs, { agents: AGENTS, ...OPEN })).map(r => r[0])).toEqual([
      'folder', 'folder', 'fork', 'misplaced', 'plain'])
  })

  it('takes the first of the tabs placed for one tier in landing order, and lists the others as tabs of the tier', () => {
    const tabs = [tab('first', DECK, { placedFor: DECK }), tab('second', DECK, { placedFor: DECK })]
    expect(shape(folderTree(tabs, { agents: AGENTS, ...OPEN }))).toEqual([
      ['folder', 'main/AP', 0],
      ['first', 1, false, true],
      ['second', 2, false, false],
    ])
  })

  it('keeps the heading of an agent, of a list_folder and of "Other"', () => {
    const tabs = [
      tab('main-deck', DECK, { placedFor: DECK }),
      tab('helper-tab', 'normal', { agent: 'helper' }),
    ]
    const rows = folderTree(tabs, { agents: AGENTS, toggledFolders: { has: () => false }, openedSessions: every })
    expect(rows.filter(r => r.kind === 'folder').map(r => r.key)).toEqual(['main', 'main/AP', 'helper'])   // AP has no tab of its own, Deck's is folded away

    const listed = [{ ...tab('listed', 'normal'), list_folder: 'main/Project' }]
    expect(folderTree(listed, { agents: AGENTS, toggledFolders: { has: () => true } }).map(r => r.kind)).toEqual(['folder', 'session'])
  })

  it('does the same inside "Other", with the keys of its own', () => {
    const away = (id, tier, extra = {}) => ({ ...tab(id, tier, extra), list_in_other: true })
    const tabs = [away('deck', DECK, { placedFor: DECK }), away('fork', DECK, { parent: 'deck' }), tab('top', 'normal')]
    const rows = folderTree(tabs, { agents: AGENTS, toggledFolders: { has: () => true }, openedSessions: every })
    expect(shape(rows)).toEqual([
      ['top', 0, false, false],
      ['folder', OTHER_FOLDER_KEY, 0],
      ['folder', `${OTHER_FOLDER_KEY}:main/AP`, 1],
      ['deck', 2, false, true],
      ['fork', 3, true, false],
    ])
    expect(rows[3].folderKey).toBe(`${OTHER_FOLDER_KEY}:main/AP/Deck`)
  })

  it('keeps the rows of a screen without tier tabs as they were', () => {
    const tabs = [tab('a', DECK), tab('b', DECK, { parent: 'a' })]
    expect(shape(folderTree(tabs, { agents: AGENTS, ...CLOSED })).map(r => r[0])).toEqual(['folder'])
  })
})

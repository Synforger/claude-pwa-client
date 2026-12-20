// The conversation list as a folder tree of tiers, and how folded folders are kept.
import { describe, it, expect, beforeEach } from 'vitest'
import { OTHER_FOLDER_KEY, TOGGLED_FOLDERS_KEY, folderTree, loadToggledFolders, tierFolders, toggleFolder } from '../../../src/features/session-drawer/folderTree.js'

const store = new Map()
globalThis.localStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => { store.set(k, String(v)) },
  removeItem: (k) => { store.delete(k) },
}

const tab = (id, tier, { agent = 'main', parent = null } = {}) => ({ id, tier, agent_id: agent, parent_id: parent })
const AGENTS = [{ id: 'main', display_name: 'Main' }, { id: 'helper', display_name: 'Helper' }]
const Platform = 'tiers/Platform'
const CLIENT = 'tiers/Platform/tiers/Client'
const SLIDES = 'tiers/Platform/tiers/Slides'
// in list order (= latest activity first)
const ONE_AGENT = [
  tab('client', CLIENT),
  tab('top', 'normal'),
  tab('slides', SLIDES),
  tab('child', CLIENT, { parent: 'client' }),
  tab('ap', Platform),
  tab('unknown', null),
]

const every = { has: () => true }
// everything opened by hand: the folders below an agent's are switched, the agent's own are left as they start
const OPEN = { toggledFolders: { has: key => key.includes('/') }, openedSessions: every }

const shape = rows => rows.map(r => (r.kind === 'folder'
  ? ['folder', r.key, r.depth, r.folded, r.count]
  : [r.session.id, r.depth, r.nested]))

beforeEach(() => {
  store.clear()
  globalThis.sessionStorage?.clear()   // each test is a new window (= the folds a window keeps, `windowGet`)
})

describe('tierFolders', () => {
  it('makes a folder of every name of a tier, outermost first', () => {
    expect(tierFolders(`${CLIENT}/tiers/App`)).toEqual(['Platform', 'Client', 'App'])   // three tiers
    expect(tierFolders(CLIENT)).toEqual(['Platform', 'Client'])                          // two
    expect(tierFolders(Platform)).toEqual(['Platform'])                                  // one
  })

  it('gives a path outside the grammar one folder, and normal, empty and missing tiers none', () => {
    expect(tierFolders('Platform')).toEqual(['Platform'])             // does not start with `tiers`
    expect(tierFolders('tiers//Client')).toEqual(['Client'])          // a name is empty (= the first name left)
    expect(tierFolders('tiers/Platform/Client')).toEqual(['Platform']) // `tiers` missing between the names
    expect(tierFolders('tiers/Platform/tiers')).toEqual(['Platform']) // ends without a name
    expect(tierFolders('normal')).toEqual([])
    expect(tierFolders('')).toEqual([])
    expect(tierFolders(null)).toEqual([])
    expect(tierFolders(undefined)).toEqual([])
  })
})

describe('folderTree', () => {
  it('puts each tab in the folder of its own tier, the folders of the tiers above it around it, in list order', () => {
    expect(shape(folderTree(ONE_AGENT, { agents: AGENTS, ...OPEN }))).toEqual([
      ['top', 0, false],
      ['unknown', 0, false],
      ['folder', 'main/Platform', 0, false, 4],
      ['ap', 1, false],
      ['folder', 'main/Platform/Client', 1, false, 2],
      ['client', 2, false],
      ['child', 3, true],          // a child tab stays under its parent, one step further in
      ['folder', 'main/Platform/Slides', 1, false, 1],
      ['slides', 2, false],
    ])
  })

  it('nests the folders of a tab three tiers deep, and gives the folder of the first tier the key it always had', () => {
    const tabs = [tab('app', `${CLIENT}/tiers/App`), tab('client', CLIENT), tab('ap', Platform)]
    const rows = folderTree(tabs, { agents: AGENTS, ...OPEN })
    expect(shape(rows)).toEqual([
      ['folder', 'main/Platform', 0, false, 3],
      ['ap', 1, false],
      ['folder', 'main/Platform/Client', 1, false, 2],
      ['client', 2, false],
      ['folder', 'main/Platform/Client/App', 2, false, 1],
      ['app', 3, false],
    ])
    expect(rows.filter(r => r.kind === 'folder').map(r => r.name)).toEqual(['Platform', 'Client', 'App'])
  })

  it('starts with the folders below an agent folded, so a folded tier hides the tiers in it', () => {
    const tabs = [tab('app', `${CLIENT}/tiers/App`), tab('client', CLIENT)]
    expect(shape(folderTree(tabs, { agents: AGENTS }))).toEqual([['folder', 'main/Platform', 0, true, 2]])
    const platform = new Set(['main/Platform'])
    expect(shape(folderTree(tabs, { agents: AGENTS, toggledFolders: platform }))).toEqual([
      ['folder', 'main/Platform', 0, false, 2],
      ['folder', 'main/Platform/Client', 1, true, 2],
    ])
  })

  it('carries the badge of a tab in a deep tier up to every folded folder above it', () => {
    const tabs = [tab('app', `${CLIENT}/tiers/App`), tab('client', CLIENT)]
    const pending = { kind: 'pending', label: '?' }
    const badges = { app: pending }
    const rows = folderTree(tabs, { agents: AGENTS, badges, toggledFolders: new Set(['main/Platform']) })
    expect(rows.find(r => r.key === 'main/Platform/Client').badge).toEqual(pending)
    expect(rows.find(r => r.key === 'main/Platform').badge).toBeNull()
  })

  it('keeps a fork or child tab under its parent even when its own tier is unknown or different', () => {
    const tabs = [tab('client', CLIENT), tab('fork', null, { parent: 'client' }), tab('child', 'normal', { parent: 'fork' })]
    expect(shape(folderTree(tabs, { agents: AGENTS, ...OPEN }))).toEqual([
      ['folder', 'main/Platform', 0, false, 3],
      ['folder', 'main/Platform/Client', 1, false, 3],
      ['client', 2, false],
      ['fork', 3, true],
      ['child', 4, true],
    ])
  })

  it('adds a folder per agent, in the order the agents are configured, when the list holds more than one', () => {
    const tabs = [tab('helper-top', 'normal', { agent: 'helper' }), ...ONE_AGENT.slice(0, 2)]
    expect(shape(folderTree(tabs, { agents: AGENTS, ...OPEN }))).toEqual([
      ['folder', 'main', 0, false, 2],
      ['top', 1, false],
      ['folder', 'main/Platform', 1, false, 1],
      ['folder', 'main/Platform/Client', 2, false, 1],
      ['client', 3, false],
      ['folder', 'helper', 0, false, 1],
      ['helper-top', 1, false],
    ])
    expect(folderTree(tabs, { agents: AGENTS })[0].name).toBe('Main')
  })

  it('hides everything below a folded folder and says how many tabs it holds', () => {
    expect(shape(folderTree(ONE_AGENT, { agents: AGENTS, openedSessions: every }))).toEqual([
      ['top', 0, false],
      ['unknown', 0, false],
      ['folder', 'main/Platform', 0, true, 4],
    ])
  })

  it('carries the most urgent badge of the tabs a folded folder hides, and none when open', () => {
    const badges = { slides: { kind: 'new', label: '●' }, child: { kind: 'pending', label: '?' } }
    const folded = folderTree(ONE_AGENT, { agents: AGENTS, badges })
    expect(folded.find(r => r.key === 'main/Platform').badge).toEqual({ kind: 'pending', label: '?' })
    const open = folderTree(ONE_AGENT, { agents: AGENTS, ...OPEN, badges })
    expect(open.find(r => r.key === 'main/Platform').badge).toBeNull()
  })

  it('puts the tabs of an agent with list_folder in that folder, under the agent the folder names', () => {
    const agents = [...AGENTS, { id: 'head', display_name: 'Head', list_folder: 'main/Platform/Heads' }]
    const tabs = [tab('h1', 'normal', { agent: 'head' }), tab('ap', Platform), tab('h2', null, { agent: 'head' })]
    // one agent folder only: the head tabs sit in main's folders, so the list holds main alone
    expect(shape(folderTree(tabs, { agents, ...OPEN }))).toEqual([
      ['folder', 'main/Platform', 0, false, 3],
      ['ap', 1, false],
      ['folder', 'main/Platform/Heads', 1, false, 2],
      ['h1', 2, false],
      ['h2', 2, false],
    ])
    // folding the project folds the heads with it
    expect(shape(folderTree(tabs, { agents }))).toEqual([
      ['folder', 'main/Platform', 0, true, 3],
    ])
  })

  it('puts the folders of every tier below the folder list_folder names', () => {
    const agents = [...AGENTS, { id: 'head', display_name: 'Head', list_folder: 'main/Platform/Heads' }]
    const tabs = [
      tab('h2', `${CLIENT}/tiers/App`, { agent: 'head' }),
      tab('h1', CLIENT, { agent: 'head' }),
      { ...tab('own', Platform, { agent: 'head' }), list_folder: 'main/Game' },
    ]
    expect(shape(folderTree(tabs, { agents, ...OPEN }))).toEqual([
      ['folder', 'main/Game', 0, false, 1],
      ['folder', 'main/Game/Platform', 1, false, 1],
      ['own', 2, false],
      ['folder', 'main/Platform', 0, false, 2],
      ['folder', 'main/Platform/Heads', 1, false, 2],
      ['folder', 'main/Platform/Heads/Platform', 2, false, 2],
      ['folder', 'main/Platform/Heads/Platform/Client', 3, false, 2],
      ['h1', 4, false],
      ['folder', 'main/Platform/Heads/Platform/Client/App', 4, false, 1],
      ['h2', 5, false],
    ])
  })

  it('shows the agent folder list_folder names even when that agent has no tab of its own', () => {
    const agents = [...AGENTS, { id: 'head', display_name: 'Head', list_folder: 'helper/Heads' }]
    const tabs = [tab('top', 'normal'), tab('h1', 'normal', { agent: 'head' })]
    const rows = folderTree(tabs, { agents, ...OPEN })
    expect(shape(rows)).toEqual([
      ['folder', 'main', 0, false, 1],
      ['top', 1, false],
      ['folder', 'helper', 0, false, 1],
      ['folder', 'helper/Heads', 1, false, 1],
      ['h1', 2, false],
    ])
    expect(rows.find(r => r.key === 'helper').name).toBe('Helper')
  })

  it('puts a tab with its own list_folder there, ahead of its agent\'s, so tabs of one agent split into folders', () => {
    const agents = [...AGENTS, { id: 'head', display_name: 'Head', list_folder: 'main/Game/Heads' }]
    const tabs = [
      { ...tab('narrator', null, { agent: 'head' }), list_folder: 'main/Game/World A' },
      { ...tab('judge', null, { agent: 'head' }), list_folder: 'main/Game/Measure' },
      tab('old', null, { agent: 'head' }),
      { ...tab('bad', null, { agent: 'head' }), list_folder: 'main' },
    ]
    expect(shape(folderTree(tabs, { agents, ...OPEN }))).toEqual([
      ['folder', 'main/Game', 0, false, 4],
      ['folder', 'main/Game/Heads', 1, false, 2],
      ['old', 2, false],
      ['bad', 2, false],
      ['folder', 'main/Game/Measure', 1, false, 1],
      ['judge', 2, false],
      ['folder', 'main/Game/World A', 1, false, 1],
      ['narrator', 2, false],
    ])
  })

  it('keeps an agent in its own folder when its list_folder is not a usable path', () => {
    for (const listFolder of ['', 'main', 'main//Heads', ' / ', 42]) {
      const agents = [...AGENTS, { id: 'head', display_name: 'Head', list_folder: listFolder }]
      const rows = folderTree([tab('top', 'normal'), tab('h1', 'normal', { agent: 'head' })], { agents })
      expect(rows.filter(r => r.kind === 'folder').map(r => r.key)).toEqual(['main', 'head'])
    }
  })

  it('folds a parent tab inside a folder as before', () => {
    const rows = folderTree(ONE_AGENT, { agents: AGENTS, toggledFolders: OPEN.toggledFolders })
    const client = rows.find(r => r.session?.id === 'client')
    expect([client.folded, client.hidden]).toEqual([true, 1])
    expect(rows.some(r => r.session?.id === 'child')).toBe(false)
  })
})

describe('how a list starts', () => {
  const tabs = [tab('helper-top', 'normal', { agent: 'helper' }), ...ONE_AGENT,
    tab('fork', 'normal', { parent: 'top' })]

  it('opens the folders of agents alone', () => {
    expect(shape(folderTree(tabs, { agents: AGENTS }))).toEqual([
      ['folder', 'main', 0, false, 7],
      ['top', 1, false],
      ['unknown', 1, false],
      ['folder', 'main/Platform', 1, true, 4],
      ['folder', 'helper', 0, false, 1],
      ['helper-top', 1, false],
    ])
  })

  it('folds an agent folder once it is switched', () => {
    const rows = folderTree(tabs, { agents: AGENTS, toggledFolders: new Set(['main']) })
    expect(shape(rows)[0]).toEqual(['folder', 'main', 0, true, 7])
  })

  it('shows on a folded parent the most urgent badge of its own and of what it hides', () => {
    const line = [tab('top', 'normal'), tab('kid', 'normal', { parent: 'top' }), tab('grand', 'normal', { parent: 'kid' })]
    const pending = { kind: 'pending', label: '?' }
    const busy = { kind: 'processing', label: '●' }
    const done = { kind: 'new', label: '●' }
    const top = (badges, openedSessions) => folderTree(line, { agents: AGENTS, badges, openedSessions })[0].badge
    expect(top({ top: busy, grand: pending })).toEqual(pending)
    expect(top({ top: busy, kid: done })).toEqual(busy)
    expect(top({ kid: done })).toEqual(done)
    expect(top({})).toBeNull()
    // an open parent says only what it has itself, and the folded one below it carries the rest
    expect(top({ grand: pending }, new Set(['top']))).toBeNull()
    expect(folderTree(line, { badges: { grand: pending }, openedSessions: new Set(['top']) })[1].badge).toEqual(pending)
  })
})

describe('the folder "Other"', () => {
  const agents = [...AGENTS,
    { id: 'asked', display_name: 'Asked', offered_for_new_tab: false, asked_by_program: true,
      list_folder: 'main/Game/World' },
    { id: 'worker', display_name: 'Worker', offered_for_new_tab: false }]
  const api = { ...tab('api_bot', null), kind: 'api' }
  const tabs = [tab('top', 'normal'), api, tab('a1', null, { agent: 'asked' }), tab('w1', 'normal', { agent: 'worker' }),
    tab('helper-top', 'normal', { agent: 'helper' })]
  // "Other" and the folder below an agent's inside it, both switched from folded to open
  const opened = new Set([OTHER_FOLDER_KEY, `${OTHER_FOLDER_KEY}:main/Game`, `${OTHER_FOLDER_KEY}:main/Game/World`])

  it('sits last and starts folded, holding API tabs and the tabs of agents a program asks, not those of child agents', () => {
    expect(shape(folderTree(tabs, { agents }))).toEqual([
      ['folder', 'main', 0, false, 1],
      ['top', 1, false],
      ['folder', 'helper', 0, false, 1],
      ['helper-top', 1, false],
      ['folder', 'worker', 0, false, 1],
      ['w1', 1, false],
      ['folder', OTHER_FOLDER_KEY, 0, true, 2],
    ])
  })

  it('holds the same tree of folders as above, one step further in, with keys of its own', () => {
    expect(shape(folderTree(tabs, { agents, toggledFolders: new Set([OTHER_FOLDER_KEY]) })).slice(6)).toEqual([
      ['folder', OTHER_FOLDER_KEY, 0, false, 2],
      ['folder', `${OTHER_FOLDER_KEY}:main`, 1, false, 2],
      ['api_bot', 2, false],
      ['folder', `${OTHER_FOLDER_KEY}:main/Game`, 2, true, 1],
    ])
    expect(shape(folderTree(tabs, { agents, toggledFolders: opened })).slice(6)).toEqual([
      ['folder', OTHER_FOLDER_KEY, 0, false, 2],
      ['folder', `${OTHER_FOLDER_KEY}:main`, 1, false, 2],
      ['api_bot', 2, false],
      ['folder', `${OTHER_FOLDER_KEY}:main/Game`, 2, false, 1],
      ['folder', `${OTHER_FOLDER_KEY}:main/Game/World`, 3, false, 1],
      ['a1', 4, false],
    ])
  })

  it('nests the folders of a tier inside it the same way as above, with keys of its own', () => {
    const deep = [{ ...tab('app', `${CLIENT}/tiers/App`), list_in_other: true }, tab('top', 'normal'), tab('helper-top', 'normal', { agent: 'helper' })]
    const open = new Set([OTHER_FOLDER_KEY, `${OTHER_FOLDER_KEY}:main/Platform`, `${OTHER_FOLDER_KEY}:main/Platform/Client`,
      `${OTHER_FOLDER_KEY}:main/Platform/Client/App`])
    expect(shape(folderTree(deep, { agents, toggledFolders: open })).slice(4)).toEqual([
      ['folder', OTHER_FOLDER_KEY, 0, false, 1],
      ['folder', `${OTHER_FOLDER_KEY}:main`, 1, false, 1],
      ['folder', `${OTHER_FOLDER_KEY}:main/Platform`, 2, false, 1],
      ['folder', `${OTHER_FOLDER_KEY}:main/Platform/Client`, 3, false, 1],
      ['folder', `${OTHER_FOLDER_KEY}:main/Platform/Client/App`, 4, false, 1],
      ['app', 5, false],
    ])
  })

  it('puts the operator\'s choice ahead of what a tab is, both ways', () => {
    const chosen = [{ ...tab('top', 'normal'), list_in_other: true }, tab('desk', 'normal'),
      { ...tab('a1', null, { agent: 'asked' }), list_in_other: false }, { ...tab('a2', null, { agent: 'asked' }), list_in_other: null }]
    const rows = folderTree(chosen, { agents, toggledFolders: new Set([...opened, 'main/Game', 'main/Game/World']) })
    expect(rows.filter(r => r.session).map(r => [r.session.id, r.inOther])).toEqual([
      ['desk', false], ['a1', false], ['top', true], ['a2', true],
    ])
  })

  it('takes forks and child tabs where the top of their line is, whatever they are or were chosen', () => {
    const line = [
      tab('desk', 'normal'),
      tab('asked-child', null, { agent: 'asked', parent: 'desk' }),
      { ...tab('asked-top', null, { agent: 'asked' }) },
      { ...tab('child', 'normal', { parent: 'asked-top' }), list_in_other: false },
    ]
    const rows = folderTree(line, { agents, toggledFolders: opened, openedSessions: every })
    expect(rows.filter(r => r.session).map(r => [r.session.id, r.nested, r.inOther])).toEqual([
      ['desk', false, false], ['asked-child', true, false], ['asked-top', false, true], ['child', true, true],
    ])
  })

  it('is not there while it would be empty', () => {
    const rows = folderTree([tab('top', 'normal'), { ...api, list_in_other: false }], { agents })
    expect(rows.some(r => r.key === OTHER_FOLDER_KEY)).toBe(false)
  })

  it('holds its tabs directly while the whole list has one agent', () => {
    expect(shape(folderTree([tab('top', 'normal'), api], { agents, toggledFolders: new Set([OTHER_FOLDER_KEY]) }))).toEqual([
      ['top', 0, false],
      ['folder', OTHER_FOLDER_KEY, 0, false, 1],
      ['api_bot', 1, false],
    ])
  })

  it('carries the most urgent badge of what it hides while folded', () => {
    const badges = { api_bot: { kind: 'new', label: '●' }, a1: { kind: 'pending', label: '?' } }
    const other = folderTree(tabs, { agents, badges }).at(-1)
    expect([other.badge, other.count]).toEqual([{ kind: 'pending', label: '?' }, 2])
  })

  it('keeps its folds on the device, apart from those of the folders above', () => {
    let toggled = toggleFolder(new Set(), OTHER_FOLDER_KEY, tabs, agents)
    toggled = toggleFolder(toggled, `${OTHER_FOLDER_KEY}:main/Game`, tabs, agents)
    toggled = toggleFolder(toggled, 'main', tabs, agents)
    expect([...loadToggledFolders()].sort()).toEqual(['main', OTHER_FOLDER_KEY, `${OTHER_FOLDER_KEY}:main/Game`])
    // no tab is in "Other" any more: its folds are dropped with the next switch
    expect([...toggleFolder(toggled, 'main', [tab('top', 'normal')], agents)]).toEqual([])
  })
})

describe('switched folders are kept per device', () => {
  it('saves a switch and reads it back', () => {
    const next = toggleFolder(new Set(), 'main/Platform', ONE_AGENT)
    expect([...next]).toEqual(['main/Platform'])
    expect(JSON.parse(store.get(TOGGLED_FOLDERS_KEY))).toEqual(['main/Platform'])
    expect([...loadToggledFolders()]).toEqual(['main/Platform'])
    expect([...toggleFolder(next, 'main/Platform', ONE_AGENT)]).toEqual([])
  })

  it('keeps the switch of a folder hidden under a folded one, and drops folders no tab is in', () => {
    const tabs = [tab('helper-top', 'normal', { agent: 'helper' }), ...ONE_AGENT]
    const next = toggleFolder(new Set(['main/Platform', 'main/Gone']), 'main', tabs)
    expect([...next].sort()).toEqual(['main', 'main/Platform'])
  })

  it('keeps the fold of a folder only list_folder makes', () => {
    const agents = [...AGENTS, { id: 'head', display_name: 'Head', list_folder: 'main/Platform/Heads' }]
    const tabs = [tab('h1', 'normal', { agent: 'head' })]
    expect([...toggleFolder(new Set(), 'main/Platform/Heads', tabs, agents)]).toEqual(['main/Platform/Heads'])
    // without the agents the folder is not known, so the fold is dropped as a folder no tab is in
    expect([...toggleFolder(new Set(), 'main/Platform/Heads', tabs)]).toEqual([])
  })

  it('starts from scratch on a device that kept the folded folders of an older build', () => {
    store.set('cpc.drawer.folded-folders', '["main/Platform"]')
    expect([...loadToggledFolders()]).toEqual([])
  })

  it('reads a broken saved value as nothing switched', () => {
    store.set(TOGGLED_FOLDERS_KEY, '{"not":"a list"}')
    expect([...loadToggledFolders()]).toEqual([])
  })
})

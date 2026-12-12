// The conversation list as a folder tree: each tab sits in the folder of its tier, and every name of a tier path
// is a folder of its own, nested (`tiers/Platform` -> Platform, `tiers/Platform/tiers/Client` -> Platform/Client,
// `tiers/Platform/tiers/Client/tiers/App` -> Platform/Client/App), under a folder per agent when the list holds
// more than one agent. A tab in a tier sits in the folder of that tier, so the list shows how the tiers nest.
// Inside a folder, its tabs come first (forks and child tabs under their parent, see
// `sessionTree`), then its subfolders by name. The folder of an agent starts open, and every folder below it and
// every parent tab starts folded. A folded folder or parent hides everything below it and carries the most urgent
// badge of what it hides. An agent with `list_folder` (`<agent id>/<folder>/...`) puts its tabs in that
// folder instead of its own, with the folders of the tier below it; so the tabs of several agents that serve one
// project fold together; a tab with its own
// `list_folder` (set by whoever made it) goes there ahead of its agent's, so tabs of one agent can sit in different
// folders. Below all of these sits the folder "Other", for the tabs the operator does not work in: it starts folded
// and holds the same tree of folders, and is not there while it would be empty. The operator's choice for a tab
// (`list_in_other`) puts it in or above that folder; without one, API tabs and the tabs of an agent a program asks
// (`asked_by_program`) are in it. As with folders, the tab at the top of a line of parents decides for the whole line.
// Inside a folder the tabs the operator pinned come first, then the rest by when each last landed (`landingOrder.js`).
// Called by the drawer; which folders were switched from how they start is kept per device.

import { isApiTab } from '../../_common/apiTab.js'
import { lsGet, lsSet } from '../../_common/storage.js'
import { orderByLanding, pinnedIds } from './landingOrder.js'
import { sessionTree } from './sessionTree.js'

export const TOGGLED_FOLDERS_KEY = 'cpc.drawer.toggled-folders'

// The key of the folder "Other"; the key of a folder inside it is this, `:` and the key it would have above
export const OTHER_FOLDER_KEY = '~other'

// The folder that holds the tiers below an agent or a tier (= the grammar of `terminal/tier.py`)
const TIERS_FOLDER = 'tiers'

// A folded folder or parent shows the first of these that any tab it stands for has
const BADGE_ORDER = ['pending', 'processing', 'new']

// The folders a tier puts a tab in, outermost first: one per name of the tier. A tier is
// `tiers/<name>/tiers/<name>/…` (the grammar of the backend's `terminal/tier.py`), so its names are the parts at the
// odd places. A path that does not follow the grammar gets one folder, named by its first name after a leading
// `tiers`. `normal` and an empty or missing tier stay in the agent's own folder.
export function tierFolders(tier) {
  if (typeof tier !== 'string' || tier === '' || tier === 'normal') return []
  const parts = tier.split('/')
  const isGrammatical = parts.length % 2 === 0 && parts.every((part, i) => part !== '' && (i % 2 === 1 || part === TIERS_FOLDER))
  if (isGrammatical) return parts.filter((_, i) => i % 2 === 1)
  const named = parts.filter(Boolean)
  return [named.length >= 2 ? named[1] : named[0]]
}

// The tab at the top of `s`'s line of parents among the listed tabs (= `s` itself when its parent is not listed)
function topParent(s, byId) {
  const seen = new Set()
  let top = s
  while (top.parent_id && byId.has(top.parent_id) && !seen.has(top.id)) {
    seen.add(top.id)
    top = byId.get(top.parent_id)
  }
  return top
}

// The names of `list_folder` (`<agent id>/<folder>/...`) of an agent or a tab, or none when it has no usable one
export function listFolder(owner) {
  if (typeof owner?.list_folder !== 'string') return []
  const names = owner.list_folder.split('/').map(name => name.trim())
  return names.length >= 2 && names.every(Boolean) ? names : []
}

// Whether `placed` (= the top of its line of parents) is in the folder "Other": as the operator chose, else by
// what the tab is
function isInOther(placed, agentsById) {
  if (typeof placed.list_in_other === 'boolean') return placed.list_in_other
  return isApiTab(placed) || agentsById.get(placed.agent_id)?.asked_by_program === true
}

// Where `placed` (= the top of its line of parents) sits: whether in "Other", the agent whose folder holds it, and
// the folders below that agent's folder (the tab's own `list_folder`, else its agent's, then the project of its tier)
function placement(placed, agentsById) {
  const inOther = isInOther(placed, agentsById)
  const own = listFolder(placed)
  const [agentKey, ...folders] = own.length ? own : listFolder(agentsById.get(placed.agent_id))
  if (agentKey) return { inOther, agentKey, folders: [...folders, ...tierFolders(placed.tier)] }
  return { inOther, agentKey: placed.agent_id || '', folders: tierFolders(placed.tier) }
}

// The keys of the folders on the way to a placement, outermost first: the agent's folder, then each folder below it
function keysOnTheWay({ inOther, agentKey, folders }) {
  const keys = [inOther ? `${OTHER_FOLDER_KEY}:${agentKey}` : agentKey]
  for (const name of folders) keys.push(`${keys.at(-1)}/${name}`)
  return keys
}

function newFolder(key, name) {
  return { key, name, sessions: [], folders: new Map() }
}

// The key of an agent's folder is the agent's id alone (inside "Other", after its prefix); a folder below it adds
// `/<name>`. So the key says how the folder starts, and a folder no one has touched needs no entry.
function isFolderFolded(key, toggled) {
  const startsFolded = key === OTHER_FOLDER_KEY || key.includes('/')
  return toggled.has(key) ? !startsFolded : startsFolded
}

function mostUrgent(badges) {
  for (const kind of BADGE_ORDER) {
    const found = badges.find(b => b?.kind === kind)
    if (found) return found
  }
  return null
}

// sorted = the tabs in the order the tabs below one parent keep. agents = the configured agents, in the
// order the folders of agents follow. order = the ordering fields the screen settled on (`orderFieldsOf`), by tab id.
// Rows are either
//   { kind: 'folder', key, name (= empty for "Other", which the screen names), depth, folded, count (= tabs below),
//     badge (= only when folded) }
//   { kind: 'session', session, depth, children, folded, hidden, nested (= under its parent tab), inOther,
//     badge (= when folded, the most urgent of its own and those it hides),
//     folderKey (= the folder it is listed in), pinned (= pinned in that folder), pinFirst / pinLast (= the first and
//     last of the pins there) }
export function folderTree(sorted, { agents = [], toggledFolders = new Set(), openedSessions = new Set(), badges = {}, order = {} } = {}) {
  const agentsById = new Map(agents.map(a => [a.id, a]))
  const byId = new Map(sorted.map(s => [s.id, s]))
  // A fork or child tab goes where its parent is, so it always stays under the parent (its own tier may not be
  // read yet, or may differ).
  const placed = sorted.map(s => [s, placement(topParent(s, byId), agentsById)])
  // Counted over the whole list, so that moving tabs into "Other" does not change the folders of those left above
  const showAgents = new Set(placed.map(([, at]) => at.agentKey)).size > 1
  const root = newFolder('', '')
  const other = newFolder(OTHER_FOLDER_KEY, '')
  for (const [s, at] of placed) {
    const [agentFolderKey, ...folderKeysBelow] = keysOnTheWay(at)
    let folder = at.inOther ? other : root
    const enter = (id, key, name) => {
      if (!folder.folders.has(id)) folder.folders.set(id, newFolder(key, name))
      folder = folder.folders.get(id)
    }
    if (showAgents) enter(at.agentKey, agentFolderKey, agentsById.get(at.agentKey)?.display_name || at.agentKey || '?')
    at.folders.forEach((name, i) => enter(name, folderKeysBelow[i], name))
    folder.sessions.push(s)
  }
  const idsInOther = new Set(placed.filter(([, at]) => at.inOther).map(([s]) => s.id))

  const agentOrder = id => {
    const at = agents.findIndex(a => a.id === id)
    return at === -1 ? agents.length : at
  }
  const subfolders = (folder, isAgentLevel) => [...folder.folders.entries()]
    .sort(([a, x], [b, y]) => (isAgentLevel ? agentOrder(a) - agentOrder(b) : 0) || x.name.localeCompare(y.name))
    .map(([, f]) => f)
  const tabsBelow = folder => folder.sessions.length
    + [...folder.folders.values()].reduce((n, f) => n + tabsBelow(f), 0)
  const sessionsBelow = folder => [...folder.sessions, ...[...folder.folders.values()].flatMap(sessionsBelow)]

  const rows = []
  const walk = (folder, depth, isAgentLevel) => {
    const pins = pinnedIds(folder.sessions, folder.key, order)
    for (const row of sessionTree(orderByLanding(folder.sessions, folder.key, order), openedSessions)) {
      const badge = mostUrgent([row.session, ...row.hiddenTabs].map(s => badges[s.id]))
      const inOther = idsInOther.has(row.session.id)
      const id = row.session.id
      rows.push({
        kind: 'session', ...row, depth: depth + row.depth, nested: row.depth > 0, inOther, badge,
        folderKey: folder.key, pinned: pins.includes(id), pinFirst: pins[0] === id, pinLast: pins.at(-1) === id,
      })
    }
    for (const sub of subfolders(folder, isAgentLevel)) addFolder(sub, depth, false)
  }
  // The row of a folder and, unless it is folded, what it holds
  const addFolder = (folder, depth, holdsAgentFolders) => {
    const folded = isFolderFolded(folder.key, toggledFolders)
    rows.push({
      kind: 'folder',
      key: folder.key,
      name: folder.name,
      depth,
      folded,
      count: tabsBelow(folder),
      badge: folded ? mostUrgent(sessionsBelow(folder).map(s => badges[s.id])) : null,
    })
    if (!folded) walk(folder, depth + 1, holdsAgentFolders)
  }
  walk(root, 0, showAgents)
  if (tabsBelow(other) > 0) addFolder(other, 0, showAgents)
  return rows
}

export function loadToggledFolders() {
  const saved = lsGet(TOGGLED_FOLDERS_KEY, [])
  return new Set(Array.isArray(saved) ? saved.filter(key => typeof key === 'string') : [])
}

// Every folder the tabs make, folded or hidden under a folded one (= the same keys `folderTree` gives)
function folderKeys(sessions, agents) {
  const agentsById = new Map(agents.map(a => [a.id, a]))
  const byId = new Map(sessions.map(s => [s.id, s]))
  const keys = new Set()
  for (const s of sessions) {
    const at = placement(topParent(s, byId), agentsById)
    if (at.inOther) keys.add(OTHER_FOLDER_KEY)
    for (const key of keysOnTheWay(at)) keys.add(key)
  }
  return keys
}

// Returns the new set with `key` switched, and keeps it. Folders no tab is in any more are dropped, so closed
// tiers do not pile up.
export function toggleFolder(toggled, key, sessions, agents = []) {
  const next = new Set(toggled)
  if (next.has(key)) next.delete(key)
  else next.add(key)
  const keys = folderKeys(sessions, agents)
  const kept = [...next].filter(k => keys.has(k))
  lsSet(TOGGLED_FOLDERS_KEY, kept)
  return new Set(kept)
}

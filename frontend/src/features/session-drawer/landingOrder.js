// The order of the tabs inside one folder of the conversation list: the tabs the operator pinned come first, in the
// order they set, then the rest by when each last landed, newest first. A fork or child tab stays under its parent,
// and the parent counts as landed when the newest of itself and its descendants did. The tabs below one parent keep the
// order they were given, and so do tabs that landed at the same time and were made at the same time. The same code runs
// on every screen (the PWA and the iPhone app), so they show one order.
//
// `order` holds the ordering fields (`landed_at`, `pin`, `pin_folder`) the screen settled on, by tab id. A tab it does
// not list is ordered by its own fields. Called by `folderTree.js`.

/** The ordering fields of the tabs, by id: what the screen holds still while a finger is on the list (`useHeldWhileTouching`). */
export function orderFieldsOf(sessions) {
  const fields = {}
  for (const s of sessions) fields[s.id] = { landed_at: s.landed_at ?? null, pin: s.pin ?? null, pin_folder: s.pin_folder ?? null }
  return fields
}

// When the tab landed (seconds): its own time, else when it was made, so a tab that has not landed sinks below the ones that did
function landedAt(tab, order) {
  const landed = (order[tab.id] ?? tab).landed_at
  return typeof landed === 'number' ? landed : (tab.created_at || 0)
}

// The top of the line of parents `tab` is in, among the listed tabs
function topOf(tab, byId) {
  const seen = new Set()
  let top = tab
  while (top.parent_id && byId.has(top.parent_id) && !seen.has(top.id)) {
    seen.add(top.id)
    top = byId.get(top.parent_id)
  }
  return top
}

// Where a top tab is pinned in this folder (0 = the top of the pins), null when it is not pinned here. A pin made in
// another folder does not count: the tab went somewhere else since.
function pinPlace(tab, folderKey, order) {
  const fields = order[tab.id] ?? tab
  return fields.pin_folder === folderKey && Number.isInteger(fields.pin) ? fields.pin : null
}

/** The ids of the tabs pinned in this folder (top tabs only), in the order the operator set. */
export function pinnedIds(tabs, folderKey, order = {}) {
  const byId = new Map(tabs.map(t => [t.id, t]))
  return tabs
    .filter(t => topOf(t, byId) === t && pinPlace(t, folderKey, order) !== null)
    .sort((a, b) => pinPlace(a, folderKey, order) - pinPlace(b, folderKey, order))
    .map(t => t.id)
}

/** The tabs of the folder `folderKey` in landing order (a new array; `tabs` is left as it is). */
export function orderByLanding(tabs, folderKey, order = {}) {
  const byId = new Map(tabs.map(t => [t.id, t]))
  const tops = new Map(tabs.map(t => [t.id, topOf(t, byId)]))
  const lineLanded = new Map()
  for (const t of tabs) {
    const top = tops.get(t.id).id
    lineLanded.set(top, Math.max(lineLanded.get(top) ?? -Infinity, landedAt(t, order)))
  }
  const lines = tabs.filter(t => tops.get(t.id) === t)
  const pinnedFirst = (a, b) => {
    const pinA = pinPlace(a, folderKey, order)
    const pinB = pinPlace(b, folderKey, order)
    if (pinA !== null || pinB !== null) return pinA === null ? 1 : pinB === null ? -1 : pinA - pinB
    return 0
  }
  lines.sort((a, b) => pinnedFirst(a, b)
    || lineLanded.get(b.id) - lineLanded.get(a.id)
    || (b.created_at || 0) - (a.created_at || 0))
  const rank = new Map(lines.map((t, i) => [t.id, i]))
  const place = new Map(tabs.map((t, i) => [t.id, i]))
  return [...tabs].sort((a, b) => rank.get(tops.get(a.id).id) - rank.get(tops.get(b.id).id) || place.get(a.id) - place.get(b.id))
}

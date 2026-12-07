// Which rows of the list are stale in their title, context, place in "Other" or order, according to one overview snapshot.
//
// Every tab's entry says its title, so the list follows a rename made elsewhere (another device, a child's parent),
// and `list_in_other`, so it follows a tab moved into or out of the folder "Other" on another device. It carries the
// fields the order follows (`landed_at`, `pin`, `pin_folder`), so a folder reorders when a tab lands or is pinned.
// An API tab's row shows its title and how much of the context its conversation holds (`context_tokens`, and
// `context_window` when the program that lists the tab says its size; `kind: "api"`, the program outside the client
// writes the conversation, `backend/api_tabs/`). The rows carry them from GET /sessions; the overview snapshot repeats
// them per API tab, so a list that is already on screen follows them without being fetched again (the same way it
// follows an account change, `sessionAccounts.js`). Only an API tab's snapshot entry has `context_tokens`; a tab the
// snapshot says nothing about keeps its row.

/** The fields the order of the list follows: when the tab last landed, and where the operator pinned it. */
const ORDER_KEYS = ['landed_at', 'pin', 'pin_folder']

/** The figures an API tab's row and its snapshot entry carry. */
const CONTEXT_KEYS = ['context_tokens', 'context_window']

/** @param {Array<{id: string, title?: string, list_in_other?: boolean|null, context_tokens?: number|null,
 *    context_window?: number|null}>} sessions the rows of the list
 *  @param {Record<string, {title?: string, list_in_other?: boolean|null, context_tokens?: number|null,
 *    context_window?: number|null}>} payload one overview snapshot
 *  @returns {Array<[string, object]>} [tab id, the fields to put on its row] for every tab whose row differs */
export function listRowChanges(sessions, payload) {
  const changes = []
  for (const s of sessions) {
    const info = payload?.[s.id]
    if (!info || typeof info !== 'object') continue
    const fields = 'context_tokens' in info ? Object.fromEntries(CONTEXT_KEYS.map(key => [key, info[key] ?? null])) : {}
    if (typeof info.title === 'string' && info.title) fields.title = info.title
    if ('list_in_other' in info) fields.list_in_other = info.list_in_other ?? null
    for (const key of ORDER_KEYS) if (key in info) fields[key] = info[key] ?? null
    if (Object.keys(fields).some(key => (s[key] ?? null) !== fields[key])) changes.push([s.id, fields])
  }
  return changes
}

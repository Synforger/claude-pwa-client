// The tier a row belongs to, worked out from the id the backend keeps in `assignee` (a project's `owner` when it has no assignee):
// `<agent id>:<tier as the client names it>`, e.g. `agent_a:tiers/AP/tiers/Deck` or `agent_a:normal`. The name of a tier on the screen, and
// the order of the tiers (the tree's order, a parent before its children), are decided here and nowhere else. No screen, no request.

import { tierFolders } from '../session-drawer/folderTree.js'

const SEPARATOR = ':'
const NORMAL_TIER = 'normal'
const NAME_SEPARATOR = ' / '
const AGENT_SEPARATOR = ' · '

/** @typedef {{ id: string, agent: string, names: string[] }} Tier `names` are the names of the tier from the outermost, none for an agent's own folder. */

/** The tier an id names, null for a text that is not a tier id (the operator, a person's name, nothing). */
export function parseTierId(text) {
  if (typeof text !== 'string') return null
  const at = text.indexOf(SEPARATOR)
  if (at <= 0 || at === text.length - 1) return null
  const agent = text.slice(0, at)
  return { id: text, agent, names: tierFolders(text.slice(at + 1)) }
}

/** The tier of a row: its assignee's, else its owner's when nobody is assigned. A row assigned to the operator or to a person has none. */
export function tierOfItem(item) {
  return parseTierId(item.assignee || item.owner)
}

/** The id of the tier a tab works in: `agent` of the tab and its `tier` (none is the agent's own folder). Null when the tab is not known. */
export function tabTierId(session) {
  if (!session?.agent_id) return null
  return `${session.agent_id}${SEPARATOR}${session.tier || NORMAL_TIER}`
}

const compareText = (a, b) => (a < b ? -1 : a > b ? 1 : 0)

/** The tree's order: by agent, then by the names from the outermost, a tier before the tiers below it. */
export function compareTiers(a, b) {
  const byAgent = compareText(a.agent, b.agent)
  if (byAgent !== 0) return byAgent
  for (let at = 0; at < Math.min(a.names.length, b.names.length); at += 1) {
    const byName = compareText(a.names[at], b.names[at])
    if (byName !== 0) return byName
  }
  return a.names.length - b.names.length
}

/** Whether `tier` is the tier `root` or stands below it, in the same agent. */
export function isUnder(tier, root) {
  return tier.agent === root.agent && root.names.every((name, at) => tier.names[at] === name)
}

/** Whether a row is assigned a tier that is `scope` or below it. */
export function isInScope(item, scope) {
  const tier = tierOfItem(item)
  return !!tier && isUnder(tier, scope)
}

/** The tiers in the tree's order, those of the open tab's tier and below it first (the order inside each part is the tree's). */
export function orderTiers(tiers, open) {
  const sorted = [...tiers].sort(compareTiers)
  if (!open) return sorted
  return [...sorted.filter((tier) => isUnder(tier, open)), ...sorted.filter((tier) => !isUnder(tier, open))]
}

/** The name of a tier on the screen: `AP / Deck`, the agent's id for its own folder, and the agent in front only when `withAgent` (several agents). */
export function tierLabel(tier, { withAgent }) {
  if (tier.names.length === 0) return tier.agent
  const name = tier.names.join(NAME_SEPARATOR)
  return withAgent ? `${tier.agent}${AGENT_SEPARATOR}${name}` : name
}

/** Whether the rows of the books are assigned to the tiers of more than one agent: only then is an agent's id put in front of a tier's name. */
export function hasSeveralAgents(books) {
  const agents = new Set(books.flatMap((book) => book.items.map((item) => tierOfItem(item)?.agent)).filter(Boolean))
  return agents.size > 1
}

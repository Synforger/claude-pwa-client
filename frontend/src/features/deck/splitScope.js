// The four steps every screen of Deck is split by, and nothing else splits them (A21 of the screens' table): (1) which agent, (2) which machine, (3) inside it the
// company's books or the personal ones (a book that declares a boundary is the company's, a book with none is personal), (4) which tier of the agent chosen (every tier's, with all
// agents): the rows a tier holds and the tiers below it, or only the rows that tier itself holds. Every step has "all". This file is the steps as pure functions over the rows the screens already have: what
// a choice is, which books and rows it lets through, and the choices the bar offers. No screen, no request. The bar is SplitBar.jsx and what was chosen is kept
// on the device in splitState.js; the list, the kanban, the gantt, the calendar's tasks and events, "your turn" and the proposals all read the same choice.

import { ownTierOf, parseTierId } from './tierId.js'
import { tierChoices, tierIdOf } from './rowScope.js'

/** "All" of every step. */
export const ALL = 'all'
/** The first step's choice for the machine this screen is served by (the other machines' choices are their names). */
export const HERE = 'here'
/** The second step's choices. */
export const COMPANY = 'company'
export const PERSONAL = 'personal'
const KINDS = [COMPANY, PERSONAL]

/** The third step's two ways to take a tier: the tier and the tiers below it, or only the tier. A choice is `below:<tier id>` or `only:<tier id>`. */
export const BELOW = 'below'
export const ONLY = 'only'
const TIER_MODES = [BELOW, ONLY]
const MODE_SEPARATOR = ':'

/** @typedef {{ agent: string, machine: string, kind: string, tier: string }} Split what the four steps chose (`ALL` for a step that cuts nothing; `agent` is an agent's id) */
/** @type {Split} */
export const NO_SPLIT = Object.freeze({ agent: ALL, machine: ALL, kind: ALL, tier: ALL })

export const tierChoiceOf = (mode, tierId) => `${mode}${MODE_SEPARATOR}${tierId}`

/** @returns {{ mode: string, id: string } | null} what a tier choice names, null for `ALL` and for a text that is none */
export function parseTierChoice(choice) {
  if (typeof choice !== 'string') return null
  const at = choice.indexOf(MODE_SEPARATOR)
  const mode = at > 0 ? choice.slice(0, at) : ''
  const id = at > 0 ? choice.slice(at + 1) : ''
  return TIER_MODES.includes(mode) && parseTierId(id) ? { mode, id } : null
}

/** What a saved value is taken as: each step only when it has the right shape (a broken or older value starts from "all"). */
export function readSplit(saved) {
  if (!saved || typeof saved !== 'object') return NO_SPLIT
  return {
    agent: typeof saved.agent === 'string' && saved.agent !== '' ? saved.agent : ALL,
    machine: typeof saved.machine === 'string' && saved.machine !== '' ? saved.machine : ALL,
    kind: KINDS.includes(saved.kind) ? saved.kind : ALL,
    tier: parseTierChoice(saved.tier) ? saved.tier : ALL,
  }
}

/** Whether a book is the company's or a personal one: a book of another machine is always personal (only a book with no boundary leaves its machine). */
export const kindOfBook = (book, machine = null) => (machine || book.kind !== COMPANY ? PERSONAL : COMPANY)

/** The machine names the choices of the first step list: every other machine this machine's configuration names, answering or not. */
export const machineNames = (peers) => (peers && Array.isArray(peers.machines) ? peers.machines : [])

/**
 * What the second and the third step have to choose between on this screen: `machine` when another machine is named, `kind` when the books (those kept here and those kept on
 * another machine by name, and the books the other machines gave) are of both kinds. Null while neither picture was read, since nothing can be told yet.
 * @param {{ loaded: boolean, books: import('./boardData.js').Book[], machines: { machine: string, books: import('./boardData.js').Book[] }[], peers: { machines: string[] }, kinds: Record<string, string> }} board
 * @param {{ loaded: boolean, peers: { machines: string[] }, kinds: Record<string, string> }} turn
 * @returns {{ machine: boolean, kind: boolean } | null}
 */
export function splitOffers(board, turn) {
  if (!board.loaded && !turn.loaded) return null
  const kinds = new Set([
    ...Object.values(board.kinds),
    ...Object.values(turn.kinds),
    ...board.books.map((book) => kindOfBook(book)),
    ...board.machines.flatMap((block) => block.books.map((book) => kindOfBook(book, block.machine))),
  ])
  return {
    machine: machineNames(board.peers).length > 0 || machineNames(turn.peers).length > 0,
    kind: KINDS.every((kind) => kinds.has(kind)),
  }
}

/**
 * What was chosen, as every screen reads it: a step the screen has no choice for lets everything through (the choice itself stays kept, and counts again when the choice is back).
 * @param {Split} chosen
 * @param {{ machine: boolean, kind: boolean } | null} offers `splitOffers`; null (nothing read yet) reads what was chosen
 * @returns {Split} `chosen` itself when no step is dropped
 */
export function splitInForce(chosen, offers) {
  if (!offers) return chosen
  const machine = offers.machine ? chosen.machine : ALL
  const kind = offers.kind ? chosen.kind : ALL
  return machine === chosen.machine && kind === chosen.kind ? chosen : { ...chosen, machine, kind }
}

/** The choice of the first step as it is read now: a machine the configuration no longer names lets every machine through, as a tier no row stands in does. */
export const machineChoice = (split, names) => (split.machine === ALL || split.machine === HERE || names.includes(split.machine) ? split.machine : ALL)

/**
 * The books the first two steps let through, this machine's and the other machines' apart.
 * @param {import('./boardData.js').Book[]} books this machine's books
 * @param {{ machine: string, books: import('./boardData.js').Book[] }[]} machines the other machines' blocks
 * @param {Split} split
 * @param {string[]} [names] the machines the configuration names (the names a choice may be)
 * @returns {{ books: import('./boardData.js').Book[], machines: { machine: string, books: import('./boardData.js').Book[] }[] }}
 */
export function splitBooks(books, machines, split, names = machines.map((block) => block.machine)) {
  const machine = machineChoice(split, names)
  const withKind = (list, from) => (split.kind === ALL ? list : list.filter((book) => kindOfBook(book, from) === split.kind))
  return {
    books: machine === ALL || machine === HERE ? withKind(books, null) : [],
    machines: (machine === HERE ? [] : machines.filter((block) => machine === ALL || block.machine === machine))
      .map((block) => ({ ...block, books: withKind(block.books, block.machine) })),
  }
}

/** The books of both parts of `splitBooks` as one list, for what only needs the rows (the tiers to pick from). */
export const flatBooks = ({ books, machines }) => [...books, ...machines.flatMap((block) => block.books)]

/** The name a book of another machine stands under in a list that holds the books of several machines (`home/personal`): two machines keep a book of the same name. */
export const machineBookName = (machine, name) => `${machine}/${name}`

/**
 * This machine's books and the other machines' in one list, for the screens that draw all rows by one rule (the kanban, the gantt, the calendar's tasks). A row of
 * another machine keeps its `machine` and `open_url`, and stands in the book `<machine>/<book>` (so no two rows of two machines share a key); the screens open
 * such a row there and never write it here.
 * @param {import('./boardData.js').Book[]} books
 * @param {{ machine: string, books: import('./boardData.js').Book[] }[]} machines
 * @returns {import('./boardData.js').Book[]}
 */
export function shownBooks(books, machines) {
  const theirs = machines.flatMap(({ machine, books: given }) => given.map((book) => {
    const name = machineBookName(machine, book.name)
    return { ...book, name, machine, items: book.items.map((item) => ({ ...item, book: name })) }
  }))
  return theirs.length === 0 ? books : [...books, ...theirs]
}

/**
 * The tier a choice cuts the rows to. A choice that names a tier no row stands in any more lets every row through.
 * @param {string} choice `ALL` or `below:<tier id>` / `only:<tier id>`
 * @param {import('./boardData.js').Book[]} books the books the choices were found in
 * @returns {(import('./tierId.js').Tier & { only: boolean }) | null} null for no cut
 */
export function resolveTier(choice, books) {
  const named = parseTierChoice(choice)
  if (!named) return null
  const tier = tierChoices(books).find((candidate) => candidate.id === named.id)
  return tier ? { ...tier, only: named.mode === ONLY } : null
}

/** The agents the rows stand under, in the order of their ids: the first step's choices (every agent that has a row in this machine's books or the other machines'). */
export function agentChoices(books, machines = []) {
  const agents = new Set()
  for (const list of [books, ...machines.map((block) => block.books)]) {
    for (const book of list) for (const item of book.items) { const tier = ownTierOf(item); if (tier) agents.add(tier.agent) }
  }
  return [...agents].sort()
}

/** The first step's choice as it is read now: an agent no row stands under any more lets every row through, as a machine the configuration no longer names does. */
export const agentChoice = (split, agents) => (split.agent !== ALL && agents.includes(split.agent) ? split.agent : ALL)

/**
 * What the first and the last step cut the rows to together: a tier of the agent chosen (or of any agent when none is chosen), else the agent itself (all its tiers), else nothing.
 * A tier choice of another agent than the one chosen is not read (the bar offers only the chosen agent's tiers).
 * @param {Split} split
 * @param {import('./boardData.js').Book[]} left the books the machine and books steps let through
 * @param {string[]} [agents] every agent that has a row (`agentChoices`), to tell an agent that is gone from one that has no row in `left`; none given: the choice stands
 * @returns {(import('./tierId.js').Tier & { only: boolean }) | null} null for no cut
 */
export function resolveScope(split, left, agents = null) {
  const agent = agents ? agentChoice(split, agents) : split.agent
  const tier = resolveTier(split.tier, left)
  if (tier && (agent === ALL || tier.agent === agent)) return tier
  return agent === ALL ? null : { id: tierIdOf(agent, []), agent, names: [], only: false }
}

/** Whether a row stays for the first two steps: its machine (`null` for this machine's row) and its book's kind. */
export function rowStays(split, { machine = null, kind }, names = []) {
  const chosen = machineChoice(split, names)
  if (chosen === HERE && machine) return false
  if (chosen !== ALL && chosen !== HERE && machine !== chosen) return false
  return split.kind === ALL || (machine ? PERSONAL : kind) === split.kind
}

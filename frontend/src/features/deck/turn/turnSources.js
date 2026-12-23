// What waits for the operator, as the rows the table of "your turn" is made from (turnRows.js `turnRowOf`): one source for each question, do, row answered and look, one for each proposal and one for each card of changes.
// A proposal and a card are not one row of a book, so what the columns say of them is worked out here: where they belong is every place their entries land in, each once; who holds them is the tier that put them forward
// or wrote them; and the order of the ones the chosen order leaves level is the proposal that has waited longest first (one with an entry that cannot be passed last) and the newest first for the rest. No screen, no request.

import { blockedCount, bundleKey } from '../proposalData.js'
import { actionOf, headingOf, routeOf } from '../proposalTree.js'
import { cardKey } from '../changesTree.js'
import { parseTierId } from '../tierId.js'
import { kindOf } from '../table/rowRelations.js'
import { entryKey, newsKey } from '../yourTurnData.js'
import { ANSWERED_ROW, CHANGED_ROW, NEWS_ROW, PROPOSAL_ROW } from './turnRows.js'

/** The states a proposal and a card of changes show in the column of the state. */
export const DECIDING_STATE = 'deciding'
export const CHANGED_STATE = 'changed'

const PLACE_KINDS = ['theme', 'milestone', 'project', 'task']

const timeOf = (at) => Date.parse(at ?? '') || 0
const newestFirst = (at) => [-timeOf(at)]

/** The sources of the rows of one kind out of the entries the backend sent (a key for each, so that a row keeps its place across a read). */
export const entrySources = (kind, entries) => entries.map((entry) => ({
  kind, key: `${kind}:${entryKey(entry)}`, entry, tie: kind === ANSWERED_ROW ? newestFirst(entry.item.updated_at) : undefined,
}))

/** The sources of the news that a row the operator asked for is done. */
export const newsSources = (news) => news.map((line) => ({
  kind: NEWS_ROW, key: `${NEWS_ROW}:${newsKey(line)}`, entry: { item: line.item, path: line.path || [] }, payload: line, tie: newestFirst(line.at),
}))

/** The places of several entries put together: each place once, in the order the entries first name them. */
function placesUnion(found, keyOf) {
  return Object.fromEntries(PLACE_KINDS.map((kind) => [kind, [...new Map(found.flatMap((places) => places[kind]).map((place) => [keyOf(place), place])).values()]]))
}

/** The rows of the book a bundle is of: this machine's, or the other machine's for a bundle of that machine (empty before they are read). */
function bookRowsOf(bundle, books, machines) {
  const where = bundle.machine ? machines.find((block) => block.machine === bundle.machine)?.books ?? [] : books
  return where.find((book) => book.name === bundle.book)?.items ?? []
}

/**
 * Where one entry of a proposal lands: the places of its row, or, for a row that moves, the places of the row it moves to and that row itself
 * (the way to it is `routeOf`'s, which stands in for the book while it has not been read).
 */
function landingOf(bundle, entry, bookRows, resolver) {
  const where = { book: bundle.book, machine: bundle.machine || null }
  if (actionOf(entry) !== 'move') return resolver.placesOf({ item: { ...entry.item, ...where }, path: entry.path })
  const to = entry.changes.parent_id.to
  if (!to) return { theme: [], milestone: [], project: [], task: [] }
  const way = routeOf([entry], bookRows).flatMap(({ goal, projects }) => [goal, ...projects]).filter((step) => step && step.id !== to.id)
  const row = { ...to, ...where }
  const above = resolver.placesOf({ item: row, path: way })
  const own = kindOf(to)
  return own in above ? { ...above, [own]: [...above[own], row] } : above
}

/**
 * The sources of the proposals.
 * @param {object[]} bundles
 * @param {{ t: Function, resolver: { placesOf: Function, keyOf: Function }, books: object[], machines: object[] }} given `books` and `machines` are the rows read, this machine's and the others'
 */
export const proposalSources = (bundles, { t, resolver, books, machines }) => bundles.map((bundle) => ({
  kind: PROPOSAL_ROW,
  key: `${PROPOSAL_ROW}:${bundleKey(bundle)}`,
  payload: bundle,
  entry: {
    item: {
      machine: bundle.machine || null, book: bundle.book, id: bundleKey(bundle), title: headingOf(bundle, t), state: DECIDING_STATE, counterpart_tab: bundle.tab,
      created_at: bundle.created_at || null, updated_at: bundle.created_at || null,
    },
    path: [],
  },
  places: placesUnion(bundle.entries.map((entry) => landingOf(bundle, entry, bookRowsOf(bundle, books, machines), resolver)), resolver.keyOf),
  tier: parseTierId(bundle.tier),
  tie: [blockedCount(bundle) > 0 ? 1 : 0, timeOf(bundle.created_at)],
}))

/**
 * The sources of the cards of changes (`cardsOf`): the holder is the tier of the tab that wrote, which the row finds by the tab.
 * @param {object[]} cards
 * @param {{ t: Function, resolver: { placesOf: Function, keyOf: Function } }} given
 */
export const changedSources = (cards, { t, resolver }) => cards.map((card) => ({
  kind: CHANGED_ROW,
  key: `${CHANGED_ROW}:${cardKey(card)}`,
  payload: card,
  entry: {
    item: {
      machine: null, book: card.entries[0]?.book, id: cardKey(card), title: t('deck.changed_label', { day: card.day, count: card.entries.length }), state: CHANGED_STATE,
      counterpart_tab: card.tab, created_at: card.at, updated_at: card.at,
    },
    path: [],
  },
  places: placesUnion(card.entries.map((entry) => resolver.placesOf({ item: { ...entry.item, book: entry.book, machine: null }, path: [] })), resolver.keyOf),
  tie: newestFirst(card.at),
}))

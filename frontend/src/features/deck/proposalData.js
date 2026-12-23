// The steps that change the proposals of the picture of "your turn" when the operator decides: a whole bundle goes, or one entry of it. A
// bundle that has no entry left goes with it. No screen and no network here. A bundle with no id (`null`) holds the provisional rows that are
// in no proposal; an entry of it has no id either, and is told by its row.

/** @typedef {import('./yourTurnData.js').Bundle} Bundle */
/** @typedef {Bundle['entries'][number]} BundleEntry */

/** The key of a bundle in the picture: its book and id (`loose` for the one of no id), with the machine in front for a bundle of another machine. */
export const bundleKey = (bundle) => `${bundle.machine ? `${bundle.machine}/` : ''}${bundle.book}:${bundle.id ?? 'loose'}`

/** The key of an entry inside its bundle: its id, else (a row of no proposal) the id of its row. */
export const proposalEntryKey = (entry) => (entry.id === null || entry.id === undefined ? `row-${entry.item.id}` : `entry-${entry.id}`)

/** How many entries of a bundle the rules would refuse now (`problems`, said by the backend before anything is pressed). */
export const blockedCount = (bundle) => bundle.entries.filter((entry) => entry.problems?.length).length

/** Whether no entry of a bundle can be passed now. */
export const nothingPasses = (bundle) => bundle.entries.length > 0 && blockedCount(bundle) === bundle.entries.length

/** How many entries the operator has to decide in the bundles. */
export const entriesIn = (bundles) => bundles.reduce((total, bundle) => total + bundle.entries.length, 0)

/** The operator decided the whole bundle `key`: it is gone from the picture. */
export function takeBundle(turn, key) {
  const proposals = turn.proposals.filter((bundle) => bundleKey(bundle) !== key)
  return proposals.length === turn.proposals.length ? turn : { ...turn, proposals }
}

/** The operator decided one entry of the bundle `key`: it is gone from its bundle, and the bundle with it when it was the last. */
export function takeEntry(turn, key, entryKey) {
  const proposals = turn.proposals
    .map((bundle) => (bundleKey(bundle) === key ? { ...bundle, entries: bundle.entries.filter((entry) => proposalEntryKey(entry) !== entryKey) } : bundle))
    .filter((bundle) => bundle.entries.length > 0)
  return { ...turn, proposals }
}

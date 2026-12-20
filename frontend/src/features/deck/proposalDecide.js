// What the buttons of a proposal's head do, for a proposal of this machine and for one of the other machine (`bundle.machine`): this machine writes its own at its own doors;
// the other machine's is carried there (`postDecideOnPeer`), so that the machine that holds the proposal and its tab writes it and tells the tab. No screen.

import { postConfirm, postConfirmEntry, postDecideOnPeer, postDecideProposal, postWithdrawProposal } from './deckApi.js'

/** Decide the bundle: one door for a proposal, and for the provisional rows of no proposal one confirm for each row. → the answer, null for rows of no proposal. */
export async function decideBundle(bundle, note) {
  const { machine, book } = bundle
  if (bundle.id !== null) return machine ? postDecideOnPeer({ machine, kind: 'decide', book, proposal: bundle.id, note }) : postDecideProposal({ book, proposal: bundle.id, note })
  for (const entry of bundle.entries) await (machine ? postDecideOnPeer({ machine, kind: 'confirm', book, item: entry.item.id }) : postConfirm({ book, id: entry.item.id }))
  return null
}

/** Take the proposal back, with the sentence. */
export function withdrawBundle(bundle, note) {
  const { machine, book } = bundle
  return machine ? postDecideOnPeer({ machine, kind: 'withdraw', book, proposal: bundle.id, note }) : postWithdrawProposal({ book, proposal: bundle.id, note })
}

/** Decide one entry of the proposal, with the sentence when there is one. */
export function confirmBundleEntry(bundle, entry, note) {
  const { machine, book } = bundle
  return machine ? postDecideOnPeer({ machine, kind: 'entry', book, proposal: bundle.id, entry: entry.id, note }) : postConfirmEntry({ book, proposal: bundle.id, entry: entry.id, note })
}

/**
 * The entries of a bundle the rules would not refuse now (`problems` of the entry is empty), which "Pass" decides when others are refused: each alone, the sentence with the last. The ones
 * that would be refused stay for the tab that put them forward to mend. `decided(entry)` is called after each one is written. A bundle of the other machine is carried there the same way.
 */
export async function decidePassing(bundle, note, decided) {
  const passing = bundle.entries.filter((entry) => !entry.problems?.length)
  for (const [index, entry] of passing.entries()) {
    const sentence = index === passing.length - 1 ? note : undefined
    if (entry.id === null) await (bundle.machine ? postDecideOnPeer({ machine: bundle.machine, kind: 'confirm', book: bundle.book, item: entry.item.id }) : postConfirm({ book: bundle.book, id: entry.item.id }))
    else await confirmBundleEntry(bundle, entry, sentence)
    decided(entry)
  }
}

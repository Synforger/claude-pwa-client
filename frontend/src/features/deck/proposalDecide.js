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

/** Decide one entry of the proposal. */
export function confirmBundleEntry(bundle, entry) {
  const { machine, book } = bundle
  return machine ? postDecideOnPeer({ machine, kind: 'entry', book, proposal: bundle.id, entry: entry.id }) : postConfirmEntry({ book, proposal: bundle.id, entry: entry.id })
}

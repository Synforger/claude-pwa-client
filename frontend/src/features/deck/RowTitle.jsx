// The title of a row of the list: pressed, it goes where the row is read (`OpenSheet.jsx`). In a proposal's drawer it is also what presses the row: it opens and shuts the drawer of the row (the one
// "your turn" has), and a row the proposal puts forward, moves or cancels has its sign before it: + for a row put forward, → for a row that
// moves, ✕ for a cancel.

import { useListBook } from './ListContext.js'
import { actionOf } from './proposalTree.js'
import OpenSheet from './OpenSheet.jsx'

const SIGNS = { add: ['+', 'deck.proposal_adds'], move: ['→', 'deck.proposal_moves'], cancel: ['✕', 'deck.proposal_cancels'] }

export default function RowTitle({ item }) {
  const { t, proposal } = useListBook()
  const entry = proposal?.entryOf.get(item.id)
  const action = entry ? actionOf(entry) : null
  const title = <span className={`deck-list-title${action === 'cancel' ? ' deck-proposal-struck' : ''}`} data-testid="deck-list-title">{item.title}</span>
  if (!proposal) return <OpenSheet item={item}>{title}</OpenSheet>
  const [sign, words] = SIGNS[action] || []
  return (
    <>
      {sign && <span className={`deck-proposal-sign deck-proposal-sign-${action}`} role="img" aria-label={t(words)} title={t(words)} data-testid="deck-proposal-sign" data-action={action}>{sign}</span>}
      <button type="button" className="deck-proposal-rowbutton" aria-expanded={proposal.shown.has(item.id)} onClick={() => proposal.toggleRow(item.id)} data-testid="deck-proposal-row">
        {title}
      </button>
    </>
  )
}

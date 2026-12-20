// The "proposals" view of your turn: two columns of what the tabs hand to the operator. "Proposals" are what waits for a decision (nothing is written
// until the operator decides); "Changed" are the changes a tab already wrote that the operator only looks at, and puts back when one is wrong.

import { cardKey, cardsOf } from './changesTree.js'
import ChangedCard from './ChangedCard.jsx'
import { bundleKey } from './proposalData.js'
import ProposalCard from './ProposalCard.jsx'
import { hasSeveralAgents } from './tierId.js'
import { useBoard } from './useBoard.js'

const NO_ROWS = Object.freeze([])

/** The rows of the book a bundle is of: this machine's, or the other machine's for a bundle of that machine (read, not kept). */
function bookRowsOf(bundle, books, machines) {
  const where = bundle.machine ? machines.find((block) => block.machine === bundle.machine)?.books ?? NO_ROWS : books
  return where.find((book) => book.name === bundle.book)?.items ?? NO_ROWS
}

function Column({ name, title, count, children }) {
  return (
    <section className="deck-group" data-testid={`deck-inbox-${name}`}>
      <div className="deck-group-title">{title} ({count})</div>
      {children}
    </section>
  )
}

/** @param {{ bundles: object[], changes: object[], tabOf: (id: string | null) => object | null, loaded: boolean, t: Function }} props `changes` are the lines of the record the backend gave */
export default function Inbox({ bundles, changes, tabOf, loaded, t }) {
  const cards = cardsOf(changes)
  // the rows of the books: a bundle's tree is drawn from them, and a tier's name has its agent in front only when several agents hold rows
  const { books, machines } = useBoard()
  const withAgent = hasSeveralAgents(books)
  return (
    <div className="deck-inbox" data-testid="deck-inbox">
      <Column name="proposals" title={t('deck.inbox_proposals')} count={bundles.length}>
        {loaded && bundles.length === 0 && <p className="dim" data-testid="deck-proposals-empty">{t('deck.proposal_empty')}</p>}
        <div className="deck-group-rows">
          {bundles.map((bundle) => <ProposalCard key={bundleKey(bundle)} bundle={bundle} tab={tabOf(bundle.tab)} withAgent={withAgent} bookRows={bookRowsOf(bundle, books, machines)} t={t} />)}
        </div>
      </Column>
      <Column name="changed" title={t('deck.inbox_changed')} count={cards.length}>
        {loaded && cards.length === 0 && <p className="dim" data-testid="deck-changed-empty">{t('deck.changed_empty')}</p>}
        <div className="deck-group-rows">
          {cards.map((card) => <ChangedCard key={cardKey(card)} card={card} tab={tabOf(card.tab)} t={t} />)}
        </div>
      </Column>
    </div>
  )
}

// The "proposals" group of your turn: what the tabs put forward and wait for a decision on (nothing is written until the operator decides). What a tab already wrote, and the
// rows done that the operator asked for, are in the "look" group (`WatchView.jsx`), never here.

import { inListOrder, useListOrder } from './listOrderState.js'
import MachineHeading, { groupByMachine } from './MachineHeading.jsx'
import OrderToggle from './OrderToggle.jsx'
import { bundleKey } from './proposalData.js'
import ProposalCard from './ProposalCard.jsx'
import SortHeading from './SortHeading.jsx'
import { bundleRecord, groupRecords, sortRecords } from './sortData.js'
import { flatBooks } from './splitScope.js'
import { hasSeveralAgents, parseTierId } from './tierId.js'
import { useBoard } from './useBoard.js'

const NO_ROWS = Object.freeze([])

/** The rows of the book a bundle is of: this machine's, or the other machine's for a bundle of that machine (read, not kept). */
function bookRowsOf(bundle, books, machines) {
  const where = bundle.machine ? machines.find((block) => block.machine === bundle.machine)?.books ?? NO_ROWS : books
  return where.find((book) => book.name === bundle.book)?.items ?? NO_ROWS
}

function Column({ name, title, count, toggle, children }) {
  return (
    <section className="deck-group" data-testid={`deck-inbox-${name}`}>
      <div className="deck-group-title deck-group-title-switch">{title} ({count}){toggle}</div>
      {children}
    </section>
  )
}

/** @param {{ bundles: object[], sort: { order: string, group: string }, today: string, tabOf: (id: string | null) => object | null, loaded: boolean, headings?: { show: boolean, order: (string | null)[] }, t: Function }} props `headings` says whether the proposals stand under the name of their machine */
export default function Inbox({ bundles, sort, today, tabOf, loaded, headings = { show: false, order: [] }, t }) {
  // the rows of the books: a bundle's tree is drawn from them, and a tier's name has its agent in front only when several agents hold rows
  const { books, machines } = useBoard()
  const withAgent = hasSeveralAgents(flatBooks({ books, machines }))
  // the bundles in the order chosen (who has waited longest, the newest, the most entries ...), under the headings chosen
  const order = useListOrder('proposals')
  const ordered = inListOrder(sortRecords(bundles.map((bundle) => bundleRecord(bundle, parseTierId(bundle.tier))), sort.order, today), order, 'oldest')
  const recordOf = new Map(ordered.map((record) => [record.ref, record]))
  const drawn = (list) => groupRecords(list.map((bundle) => recordOf.get(bundle)), sort.group).flatMap((group) => [
    <SortHeading key={group.id} group={group} t={t} withAgent={withAgent} />,
    ...group.records.map(({ ref: bundle }) => <ProposalCard key={bundleKey(bundle)} bundle={bundle} tab={tabOf(bundle.tab)} withAgent={withAgent} bookRows={bookRowsOf(bundle, books, machines)} t={t} />),
  ])
  return (
    <div className="deck-inbox" data-testid="deck-inbox">
      <Column name="proposals" title={t('deck.inbox_proposals')} count={bundles.length} toggle={<OrderToggle list="proposals" t={t} />}>
        {loaded && bundles.length === 0 && <p className="dim" data-testid="deck-proposals-empty">{t('deck.proposal_empty')}</p>}
        <div className="deck-group-rows">
          {(headings.show ? groupByMachine(ordered.map((record) => record.ref), (bundle) => bundle.machine, headings.order) : [{ machine: null, items: ordered.map((record) => record.ref) }]).map(({ machine, items }) => [
            headings.show && <MachineHeading key={`heading-${machine ?? ''}`} machine={machine} t={t} />,
            ...drawn(items),
          ])}
        </div>
      </Column>
    </div>
  )
}

// The tree of one open proposal, drawn with the parts of the list: the rows the bundle puts forward, moves or cancels each under the way from the
// goal (a goal's band, a project's card, a task's row, a subtask's row, with the same lines of their levels' colours and the same columns at the
// right, and the done condition as one more), and faint beside them the rows that are in that place now. The rows are the book's own, which the
// screen has already read; a row of the proposal that is not among them is drawn from what the proposal carries. Used by ProposalCard.jsx.

import { useCallback, useMemo, useState } from 'react'
import { bookFacts } from './listStats.js'
import { isOpen } from './boardData.js'
import { ListContext } from './ListContext.js'
import ListNode from './ListNode.jsx'
import { listTree } from './listTree.js'
import { marked, proposalRows } from './proposalTree.js'
import { useBoard } from './useBoard.js'
import { flatBooks } from './splitScope.js'
import { hasSeveralAgents } from './tierId.js'

const NONE = Object.freeze({})
const NO_ROWS = Object.freeze([])

/** @param {{ bundle: object, t: Function }} props */
export default function ProposalTree({ bundle, t }) {
  const { books, machines, today } = useBoard()
  // the book of a proposal of another machine is that machine's (read here, never written)
  const book = (bundle.machine ? machines.find((block) => block.machine === bundle.machine)?.books ?? NO_ROWS : books).find((candidate) => candidate.name === bundle.book)
  const rows = useMemo(() => proposalRows(bundle, book?.items ?? NO_ROWS), [bundle, book])
  // the folds the operator pressed (a row is open by what it holds, unless pressed), and the rows whose own drawer is open
  const [pressed, setPressed] = useState(() => new Map())
  const [shown, setShown] = useState(() => new Set())
  const folds = useMemo(() => new Map([...[...rows.openKeys].map((key) => [key, true]), ...pressed]), [rows.openKeys, pressed])
  const nodes = useMemo(
    () => marked(listTree(rows.items, { scope: null, showClosed: true, showProvisional: true, pressed: folds }), rows.faint),
    [rows, folds],
  )
  const facts = useMemo(() => bookFacts(book ?? { items: rows.items, links: [] }), [book, rows.items])
  const toggle = useCallback((item) => setPressed((was) => new Map(was).set(`${item.book}:${item.id}`, !isOpen(item, folds))), [folds])
  const toggleRow = useCallback((id) => setShown((was) => {
    const next = new Set(was)
    if (!next.delete(id)) next.add(id)
    return next
  }), [])
  const withAgent = useMemo(() => hasSeveralAgents(flatBooks({ books, machines })), [books, machines])
  const shared = useMemo(
    () => ({
      t, today, withAgent, facts, advice: book?.health_advice ?? NONE, obstacles: NONE, workingChildren: NONE,
      handlers: NONE, canDrag: false, readOnly: !!bundle.machine, drag: null, dropAt: null, toggle, ask: undefined,
      proposal: { bundle, entryOf: rows.entryOf, shown, toggleRow },
    }),
    [t, today, withAgent, facts, book, toggle, bundle, rows.entryOf, shown, toggleRow],
  )

  return (
    <div className="deck-proposal-tree deck-list" data-testid="deck-proposal-tree">
      <ListContext.Provider value={shared}>
        {nodes.map((node) => <ListNode key={node.item.id} node={node} />)}
      </ListContext.Provider>
      {rows.hidden > 0 && <p className="deck-proposal-more" data-testid="deck-proposal-more">{t('deck.proposal_more_rows', { count: rows.hidden })}</p>}
    </div>
  )
}

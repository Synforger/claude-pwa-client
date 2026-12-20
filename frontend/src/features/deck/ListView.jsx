// The list view: every book's rows as one tree, goals down to subtasks. A goal is a band, a project a card
// with its tasks inside, a task a row with its subtasks folded under it; the tier that holds a row is a tag at its right. The bar of the task seat
// (TaskBar.jsx) narrows the rows, picks the order and says whether done rows show. A row is dragged among its brothers to put it in a new place,
// in the hand's order only.

import { useCallback, useMemo, useState } from 'react'
import { useT } from '../../i18n/t.js'
import BookSection from './BookSection.jsx'
import FlatList from './FlatList.jsx'
import { bookKeyOf, flatRows } from './flatRows.js'
import MachineHeading, { useMachineHeadings } from './MachineHeading.jsx'
import { flatBooks, machineNames } from './splitScope.js'
import PeerDownNote from './PeerDownNote.jsx'
import { useFolds } from './foldState.js'
import { bookFacts } from './listStats.js'
import { listTree } from './listTree.js'
import { milestoneLines, milestoneRows } from './milestoneData.js'
import { FLAT, groupRecords, sortRecords } from './sortData.js'
import { useSort } from './sortState.js'
import { hasSeveralAgents } from './tierId.js'
import { LIST } from './sortData.js'
import { useTaskRows } from './useTaskRows.js'
import { useBoard } from './useBoard.js'
import './Board.css'

export default function ListView() {
  const t = useT()
  const { loaded, today, books: allBooks, machines, peers, readFailure, reload } = useBoard()
  const { books, machines: theirMachines, scope, showClosed, showProvisional, openLevels, canDrag } = useTaskRows(allBooks, machines, peers, today)
  const withAgent = useMemo(() => hasSeveralAgents(flatBooks({ books: allBooks, machines })), [allBooks, machines])
  const headings = useMachineHeadings(machineNames(peers))
  const { pressed, toggle } = useFolds()
  const [problem, setProblem] = useState(null)

  const clearProblem = useCallback(() => setProblem(null), [])
  const sections = useMemo(
    () => books.map((book) => ({ book, facts: bookFacts(book), nodes: listTree(book.items, { scope, showClosed, showProvisional, pressed, openLevels }), milestones: milestoneRows(book, { scope, showClosed, showProvisional }) })),
    [books, scope, showClosed, showProvisional, pressed, openLevels],
  )
  // The other machines' books under the books of this one, cut and folded the same way and read only.
  const peerSections = useMemo(
    () => theirMachines.flatMap(({ books: theirs }) => theirs.map((book) => ({
      book, facts: bookFacts(book), nodes: listTree(book.items, { scope, showClosed, showProvisional, pressed, openLevels }), milestones: milestoneRows(book, { scope, showClosed, showProvisional }),
    }))),
    [theirMachines, scope, showClosed, showProvisional, pressed, openLevels],
  )
  // the flat form: every task and request of the books in one column, in the order chosen over the whole, under the headings chosen
  const sort = useSort(LIST)
  const flat = sort.shape === FLAT
  const lines = useMemo(() => (flat ? flatRows([...sections, ...peerSections]) : []), [flat, sections, peerSections])
  const groups = useMemo(() => (flat && today ? groupRecords(sortRecords(lines.map((line) => line.record), sort.order, today), sort.group, today) : []), [flat, lines, sort.order, sort.group, today])
  const contexts = useMemo(() => {
    const found = new Map()
    for (const { book, facts } of [...sections, ...peerSections]) {
      found.set(bookKeyOf(book), {
        t, today, withAgent, facts, advice: book.health_advice, obstacles: book.obstacles || {}, workingChildren: book.working_children || {}, handlers: {}, canDrag: false,
        readOnly: !!book.machine, drag: null, dropAt: null, toggle, ask: undefined, milestonesOf: milestoneLines(book).milestonesOf,
      })
    }
    return found
  }, [sections, peerSections, t, today, withAgent, toggle])
  const hasRows = allBooks.some((book) => book.items.length > 0) || machines.some(({ books: theirs }) => theirs.some((book) => book.items.length > 0))
  const hasShown = flat ? lines.length > 0 : sections.some(({ nodes, milestones }) => nodes.length > 0 || milestones.length > 0) || peerSections.some(({ nodes, milestones }) => nodes.length > 0 || milestones.length > 0)

  return (
    <div className="deck-pane deck-pane-board deck-list" data-testid="deck-list">
      {readFailure && (
        <div className="deck-read-failure" role="alert" data-testid="deck-read-failure">
          <span>{t('deck.read_failed')}</span>
          <button type="button" className="deck-choice" onClick={reload} data-testid="deck-retry">{t('deck.retry')}</button>
        </div>
      )}
      {problem && (
        <div className="deck-read-failure" role="alert" data-testid="deck-reorder-failed">
          <span>{t('deck.reorder_failed', { code: problem })}</span>
          <button type="button" className="deck-choice" onClick={clearProblem}>{t('common.close')}</button>
        </div>
      )}
      {!loaded && !readFailure && <span className="dim" data-testid="deck-loading">{t('deck.loading')}</span>}
      {loaded && !hasRows && <p className="dim" data-testid="deck-list-empty">{t('deck.list_empty')}</p>}
      {hasRows && !hasShown && <p className="dim" data-testid="deck-list-none-shown">{t('deck.list_none_shown')}</p>}
      <PeerDownNote down={peers.down} t={t} />
      {flat && lines.length > 0 && <FlatList groups={groups} contexts={contexts} withAgent={withAgent} t={t} />}
      {!flat && headings.show && sections.length > 0 && <MachineHeading machine={null} t={t} />}
      {!flat && sections.map(({ book, facts, nodes, milestones }) => (
        <BookSection
          key={book.name}
          book={book}
          facts={facts}
          nodes={nodes}
          milestones={milestones}
          today={today}
          withAgent={withAgent}
          canDrag={canDrag}
          toggle={toggle}
          onProblem={setProblem}
          onRefused={reload}
          t={t}
        />
      ))}
      {!flat && peerSections.map(({ book, facts, nodes, milestones }, at) => [
        headings.show && book.machine !== peerSections[at - 1]?.book.machine && <MachineHeading key={`heading-${book.machine}`} machine={book.machine} t={t} />,
        <BookSection
          key={`${book.machine}:${book.name}`}
          book={book}
          facts={facts}
          nodes={nodes}
          milestones={milestones}
          today={today}
          withAgent={withAgent}
          canDrag={false}
          toggle={toggle}
          onProblem={setProblem}
          onRefused={reload}
          readOnly
          t={t}
        />,
      ])}
    </div>
  )
}

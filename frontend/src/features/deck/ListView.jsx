// The tree view: every book's rows as one tree, goals down to subtasks (or the rows under one row, for the page of that row). A goal is a band, a project a card
// with its tasks inside, a task a row with its subtasks folded under it; the tier that holds a row is a tag at its right. The bar of the task seat
// (TaskBar.jsx) and its face narrow the rows, pick the order and say whether done rows show. A row is dragged among its brothers to put it in a new place,
// in the hand's order only. It has a zoom of its own (`ZoomPane.jsx`): the buttons at the right over the rows, the rows drawn larger and smaller (Board.css leaves the small facts out where the words are too small).

import { useCallback, useMemo, useState } from 'react'
import { useT } from '../../i18n/t.js'
import BookSection from './BookSection.jsx'
import MachineHeading, { useMachineHeadings } from './MachineHeading.jsx'
import { flatBooks, machineNames } from './splitScope.js'
import PeerDownNote from './PeerDownNote.jsx'
import { useFolds } from './foldState.js'
import { bookFacts } from './listStats.js'
import { listTree } from './listTree.js'
import { milestoneRows } from './milestoneData.js'
import { EVERY_BOOK } from './table/viewShape.js'
import { hasSeveralAgents } from './tierId.js'
import { useTaskRows } from './useTaskRows.js'
import { useBoard } from './useBoard.js'
import ZoomBody from './ZoomBody.jsx'
import ZoomControl from './ZoomControl.jsx'
import ZoomPane from './ZoomPane.jsx'
import './Board.css'

/** @param {{ scope?: { book: string | null, rootId: number | null } }} props `scope` is the page the tree stands in: one book (null for every book) and the row it draws the rows under (null for the goals) */
export default function ListView({ scope: page = EVERY_BOOK }) {
  const t = useT()
  return (
    <ZoomPane screen="tree" data-testid="deck-list-zoom">
      <div className="deck-zoom-bar"><ZoomControl t={t} /></div>
      <TreePane page={page} />
    </ZoomPane>
  )
}

/** The rows of the tree, drawn at the zoom of the frame round them. */
function TreePane({ page }) {
  const t = useT()
  const { loaded, today, books: allBooks, machines, peers, readFailure, reload } = useBoard()
  const { books: ownBooks, machines: theirMachines, scope, showDone, closedMode, showCancelled, showProvisional, openLevels, canDrag } = useTaskRows(allBooks, machines, peers, today)
  const withAgent = useMemo(() => hasSeveralAgents(flatBooks({ books: allBooks, machines })), [allBooks, machines])
  const headings = useMachineHeadings(machineNames(peers))
  const { pressed, toggle } = useFolds()
  const [problem, setProblem] = useState(null)

  const clearProblem = useCallback(() => setProblem(null), [])
  const books = useMemo(() => (page.book === null ? ownBooks : ownBooks.filter((book) => book.name === page.book)), [ownBooks, page.book])
  const section = useCallback((book) => ({
    book,
    facts: bookFacts(book),
    nodes: listTree(book.items, { scope, showClosed: closedMode !== 'hide', showCancelled, closedAtFoot: closedMode === 'bottom', rootId: page.rootId, showProvisional, pressed, openLevels }),
    milestones: page.rootId === null ? milestoneRows(book, { scope, showDone, showCancelled, showProvisional }) : [],
  }), [scope, closedMode, showCancelled, showDone, showProvisional, pressed, openLevels, page.rootId])
  const sections = useMemo(() => books.map(section), [books, section])
  // The other machines' books under the books of this one, cut and folded the same way and read only.
  const peerSections = useMemo(
    () => (page.rootId === null ? theirMachines.flatMap(({ books: theirs }) => theirs.filter((book) => page.book === null || book.name === page.book).map(section)) : []),
    [theirMachines, section, page.book, page.rootId],
  )
  // what the tree is made of, and that it keeps done or cancelled rows out when the book has some
  const noteOf = useCallback((book) => {
    const keepsOut = book.items.some((item) => (item.state === 'done' && closedMode === 'hide') || (item.state === 'cancelled' && !showCancelled))
    return keepsOut ? `${t('deck.tree_note')} · ${t('deck.tree_hidden_note')}` : t('deck.tree_note')
  }, [closedMode, showCancelled, t])
  const hasRows = allBooks.some((book) => book.items.length > 0) || machines.some(({ books: theirs }) => theirs.some((book) => book.items.length > 0))
  const hasShown = [...sections, ...peerSections].some(({ nodes, milestones }) => nodes.length > 0 || milestones.length > 0)

  return (
    <ZoomBody className="deck-pane deck-pane-board deck-list" data-testid="deck-list">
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
      {headings.show && sections.length > 0 && <MachineHeading machine={null} t={t} />}
      {sections.map(({ book, facts, nodes, milestones }) => (
        <BookSection
          key={book.name}
          book={book}
          facts={facts}
          nodes={nodes}
          milestones={milestones}
          note={noteOf(book)}
          today={today}
          withAgent={withAgent}
          canDrag={canDrag}
          toggle={toggle}
          onProblem={setProblem}
          onRefused={reload}
          t={t}
        />
      ))}
      {peerSections.map(({ book, facts, nodes, milestones }, at) => [
        headings.show && book.machine !== peerSections[at - 1]?.book.machine && <MachineHeading key={`heading-${book.machine}`} machine={book.machine} t={t} />,
        <BookSection
          key={`${book.machine}:${book.name}`}
          book={book}
          facts={facts}
          nodes={nodes}
          milestones={milestones}
          note={noteOf(book)}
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
    </ZoomBody>
  )
}
